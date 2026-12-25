import os
import json
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
UPLOADS = ROOT / "uploads"
UPLOADS.mkdir(exist_ok=True)
load_dotenv(ROOT / ".env")
MONGODB_URI = os.getenv("MONGODB_URI", "mongodb://127.0.0.1:27001")
DATABASE_NAME = os.getenv("MONGODB_DATABASE", "posterfy")
TOKEN_ENCRYPTION_KEY = os.getenv("TOKEN_ENCRYPTION_KEY", os.getenv("DATA_ENCRYPTION_KEY", ""))
MAX_UPLOAD = int(os.getenv("MAX_UPLOAD_BYTES", str(1024 * 1024 * 1024)))
MEDIA_RETENTION_DAYS = int(os.getenv("MEDIA_RETENTION_DAYS", "30"))
SESSION_TTL_SECONDS = int(os.getenv("SESSION_TTL_SECONDS", str(7 * 24 * 60 * 60)))
SESSION_COOKIE_NAME = os.getenv("SESSION_COOKIE_NAME", "posterfy_session")
CSRF_COOKIE_NAME = os.getenv("CSRF_COOKIE_NAME", "posterfy_csrf")
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")
OAUTH_STATE_SECRET = os.getenv("OAUTH_STATE_SECRET", "local-development-change-me")
OAUTH_REDIRECT_BASE = os.getenv("OAUTH_REDIRECT_BASE", "http://127.0.0.1:8000/api/oauth")
YOUTUBE_REDIRECT_URI = os.getenv("YOUTUBE_REDIRECT_URI", "")
LINKEDIN_REDIRECT_URI = os.getenv("LINKEDIN_REDIRECT_URI", "")
INSTAGRAM_REDIRECT_URI = os.getenv("INSTAGRAM_REDIRECT_URI", "")
FACEBOOK_REDIRECT_URI = os.getenv("FACEBOOK_REDIRECT_URI", "")
THREADS_REDIRECT_URI = os.getenv("THREADS_REDIRECT_URI", "")
PUBLIC_MEDIA_BASE_URL = os.getenv("PUBLIC_MEDIA_BASE_URL", "")
LINKEDIN_CLIENT_ID = os.getenv("LINKEDIN_CLIENT_ID", "")
LINKEDIN_CLIENT_SECRET = os.getenv("LINKEDIN_CLIENT_SECRET", "")
LINKEDIN_API_VERSION = os.getenv("LINKEDIN_API_VERSION", "202604")
FACEBOOK_APP_ID = os.getenv("FACEBOOK_APP_ID", "")
FACEBOOK_APP_SECRET = os.getenv("FACEBOOK_APP_SECRET", "")
META_GRAPH_API_VERSION = os.getenv("META_GRAPH_API_VERSION", "v25.0")
INSTAGRAM_CLIENT_ID = os.getenv("INSTAGRAM_CLIENT_ID", "")
INSTAGRAM_CLIENT_SECRET = os.getenv("INSTAGRAM_CLIENT_SECRET", "")
YOUTUBE_CLIENT_ID = os.getenv("YOUTUBE_CLIENT_ID", "")
YOUTUBE_CLIENT_SECRET = os.getenv("YOUTUBE_CLIENT_SECRET", "")
THREADS_APP_ID = os.getenv("THREADS_APP_ID", os.getenv("THREADS_CLIENT_ID", ""))
THREADS_APP_SECRET = os.getenv("THREADS_APP_SECRET", os.getenv("THREADS_CLIENT_SECRET", ""))
THREADS_API_VERSION = os.getenv("THREADS_API_VERSION", "v1.0")
RUSTFS_ENDPOINT = os.getenv("RUSTFS_ENDPOINT", os.getenv("B2_S3_ENDPOINT", "http://127.0.0.1:9000"))
RUSTFS_BUCKET = os.getenv("RUSTFS_BUCKET", os.getenv("B2_BUCKET", "posterfy-media"))
RUSTFS_CREDENTIALS_FILE = os.getenv("RUSTFS_CREDENTIALS_FILE", r"C:\Users\4004\Downloads\credentials.json")
RUSTFS_ACCESS_KEY = os.getenv("RUSTFS_ACCESS_KEY", os.getenv("B2_APPLICATION_KEY_ID", ""))
RUSTFS_SECRET_KEY = os.getenv("RUSTFS_SECRET_KEY", os.getenv("B2_APPLICATION_KEY", ""))
if not (RUSTFS_ACCESS_KEY and RUSTFS_SECRET_KEY) and Path(RUSTFS_CREDENTIALS_FILE).is_file():
    try:
        _rustfs_credentials = json.loads(Path(RUSTFS_CREDENTIALS_FILE).read_text(encoding="utf-8"))
        RUSTFS_ACCESS_KEY = RUSTFS_ACCESS_KEY or str(_rustfs_credentials.get("accessKey", ""))
        RUSTFS_SECRET_KEY = RUSTFS_SECRET_KEY or str(_rustfs_credentials.get("secretKey", ""))
    except (OSError, ValueError):
        pass
