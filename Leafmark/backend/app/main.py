import base64
import json
import logging
import re
import time
import uuid
from contextlib import asynccontextmanager
from io import BytesIO
from threading import RLock
from typing import Annotated

import httpx
from fastapi import FastAPI, HTTPException, Request, Response, UploadFile, File, Depends, Query
from fastapi.responses import StreamingResponse, JSONResponse
from PIL import Image, ImageOps
from pydantic import BaseModel, Field, field_validator

from .config import settings
from .storage import db,objects,sessions
from .search import search
from .seed import seed, now
from .auth import user_from,required,hash_password,verify_password,login,logout

log = logging.getLogger("leafmark")
mutations=RLock()
GENRES=["Adventure","Fantasy","Literary","Mystery","Romance","Science fiction","Sports","Travel","Other"]

def chapters_for(book):
    return json.loads(objects.get(book["content_key"]))

def card(book, user=None):
    result={k:book[k] for k in ("id","title","author","genre","description","cover_style","status","published_at","updated_at")}
    result["cover_url"] = f"/api/books/{book['id']}/cover?v={book['updated_at']}" if book["cover_key"] else None
    if user:
        result["saved"]=bool(db.one("SELECT book_id FROM shelf WHERE user_id=? AND book_id=?",(user["id"],book["id"])))
        p=db.one("SELECT chapter,position FROM progress WHERE user_id=? AND book_id=?",(user["id"],book["id"]))
        result["progress"]=p["chapter"] if p else None
        result["progress_position"]=p["position"] if p else 0
    else:
        result["saved"]=False
        result["progress"]=None
        result["progress_position"]=0
    return result

def get_book(bid,user=None,owner_only=False):
    row=db.one("SELECT * FROM books WHERE id=?",(bid,))
    if not row or (owner_only and (not user or row["owner_id"]!=user["id"])) or (row["status"]=="draft" and (not user or row["owner_id"]!=user["id"])):
        raise HTTPException(404,"Book not found.")
    return row

def draft(bid,user):
    row=get_book(bid,user,True)
    if row["status"]!="draft":
        raise HTTPException(409,"Published books are read-only.")
    return row

def published():
    return db.all("SELECT * FROM books WHERE status='published' ORDER BY published_at DESC,title")

def detail(book,user):
    return {**card(book,user),"chapters":chapters_for(book),"is_owner":bool(user and book["owner_id"]==user["id"])}

def with_retry(fn):
    for attempt in range(15):
        try:
            return fn()
        except Exception:
            if attempt==14:
                raise
            log.warning("Waiting for a Leafmark service (%s/15)",attempt+1)
            time.sleep(3)

@asynccontextmanager
async def lifespan(app):
    if settings.mode not in ("local","services"):
        raise ValueError("APP_MODE must be local or services")
    with_retry(db.initialize)
    with_retry(objects.initialize)
    with_retry(sessions.initialize)
    with_retry(search.initialize)
    if settings.seed_demo:
        seed()
    # Reconcile persisted public books at startup, including after restoring volumes.
    for book in published():
        search.index(book,chapters_for(book))
    yield

app=FastAPI(title="Leafmark API",version="1.0.0",lifespan=lifespan)

@app.middleware("http")
async def safety_headers(request,call_next):
    if request.method not in ("GET","HEAD","OPTIONS") and request.url.path.startswith("/api/") and request.headers.get("x-leafmark")!="1":
        return JSONResponse({"detail":"Missing request protection header."},status_code=403)
    response=await call_next(request)
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Referrer-Policy"]="same-origin"
    response.headers["Cache-Control"]="no-store"
    return response

class Signup(BaseModel):
    email: str=Field(min_length=5,max_length=254)
    name: str=Field(min_length=1,max_length=80)
    password: str=Field(min_length=8,max_length=128)
    @field_validator("email")
    @classmethod
    def email_ok(cls,v):
        v=v.strip().casefold()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",v):
            raise ValueError("Enter a valid email address")
        return v
    @field_validator("name")
    @classmethod
    def name_ok(cls,v):
        if not v.strip(): raise ValueError("Enter your name")
        return v.strip()

class Login(BaseModel):
    email:str=Field(max_length=254)
    password:str=Field(max_length=128)

class Chapter(BaseModel):
    title:str=Field(max_length=160)
    text:str=Field(max_length=50000)

