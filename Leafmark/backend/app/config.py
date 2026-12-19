from dataclasses import dataclass
from pathlib import Path
import os
import base64
import secrets

@dataclass(frozen=True)
class Settings:
    mode: str = os.getenv("APP_MODE", "local")
    data_dir: Path = Path(os.getenv("DATA_DIR", "./data"))
    database_url: str = os.getenv("DATABASE_URL", "")
    redis_url: str = os.getenv("REDIS_URL", "redis://redis:6379/0")
    minio_endpoint: str = os.getenv("MINIO_ENDPOINT", "minio:9000")
    minio_access_key: str = os.getenv("MINIO_ACCESS_KEY", "")
    minio_secret_key: str = os.getenv("MINIO_SECRET_KEY", "")
    minio_bucket: str = os.getenv("MINIO_BUCKET", "leafmark")
    qdrant_url: str = os.getenv("QDRANT_URL", "http://qdrant:6333")
    embedding_mode: str = os.getenv("EMBEDDING_MODE", "hash" if os.getenv("APP_MODE", "local") == "local" else "minilm")
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    model_cache: str = os.getenv("MODEL_CACHE", "./data/models")
    secure_cookie: bool = os.getenv("SECURE_COOKIE", "false").lower() == "true"
    groq_key: str = os.getenv("GROQ_API_KEY", "")
    groq_model: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    cf_token: str = os.getenv("CLOUDFLARE_API_TOKEN", "")
    cf_account: str = os.getenv("CLOUDFLARE_ACCOUNT_ID", "")
    seed_demo: bool = os.getenv("SEED_DEMO", "true").lower() == "true"
    session_seconds: int = 7 * 24 * 60 * 60

    def key(self) -> bytes:
        raw = os.getenv("FILE_ENCRYPTION_KEY", "")
        if raw:
            key = base64.urlsafe_b64decode(raw)
            if len(key) != 32:
                raise ValueError("FILE_ENCRYPTION_KEY must be a base64-encoded 32-byte key")
            return key
        if self.mode != "local":
            raise ValueError("FILE_ENCRYPTION_KEY is required in services mode")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        path = self.data_dir / ".storage_key"
        if not path.exists():
            try:
                with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as f:
                    f.write(base64.urlsafe_b64encode(secrets.token_bytes(32)))
            except FileExistsError:
                pass
        return base64.urlsafe_b64decode(path.read_bytes())

settings = Settings()
