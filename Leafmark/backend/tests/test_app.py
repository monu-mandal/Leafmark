import os
import tempfile
import unittest
import json
from pathlib import Path
from io import BytesIO
from PIL import Image

data=tempfile.TemporaryDirectory()
os.environ.update(APP_MODE="local",DATA_DIR=data.name,EMBEDDING_MODE="hash",SEED_DEMO="true",SECURE_COOKIE="false",FILE_ENCRYPTION_KEY="",GROQ_API_KEY="",CLOUDFLARE_ACCOUNT_ID="",CLOUDFLARE_API_TOKEN="")
from fastapi.testclient import TestClient
from app.main import app
from app.storage import db, objects
from app.ranking import collaborative_scores, hybrid_score, cosine, hash_embedding, passages

H={"X-Leafmark":"1"}

class LeafmarkTests(unittest.TestCase):
    def test_ranking_math(self):
        scores=collaborative_scores({"one"},[{"one","two"},{"three"}])
        self.assertEqual(scores["two"],1.0)
        self.assertGreater(hybrid_score(.5,scores["two"]),hybrid_score(.5,0))
        self.assertAlmostEqual(cosine(hash_embedding("snowy mountains"),hash_embedding("snow mountain")),1,places=5)
        self.assertGreater(len(passages(" ".join(["word"]*350))),1)

    def test_workflow(self):
        with TestClient(app) as alice:
            self.assertEqual(alice.get("/api/health").json()["embedding"],"hash")
            self.assertEqual(alice.get("/api/me").json()["user"],None)
            results=alice.get("/api/books",params={"q":"A mysterious journey through snowy mountains"}).json()
            self.assertEqual(results[0]["title"],"A Map of Rain")
            self.assertIn("A Second Sunrise",[r["title"] for r in results[:3]])
            bid=results[0]["id"]
            self.assertEqual(alice.put(f"/api/books/{bid}/save",headers=H).status_code,401)
            self.assertEqual(alice.post("/api/auth/signup",json={"name":"Alice","email":"alice@example.test","password":"test-password"}).status_code,403)
            self.assertEqual(alice.post("/api/auth/signup",headers=H,json={"name":"Alice","email":"alice@example.test","password":"test-password"}).status_code,201)
            self.assertEqual(alice.get("/api/me").json()["user"]["name"],"Alice")
            self.assertEqual(alice.put(f"/api/books/{bid}/save",headers=H).status_code,200)
            self.assertEqual(alice.get("/api/shelf").json()[0]["id"],bid)
            self.assertEqual(alice.put(f"/api/books/{bid}/progress",headers=H,json={"chapter":1,"position":.4}).status_code,200)
            saved=alice.get(f"/api/books/{bid}").json()
            self.assertEqual(saved["progress"],1);self.assertAlmostEqual(saved["progress_position"],.4)
            self.assertNotIn(bid,[b["id"] for b in alice.get("/api/recommendations").json()])
            self.assertEqual(alice.put(f"/api/books/{bid}/progress",headers=H,json={"chapter":39}).status_code,422)
            draft=alice.post("/api/drafts",headers=H).json();did=draft["id"]
            self.assertEqual(alice.post(f"/api/drafts/{did}/publish",headers=H).status_code,422)
            body={"title":"The Crimson Observatory","genre":"Science fiction","description":"A scientist finds a luminous crater on a distant moon.","chapters":[{"title":"Discovery","text":"A luminous crater shimmered as the astronaut approached."}]}
            self.assertEqual(alice.put(f"/api/drafts/{did}",json=body,headers=H).status_code,200)
            key=db.one("SELECT content_key FROM books WHERE id=?",(did,))["content_key"]
            self.assertNotIn(b"astronaut",(Path(data.name)/"objects"/key).read_bytes())
            self.assertIn(b"astronaut",objects.get(key))
            self.assertNotIn(did,[b["id"] for b in alice.get("/api/books",params={"q":"The Crimson Observatory"}).json()])
            img=BytesIO();Image.new("RGB",(120,180),"navy").save(img,"PNG")
            self.assertEqual(alice.post(f"/api/drafts/{did}/cover",headers=H,files={"file":("cover.png",img.getvalue(),"image/png")}).status_code,200)
            self.assertEqual(alice.get(f"/api/books/{did}/cover").status_code,200)
            with TestClient(app) as bob:
                bob.post("/api/auth/signup",headers=H,json={"name":"Bob","email":"bob@example.test","password":"test-password"})
                self.assertEqual(bob.get(f"/api/books/{did}").status_code,404)
                self.assertEqual(bob.get(f"/api/books/{did}/cover").status_code,404)
                self.assertEqual(bob.put(f"/api/drafts/{did}",json=body,headers=H).status_code,404)
                self.assertEqual(bob.get("/api/shelf").json(),[])
                self.assertEqual(alice.post(f"/api/drafts/{did}/writing",headers=H,json={"prompt":"Continue"}).status_code,503)
                self.assertEqual(alice.post(f"/api/drafts/{did}/publish",headers=H).status_code,200)
                self.assertEqual(bob.get(f"/api/books/{did}").json()["title"],body["title"])
                self.assertEqual(bob.get(f"/api/books/{did}/cover").status_code,200)
                self.assertEqual(bob.get("/api/books",params={"q":body["title"]}).json()[0]["id"],did)
                self.assertEqual(alice.put(f"/api/drafts/{did}",json=body,headers=H).status_code,409)
            self.assertEqual(alice.delete(f"/api/books/{bid}/save",headers=H).status_code,200)
            self.assertEqual(alice.get("/api/shelf").json(),[])
            self.assertEqual(alice.post("/api/auth/logout",headers=H).status_code,200)
            self.assertEqual(alice.get("/api/shelf").status_code,401)
            self.assertEqual(alice.post("/api/auth/login",headers=H,json={"email":"alice@example.test","password":"test-password"}).status_code,200)
            self.assertEqual(alice.get(f"/api/books/{bid}").json()["progress"],1)
            self.assertEqual(alice.post("/api/auth/logout",headers=H).status_code,200)

if __name__=="__main__":
    unittest.main()
