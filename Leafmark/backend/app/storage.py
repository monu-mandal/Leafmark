"""SQL metadata, private encrypted objects, opaque sessions."""
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
import hashlib
import os
import re
import sqlite3
import time
import uuid
from collections import defaultdict
from threading import Lock

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from .config import settings

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS users (
      id TEXT PRIMARY KEY, email TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
      password_hash TEXT NOT NULL, created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS books (
      id TEXT PRIMARY KEY, owner_id TEXT REFERENCES users(id) ON DELETE CASCADE,
      title TEXT NOT NULL, author TEXT NOT NULL, genre TEXT NOT NULL, description TEXT NOT NULL,
      content_key TEXT NOT NULL, cover_key TEXT, cover_style TEXT NOT NULL,
      status TEXT NOT NULL CHECK(status IN ('draft','published')),
      created_at TEXT NOT NULL, updated_at TEXT NOT NULL, published_at TEXT)""",
    """CREATE TABLE IF NOT EXISTS shelf (
      user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      book_id TEXT NOT NULL REFERENCES books(id) ON DELETE CASCADE,
      saved_at TEXT NOT NULL, PRIMARY KEY(user_id,book_id))""",
    """CREATE TABLE IF NOT EXISTS progress (
      user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      book_id TEXT NOT NULL REFERENCES books(id) ON DELETE CASCADE,
      chapter INTEGER NOT NULL, position REAL NOT NULL DEFAULT 0, updated_at TEXT NOT NULL,
      PRIMARY KEY(user_id,book_id))""",
    """CREATE TABLE IF NOT EXISTS sessions (
      token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
      expires_at BIGINT NOT NULL)""",
    """CREATE INDEX IF NOT EXISTS books_status_idx ON books(status)""",
    """CREATE INDEX IF NOT EXISTS progress_user_idx ON progress(user_id)""",
    """CREATE INDEX IF NOT EXISTS shelf_book_idx ON shelf(book_id)""",
    """CREATE TABLE IF NOT EXISTS embeddings (
      book_id TEXT PRIMARY KEY REFERENCES books(id) ON DELETE CASCADE, vector TEXT NOT NULL)""",
]

class DB:
    def __init__(self):
        self.local = settings.mode == "local"

    @contextmanager
    def connection(self):
        if self.local:
            settings.data_dir.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(settings.data_dir / "leafmark.sqlite", timeout=30)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys=ON")
        else:
            import psycopg
            from psycopg.rows import dict_row
            conn = psycopg.connect(settings.database_url, row_factory=dict_row)
        try:
            yield conn
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()

    def execute(self, conn, query, args=()):
        return conn.execute(query if self.local else query.replace("?", "%s"), args)

    def all(self, query, args=()):
        with self.connection() as conn:
            return [dict(r) for r in self.execute(conn, query, args).fetchall()]

    def one(self, query, args=()):
        results = self.all(query, args)
        return results[0] if results else None

    def run(self, query, args=()):
        with self.connection() as conn:
            return self.execute(conn, query, args).rowcount

    def initialize(self):
        with self.connection() as conn:
            for query in SCHEMA:
                self.execute(conn, query)

db = DB()

class Objects:
    """Each object is independently AES-256-GCM encrypted, with its key as AAD."""
    def __init__(self):
        self.local = settings.mode == "local"
        self.cipher = None
        self.client = None

    def initialize(self):
        self.cipher = AESGCM(settings.key())
        if self.local:
            (settings.data_dir / "objects").mkdir(parents=True, exist_ok=True)
        else:
            from minio import Minio
            self.client = Minio(settings.minio_endpoint, access_key=settings.minio_access_key,
                                secret_key=settings.minio_secret_key, secure=False)
            if not self.client.bucket_exists(settings.minio_bucket):
                self.client.make_bucket(settings.minio_bucket)

    def put(self, data: bytes) -> str:
        key = uuid.uuid4().hex
        nonce = os.urandom(12)
        encrypted = nonce + self.cipher.encrypt(nonce, data, key.encode())
        if self.local:
            (settings.data_dir / "objects" / key).write_bytes(encrypted)
        else:
            self.client.put_object(settings.minio_bucket, key, BytesIO(encrypted), len(encrypted),
                                   content_type="application/octet-stream")
        return key

    def get(self, key: str) -> bytes:
        if not re.fullmatch(r"[0-9a-f]{32}", key):
            raise ValueError("Invalid object identifier")
        if self.local:
            encrypted = (settings.data_dir / "objects" / key).read_bytes()
        else:
            response = self.client.get_object(settings.minio_bucket, key)
            try:
                encrypted = response.read()
            finally:
                response.close()
                response.release_conn()
        return self.cipher.decrypt(encrypted[:12], encrypted[12:], key.encode())

    def delete(self, key: str):
        if not key or not re.fullmatch(r"[0-9a-f]{32}", key):
            return
        if self.local:
            (settings.data_dir / "objects" / key).unlink(missing_ok=True)
        else:
            self.client.remove_object(settings.minio_bucket, key)

objects = Objects()

class Sessions:
    def __init__(self):
        self.redis = None
        self.counts = defaultdict(list)
        self.lock = Lock()

    def initialize(self):
        if settings.mode != "local":
            import redis
            self.redis = redis.Redis.from_url(settings.redis_url, decode_responses=True)
            self.redis.ping()

    @staticmethod
    def digest(token):
        return hashlib.sha256(token.encode()).hexdigest()

    def put(self, token, user_id):
        key = self.digest(token)
        if self.redis:
            self.redis.setex("leafmark:session:"+key, settings.session_seconds, user_id)
        else:
            db.run("DELETE FROM sessions WHERE expires_at <= ?", (int(time.time()),))
            db.run("INSERT INTO sessions VALUES (?,?,?)", (key, user_id, int(time.time())+settings.session_seconds))

    def get(self, token):
        if not token or len(token) > 256:
            return None
        key = self.digest(token)
        if self.redis:
            return self.redis.get("leafmark:session:"+key)
        row = db.one("SELECT user_id FROM sessions WHERE token_hash=? AND expires_at>?", (key, int(time.time())))
        return row["user_id"] if row else None

    def delete(self, token):
        if not token:
            return
        key = self.digest(token)
        if self.redis:
            self.redis.delete("leafmark:session:"+key)
        else:
            db.run("DELETE FROM sessions WHERE token_hash=?", (key,))

    def allow(self, key, limit, seconds):
        if self.redis:
            # Atomic increment and expiry, including concurrent requests.
            count = self.redis.eval("local n=redis.call('INCR',KEYS[1]); if n==1 then redis.call('EXPIRE',KEYS[1],ARGV[1]); end; return n", 1, "leafmark:rate:"+key, seconds)
            return count <= limit
        with self.lock:
            now = time.monotonic()
            self.counts[key] = [t for t in self.counts[key] if now-t < seconds]
            if len(self.counts[key]) >= limit:
                return False
            self.counts[key].append(now)
            return True

sessions = Sessions()
