import hashlib
import secrets
import hmac
from fastapi import HTTPException, Request, Response
from .config import settings
from .storage import sessions, db

COOKIE="leafmark_session"

def hash_password(password):
    salt=secrets.token_bytes(16)
    digest=hashlib.pbkdf2_hmac("sha256",password.encode(),salt,600_000)
    return salt.hex()+":"+digest.hex()

def verify_password(password,stored):
    try:
        salt,expected=stored.split(":")
        digest=hashlib.pbkdf2_hmac("sha256",password.encode(),bytes.fromhex(salt),600_000)
        return hmac.compare_digest(digest.hex(),expected)
    except (ValueError,TypeError):
        return False

def user_from(request:Request):
    uid=sessions.get(request.cookies.get(COOKIE))
    return db.one("SELECT id,email,name FROM users WHERE id=?",(uid,)) if uid else None

def required(request:Request):
    user=user_from(request)
    if not user:
        raise HTTPException(401,"Please sign in to continue.")
    return user

def login(request:Request,response:Response,uid):
    sessions.delete(request.cookies.get(COOKIE))
    token=secrets.token_urlsafe(32)
    sessions.put(token,uid)
    response.set_cookie(COOKIE,token,max_age=settings.session_seconds,httponly=True,secure=settings.secure_cookie,samesite="lax",path="/")

def logout(request:Request,response:Response):
    sessions.delete(request.cookies.get(COOKIE))
    response.delete_cookie(COOKIE,path="/",httponly=True,secure=settings.secure_cookie,samesite="lax")
