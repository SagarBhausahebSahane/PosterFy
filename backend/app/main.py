from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from pathlib import Path
from .config import FRONTEND_ORIGIN, DATABASE_NAME
from .storage import presigned_url
from .database import initialize, lifespan
from .routes import accounts, oauth, posts, uploads

app = FastAPI(title="PosterFy API", version="1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=[FRONTEND_ORIGIN,"http://127.0.0.1:5173"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
@app.get("/media/{media_id}")
async def media(media_id: str):
    if Path(media_id).name != media_id:
        raise HTTPException(400, "Invalid media id")
    try:
        return RedirectResponse(await presigned_url(media_id))
    except Exception as error:
        raise HTTPException(503, "RustFS media storage is unavailable.") from error
app.include_router(accounts.router); app.include_router(oauth.router); app.include_router(posts.router); app.include_router(uploads.router)

@app.get("/api/health")
async def health():
    try:
        from .database import ping
        await ping()
        return {"ok": True, "database": DATABASE_NAME}
    except Exception as exc:
        raise HTTPException(503, "Database unavailable") from exc