class Manuscript(BaseModel):
    title:str=Field(min_length=1,max_length=160)
    genre:str=Field(max_length=40)
    description:str=Field(max_length=2000)
    chapters:list[Chapter]=Field(min_length=1,max_length=40)
    @field_validator("title")
    @classmethod
    def title_ok(cls,v):
        if not v.strip(): raise ValueError("Title cannot be empty")
        return v.strip()
    @field_validator("genre")
    @classmethod
    def genre_ok(cls,v):
        if v not in GENRES: raise ValueError("Select a supported genre")
        return v
    @field_validator("chapters")
    @classmethod
    def size_ok(cls,v):
        if sum(len(c.text) for c in v)>200000: raise ValueError("Manuscript exceeds 200,000 characters")
        return v

class Progress(BaseModel):
    chapter:int=Field(ge=0,le=39)
    position:float=Field(default=0,ge=0,le=1)

class Writing(BaseModel):
    prompt:str=Field(min_length=1,max_length=2000)
    context:str=Field(default="",max_length=16000)

class CoverRequest(BaseModel):
    prompt:str=Field(min_length=1,max_length=1500)

@app.get("/api/health")
def health():
    db.one("SELECT 1 AS ok")
    return {"status":"ok","mode":settings.mode,"embedding":settings.embedding_mode}

@app.get("/api/config")
def config():
    return {"embedding":settings.embedding_mode,"writing_ai":bool(settings.groq_key),
            "cover_ai":bool(settings.cf_account and settings.cf_token),"genres":GENRES}

@app.get("/api/me")
def me(request:Request):
    return {"user":user_from(request)}

def auth_limit(request,email):
    # Next is the only published service in Compose. Coarse proxy-wide and per-email limits.
    if not sessions.allow("auth:"+email,10,300) or not sessions.allow("auth-global",120,300):
        raise HTTPException(429,"Too many attempts. Please try again in a few minutes.")

@app.post("/api/auth/signup",status_code=201)
def signup(body:Signup,request:Request,response:Response):
    auth_limit(request,body.email)
    if db.one("SELECT id FROM users WHERE email=?",(body.email,)):
        raise HTTPException(409,"An account already exists for this email.")
    uid=str(uuid.uuid4())
    try:
        db.run("INSERT INTO users VALUES (?,?,?,?,?)",(uid,body.email,body.name,hash_password(body.password),now()))
    except Exception:
        if db.one("SELECT id FROM users WHERE email=?",(body.email,)):
            raise HTTPException(409,"An account already exists for this email.")
        raise
    login(request,response,uid)
    return {"user":{"id":uid,"name":body.name,"email":body.email}}

@app.post("/api/auth/login")
def signin(body:Login,request:Request,response:Response):
    email=body.email.strip().casefold()
    auth_limit(request,email)
    row=db.one("SELECT * FROM users WHERE email=?",(email,))
    # Avoid timing shortcut for unknown accounts.
    valid=verify_password(body.password,row["password_hash"] if row else "00"*16+":"+"00"*32)
    if not row or not valid:
        raise HTTPException(401,"Incorrect email or password.")
    login(request,response,row["id"])
    return {"user":{k:row[k] for k in ("id","name","email")}}

@app.post("/api/auth/logout")
def signout(request:Request,response:Response):
    logout(request,response)
    return {"ok":True}

@app.get("/api/books")
def books(request:Request,q:str=Query("",max_length=300),genre:str=Query("",max_length=40),sort:str=Query("recent",pattern="^(recent|title)$")):
    user=user_from(request)
    rows=[b for b in published() if not genre or b["genre"]==genre]
    if q.strip():
        cards=[card(b,user) for b in rows]
        return search.query(q,cards)
    if sort=="title":
        rows.sort(key=lambda b:b["title"].casefold())
    return [card(b,user) for b in rows]

@app.get("/api/recommendations")
def recommendations(user:dict=Depends(required)):
    return search.recommendations(user["id"],[card(b,user) for b in published()])

@app.get("/api/shelf")
def shelf(user:dict=Depends(required)):
    rows=db.all("SELECT b.* FROM books b JOIN shelf s ON s.book_id=b.id WHERE s.user_id=? AND b.status='published' ORDER BY s.saved_at DESC",(user["id"],))
    return [card(b,user) for b in rows]

@app.get("/api/continue")
def continue_reading(user:dict=Depends(required)):
    rows=db.all("SELECT b.* FROM books b JOIN progress p ON p.book_id=b.id WHERE p.user_id=? AND b.status='published' ORDER BY p.updated_at DESC LIMIT 12",(user["id"],))
    return [card(b,user) for b in rows]

