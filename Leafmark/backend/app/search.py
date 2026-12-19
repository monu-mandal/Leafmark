"""MiniLM + Qdrant in services mode; deterministic hash vectors for offline demos."""
from threading import Lock
import json
import numpy as np
from .config import settings
from .storage import db
from .ranking import passages, unit, hash_embedding, cosine, exact_bonus, collaborative_scores, hybrid_score

class Search:
    def __init__(self):
        self.model = None
        self.qdrant = None
        self.lock = Lock()
        self.collection = "leafmark_books_v1_" + settings.embedding_mode

    def initialize(self):
        if settings.embedding_mode == "minilm":
            from fastembed import TextEmbedding
            self.model = TextEmbedding(model_name=settings.model_name, cache_dir=settings.model_cache, threads=2)
        elif settings.embedding_mode != "hash":
            raise ValueError("Unknown embedding mode")
        if settings.mode != "local":
            from qdrant_client import QdrantClient, models
            self.qdrant = QdrantClient(url=settings.qdrant_url, timeout=20)
            if not self.qdrant.collection_exists(self.collection):
                self.qdrant.create_collection(self.collection, vectors_config=models.VectorParams(size=384, distance=models.Distance.COSINE))

    def embed(self, texts):
        if self.model is None:
            return [hash_embedding(t) for t in texts]
        with self.lock:
            return [unit(v) for v in self.model.embed(texts, batch_size=16)]

    def book_vector(self, book, chapters):
        metadata = " ".join(book[k] for k in ("title","author","genre","description"))
        chunks = passages("\n\n".join(c["text"] for c in chapters))
        vectors = self.embed([metadata]+chunks)
        if len(vectors) == 1:
            return vectors[0]
        return unit(0.35*vectors[0]+0.65*np.mean(vectors[1:],axis=0))

    def index(self, book, chapters):
        vector = self.book_vector(book, chapters).tolist()
        if self.qdrant:
            from qdrant_client.models import PointStruct
            self.qdrant.upsert(self.collection, points=[PointStruct(id=book["id"], vector=vector)], wait=True)
        else:
            db.run("INSERT INTO embeddings VALUES (?,?) ON CONFLICT(book_id) DO UPDATE SET vector=excluded.vector",
                   (book["id"],json.dumps(vector)))

    def vectors(self, ids):
        if not ids:
            return {}
        if self.qdrant:
            result = {}
            ids = list(ids)
            for start in range(0,len(ids),128):
                points = self.qdrant.retrieve(self.collection, ids=ids[start:start+128], with_vectors=True)
                result.update({str(p.id):p.vector for p in points})
            return result
        return {r["book_id"]: json.loads(r["vector"]) for r in db.all("SELECT * FROM embeddings") if r["book_id"] in ids}

    def query(self, q, books, limit=50):
        if not books:
            return []
        vec = self.embed([q])[0]
        if self.qdrant:
            from qdrant_client.models import Filter, HasIdCondition
            points = self.qdrant.query_points(self.collection, query=vec.tolist(), limit=min(100,len(books)),
                query_filter=Filter(must=[HasIdCondition(has_id=[b["id"] for b in books])])).points
            scores = {str(p.id):p.score for p in points}
            # Include strong exact matches even if they were outside the vector shortlist.
            for b in books:
                if exact_bonus(q,b)>=0.25 and b["id"] not in scores:
                    vectors = self.vectors([b["id"]])
                    scores[b["id"]] = cosine(vec,vectors[b["id"]]) if b["id"] in vectors else 0
        else:
            scores = {bid:cosine(vec,v) for bid,v in self.vectors({b["id"] for b in books}).items()}
        ranked = [{**b,"match_score":round(scores.get(b["id"],0)+exact_bonus(q,b),4)} for b in books if b["id"] in scores]
        return sorted(ranked,key=lambda b:(-b["match_score"],b["title"].casefold()))[:limit]

    def recommendations(self, user_id, books):
        histories = {}
        # Implicit feedback: saved books + books the user has read.
        for row in db.all("SELECT user_id,book_id FROM shelf UNION SELECT user_id,book_id FROM progress"):
            histories.setdefault(row["user_id"],set()).add(row["book_id"])
        history = histories.get(user_id,set())
        if not history:
            return [{**b,"reason":"Discover the library"} for b in books[:12]]
        vectors = self.vectors({b["id"] for b in books}|history)
        seen_vectors = [vectors[b] for b in history if b in vectors]
        profile = unit(np.mean(seen_vectors,axis=0)) if seen_vectors else np.zeros(384)
        collab = collaborative_scores(history,[h for u,h in histories.items() if u!=user_id])
        results=[]
        for b in books:
            bid=b["id"]
            if bid in history:
                continue
            sim=cosine(profile,vectors[bid]) if bid in vectors else 0
            cf=collab.get(bid,0)
            results.append({**b,"recommendation_score":round(hybrid_score(sim,cf),4),
                            "reason":"Readers with similar shelves also read this" if cf else "Similar to your reading history"})
        return sorted(results,key=lambda b:(-b["recommendation_score"],b["title"]))[:12]

search = Search()
