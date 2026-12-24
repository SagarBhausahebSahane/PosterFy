import uuid
from datetime import datetime, timezone
from pathlib import Path
from fastapi import APIRouter, HTTPException
from ..config import UPLOADS
from ..database import posts, results
from ..schemas import PublishRequest, RetryRequest
from ..services import publisher
from .accounts import PLATFORMS, get_account

router = APIRouter(prefix="/api/posts", tags=["posts"])

async def publish_platform(post_id: str, platform: str, content: dict):
    old = await results.find_one({"post_id": post_id, "platform": platform})
    if old and old.get("status") == "published": return
    now = datetime.now(timezone.utc)
    account = await get_account(platform)
    if not account:
        result = {"status": "failed", "error": "No connected account. Connect the platform account before publishing."}
    else:
        try: result = await publisher.publish(platform, account, content)
        except Exception as exc: result = {"status": "failed", "error": str(exc)}
    await results.update_one({"post_id": post_id, "platform": platform}, {"$set": {"post_id": post_id, "platform": platform, "status": result.get("status", "failed"), "url": result.get("url"), "error": result.get("error"), "remote_id": result.get("id"), "updated_at": now}}, upsert=True)

def _media_valid(media: list[str]):
    return all(Path(m).name == m and (UPLOADS / m).is_file() for m in media)

async def serialize(post: dict):
    pub = [dict(row) async for row in results.find({"post_id": post["id"]}, {"_id": 0, "platform": 1, "status": 1, "url": 1, "error": 1, "updated_at": 1})]
    return {"id": post["id"], "title": post.get("title", ""), "caption": post.get("caption", ""), "media": post.get("media", []), "created_at": post["created_at"], "platforms": pub}

@router.post("")
async def create_post(req: PublishRequest):
    if len(set(req.platforms)) != len(req.platforms) or any(p not in PLATFORMS for p in req.platforms): raise HTTPException(422, "Select unique supported platforms.")
    if not req.caption.strip() and not req.title.strip(): raise HTTPException(422, "A title or caption is required.")
    if not _media_valid(req.media): raise HTTPException(422, "Uploaded media not found or invalid.")
    post = {"id": str(uuid.uuid4()), "title": req.title, "caption": req.caption, "media": req.media, "platforms": req.platforms, "post_type": req.post_type, "created_at": datetime.now(timezone.utc)}
    await posts.insert_one(post)
    for platform in req.platforms: await publish_platform(post["id"], platform, req.model_dump())
    return await serialize(post)

@router.get("")
async def history():
    try: return [await serialize(row) async for row in posts.find({}, {"_id": 0}).sort("created_at", -1)]
    except Exception as exc: raise HTTPException(503, "Database unavailable while loading post history") from exc

@router.post("/{post_id}/retry")
async def retry(post_id: str, req: RetryRequest):
    post = await posts.find_one({"id": post_id}, {"_id": 0})
    if not post: raise HTTPException(404, "Post not found")
    existing = [row async for row in results.find({"post_id": post_id})]
    failed = {row["platform"] for row in existing if row.get("status") == "failed"}
    wanted = set(req.platforms or failed)
    if not wanted <= failed: raise HTTPException(409, "Retry is limited to failed platform publications.")
    for platform in wanted: await publish_platform(post_id, platform, post)
    return await serialize(post)