@app.get("/api/books/{bid}")
def book_detail(bid:str,request:Request):
    user=user_from(request)
    return detail(get_book(bid,user),user)

@app.get("/api/books/{bid}/cover")
def book_cover(bid:str,request:Request):
    b=get_book(bid,user_from(request))
    if not b["cover_key"]:
        raise HTTPException(404,"No cover uploaded.")
    return Response(objects.get(b["cover_key"]),media_type="image/jpeg")

@app.put("/api/books/{bid}/save")
def save(bid:str,user:dict=Depends(required)):
    b=get_book(bid,user)
    if b["status"]!="published": raise HTTPException(409,"Only published books can be saved.")
    db.run("INSERT INTO shelf VALUES (?,?,?) ON CONFLICT(user_id,book_id) DO NOTHING",(user["id"],bid,now()))
    return {"saved":True}

@app.delete("/api/books/{bid}/save")
def unsave(bid:str,user:dict=Depends(required)):
    db.run("DELETE FROM shelf WHERE user_id=? AND book_id=?",(user["id"],bid))
    return {"saved":False}

@app.put("/api/books/{bid}/progress")
def progress(bid:str,body:Progress,user:dict=Depends(required)):
    b=get_book(bid,user)
    if b["status"]!="published": raise HTTPException(409,"Only published books have reading progress.")
    if body.chapter>=len(chapters_for(b)): raise HTTPException(422,"Chapter does not exist.")
    db.run("INSERT INTO progress VALUES (?,?,?,?,?) ON CONFLICT(user_id,book_id) DO UPDATE SET chapter=excluded.chapter,position=excluded.position,updated_at=excluded.updated_at",(user["id"],bid,body.chapter,body.position,now()))
    return {"chapter":body.chapter,"position":body.position}

@app.get("/api/drafts")
def drafts(user:dict=Depends(required)):
    return [card(b,user) for b in db.all("SELECT * FROM books WHERE owner_id=? ORDER BY updated_at DESC",(user["id"],))]

@app.post("/api/drafts",status_code=201)
def create_draft(user:dict=Depends(required)):
    bid=str(uuid.uuid4()); stamp=now()
    key=objects.put(json.dumps([{"title":"Chapter 1","text":""}]).encode())
    try:
        db.run("INSERT INTO books VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",(bid,user["id"],"Untitled story",user["name"],"Fantasy","",key,None,"default","draft",stamp,stamp,None))
    except Exception:
        objects.delete(key); raise
    return detail(get_book(bid,user,True),user)

def clean_object(key):
    try: objects.delete(key)
    except Exception: log.warning("Unable to remove obsolete object")

@app.put("/api/drafts/{bid}")
def update_draft(bid:str,body:Manuscript,user:dict=Depends(required)):
    with mutations:
        old=draft(bid,user)
        key=objects.put(json.dumps([c.model_dump() for c in body.chapters],ensure_ascii=False).encode())
        try:
            db.run("UPDATE books SET title=?,genre=?,description=?,content_key=?,updated_at=? WHERE id=? AND owner_id=? AND status='draft'",
                   (body.title,body.genre,body.description,key,now(),bid,user["id"]))
        except Exception:
            clean_object(key); raise
        # Keep superseded version objects to avoid races with concurrent content reads.
        return detail(get_book(bid,user,True),user)

@app.delete("/api/drafts/{bid}")
def delete_draft(bid:str,user:dict=Depends(required)):
    with mutations:
        draft(bid,user)
        db.run("DELETE FROM books WHERE id=? AND owner_id=? AND status='draft'",(bid,user["id"]))
        # Private encrypted object versions remain inaccessible; see maintenance notes.
    return {"ok":True}

@app.post("/api/drafts/{bid}/publish")
def publish(bid:str,user:dict=Depends(required)):
    with mutations:
        b=draft(bid,user)
        chapters=chapters_for(b)
        if b["title"]=="Untitled story" or not b["description"].strip() or not all(c["title"].strip() and c["text"].strip() for c in chapters):
            raise HTTPException(422,"Provide a title, description, and text for every chapter before publishing.")
        # No draft can appear in public search: published SQL IDs are always the filter.
        search.index(b,chapters)
        stamp=now()
        db.run("UPDATE books SET status='published',published_at=?,updated_at=? WHERE id=? AND owner_id=? AND status='draft'",(stamp,stamp,bid,user["id"]))
        return detail(get_book(bid,user),user)

