import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = BASE_DIR / "uploads"
SAMPLE_DIR = BASE_DIR / "sample_resumes"

for _dir in (DATA_DIR, UPLOAD_DIR, SAMPLE_DIR):
    _dir.mkdir(parents=True, exist_ok=True)


def _load_or_create_secret() -> str:
    env_secret = os.environ.get("NEXORA_SECRET_KEY")
    if env_secret:
        return env_secret
    secret_file = DATA_DIR / ".secret_key"
    if secret_file.exists():
        stored = secret_file.read_text(encoding="utf-8").strip()
        if stored:
            return stored
    generated = secrets.token_urlsafe(48)
    secret_file.write_text(generated, encoding="utf-8")
    return generated


class Config:
    SECRET_KEY = _load_or_create_secret()
    DATABASE_PATH = Path(os.environ.get("NEXORA_DB_PATH", str(DATA_DIR / "nexora.db")))
    GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
    CORS_ORIGINS = os.environ.get(
        "CORS_ORIGINS",
        "http://localhost:8443,http://127.0.0.1:8443,http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024  # 10 MB
    TOKEN_TTL_HOURS = 12
    TOKEN_TTL_REMEMBER_DAYS = 14
    PORT = int(os.environ.get("BACKEND_PORT", "5000"))
