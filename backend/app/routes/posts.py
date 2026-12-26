import uuid
from datetime import datetime, timezone
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from ..config import UPLOADS
from ..database import media, posts, results
from ..auth import require_csrf, get_current_user
from ..schemas import PublishRequest, RetryRequest
from ..services import publisher
from .accounts import PLATFORMS, get_account

router = APIRouter(prefix="/api/posts", tags=["posts"])

async def publish_platform(post_id: str, user_id: str, platform: str, content: dict, account_id: str | None = None):
    account = await get_account(platform, user_id, account_id)
    destination_id = account.get("account_id") if account else (account_id or "unconnected")
    old = await results.find_one({"user_id": user_id, "post_id": post_id, "platform": platform, "account_id": destination_id})
    if old and old.get("status") == "published": return
    now = datetime.now(timezone.utc)
    if not account:
        result = {"status": "failed", "error": "No connected account. Connect the platform account before publishing."}
    else:
        try: result = await publisher.publish(platform, account, content)
        except Exception as exc: result = {"status": "failed", "error": str(exc)}
    await results.update_one({"user_id": user_id, "post_id": post_id, "platform": platform, "account_id": destination_id}, {"$set": {"user_id": user_id, "post_id": post_id, "platform": platform, "account_id": destination_id, "account_name": account.get("name") if account else None, "status": result.get("status", "failed"), "url": result.get("url"), "error": result.get("error"), "remote_id": result.get("id"), "updated_at": now}}, upsert=True)

async def _media_valid(user_id: str, media_ids: list[str]):
    if any(Path(m).name != m for m in media_ids): return False
    owned = {row["id"] async for row in media.find({"user_id": user_id, "id": {"$in": media_ids}}, {"_id": 0, "id": 1})}
    return len(owned) == len(media_ids) and all((UPLOADS / item).is_file() for item in media_ids)

async def serialize(post: dict):
    pub = [dict(row) async for row in results.find({"user_id": post["user_id"], "post_id": post["id"]}, {"_id": 0, "platform": 1, "account_id": 1, "account_name": 1, "status": 1, "url": 1, "error": 1, "updated_at": 1})]
    return {"id": post["id"], "title": post.get("title", ""), "caption": post.get("caption", ""), "media": post.get("media", []), "created_at": post["created_at"], "platforms": pub}

@router.post("")
async def create_post(req: PublishRequest, user=Depends(require_csrf)):
    if len(set(req.platforms)) != len(req.platforms) or any(p not in PLATFORMS for p in req.platforms): raise HTTPException(422, "Select unique supported platforms.")
    if not req.caption.strip() and not req.title.strip(): raise HTTPException(422, "A title or caption is required.")
    if not await _media_valid(user["id"], req.media): raise HTTPException(422, "Uploaded media not found or invalid.")
    post = {"id": str(uuid.uuid4()), "user_id": user["id"], "title": req.title, "caption": req.caption, "media": req.media, "platforms": req.platforms, "post_type": req.post_type, "created_at": datetime.now(timezone.utc)}
    await posts.insert_one(post)
    content = req.model_dump()
    for platform in req.platforms:
        destinations = req.account_ids.get(platform) or [None]
        for account_id in destinations:
            await publish_platform(post["id"], user["id"], platform, content, account_id)
    return await serialize(post)

@router.get("")
async def history(user=Depends(get_current_user)):
    try: return [await serialize(row) async for row in posts.find({"user_id": user["id"]}, {"_id": 0}).sort("created_at", -1)]
    except Exception as exc: raise HTTPException(503, "Database unavailable while loading post history") from exc

@router.post("/{post_id}/retry")
async def retry(post_id: str, req: RetryRequest, user=Depends(require_csrf)):
    post = await posts.find_one({"user_id": user["id"], "id": post_id}, {"_id": 0})
    if not post: raise HTTPException(404, "Post not found")
    existing = [row async for row in results.find({"user_id": user["id"], "post_id": post_id})]
    failed = {(row["platform"], row.get("account_id")) for row in existing if row.get("status") == "failed"}
    failed_platforms = {platform for platform, _ in failed}
    wanted_platforms = set(req.platforms or failed_platforms)
    if req.platforms is not None and not wanted_platforms <= failed_platforms:
        raise HTTPException(409, "Retry is limited to failed platform publications.")
    for platform, account_id in failed:
        if platform in wanted_platforms:
            await publish_platform(post_id, user["id"], platform, post, account_id if account_id != "unconnected" else None)
    return await serialize(post)