def validated_image(raw):
    if len(raw)>5*1024*1024:
        raise HTTPException(413,"Cover image must be five MB or smaller.")
    try:
        with Image.open(BytesIO(raw)) as im:
            if im.format not in ("JPEG","PNG","WEBP") or im.width*im.height>16_000_000:
                raise ValueError("Unsupported image")
            im=ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((1200,1800))
            out=BytesIO(); im.save(out,format="JPEG",quality=88)
            return out.getvalue()
    except (OSError,ValueError,Image.DecompressionBombError):
        raise HTTPException(422,"Choose a valid JPG, PNG, or WebP cover.")

def set_cover(bid,user,raw):
    image=validated_image(raw)
    with mutations:
        draft(bid,user)
        key=objects.put(image)
        try: db.run("UPDATE books SET cover_key=?,updated_at=? WHERE id=? AND owner_id=? AND status='draft'",(key,now(),bid,user["id"]))
        except Exception:
            clean_object(key); raise
        return card(get_book(bid,user,True),user)

@app.post("/api/drafts/{bid}/cover")
def upload_cover(bid:str,file:UploadFile=File(...),user:dict=Depends(required)):
    draft(bid,user)
    return set_cover(bid,user,file.file.read(5*1024*1024+1))

@app.post("/api/drafts/{bid}/generate-cover")
def generate_cover(bid:str,body:CoverRequest,user:dict=Depends(required)):
    draft(bid,user)
    if not settings.cf_account or not settings.cf_token:
        raise HTTPException(503,"Cloudflare Workers AI is not configured. You can upload a cover instead.")
    if not sessions.allow("cover:"+user["id"],3,60):
        raise HTTPException(429,"Please wait before generating another cover.")
    try:
        response=httpx.post(f"https://api.cloudflare.com/client/v4/accounts/{settings.cf_account}/ai/run/@cf/black-forest-labs/flux-1-schnell",
          headers={"Authorization":"Bearer "+settings.cf_token},
          json={"prompt":body.prompt+"; vertical book cover illustration, no lettering","steps":4},timeout=90)
        response.raise_for_status()
        if response.headers.get("content-type","").startswith("image/"):
            raw=response.content
        else:
            raw=base64.b64decode(response.json()["result"]["image"],validate=True)
    except (httpx.HTTPError,KeyError,ValueError,TypeError):
        raise HTTPException(502,"Cover generation failed. Check the provider configuration or try again.")
    return set_cover(bid,user,raw)

@app.post("/api/drafts/{bid}/writing")
def writing(bid:str,body:Writing,user:dict=Depends(required)):
    draft(bid,user)
    if not settings.groq_key:
        raise HTTPException(503,"Groq is not configured. You can still write and publish manually.")
    if not sessions.allow("writing:"+user["id"],8,60):
        raise HTTPException(429,"Please wait before requesting more AI text.")
    client=httpx.Client(timeout=httpx.Timeout(60,connect=15))
    try:
        req=client.build_request("POST","https://api.groq.com/openai/v1/chat/completions",headers={"Authorization":"Bearer "+settings.groq_key},json={
            "model":settings.groq_model,"stream":True,"max_tokens":1500,"temperature":0.7,
            "messages":[{"role":"system","content":"You are Leafmark's fiction-writing partner. Offer original prose or editorial suggestions based on the author's request. Do not claim to have changed the manuscript. The author will review your suggestions."},
                        {"role":"user","content":"Manuscript excerpt:\n"+body.context+"\n\nAuthor request:\n"+body.prompt}]})
        upstream=client.send(req,stream=True)
        upstream.raise_for_status()
    except httpx.HTTPError:
        client.close()
        raise HTTPException(502,"Writing partner unavailable. Check the Groq configuration or retry.")
    def stream():
        try:
            for line in upstream.iter_lines():
                if not line.startswith("data:"): continue
                payload=line[5:].strip()
                if payload=="[DONE]": break
                event=json.loads(payload)
                for choice in event.get("choices",[]):
                    chunk=choice.get("delta",{}).get("content")
                    if chunk: yield chunk
        finally:
            upstream.close()
            client.close()
    return StreamingResponse(stream(),media_type="text/plain",headers={"X-Accel-Buffering":"no"})
