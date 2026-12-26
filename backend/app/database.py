from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from pymongo import AsyncMongoClient, ASCENDING, DESCENDING
from .config import MONGODB_URI, DATABASE_NAME, MEDIA_RETENTION_DAYS, UPLOADS
from .storage import delete_file

client = AsyncMongoClient(MONGODB_URI, serverSelectionTimeoutMS=3500, timeoutMS=5000)
db = client[DATABASE_NAME]
accounts = db["connected_accounts"]
posts = db["posts"]
results = db["publish_results"]
users = db["users"]
sessions = db["sessions"]
media = db["media"]

async def initialize():
    await users.create_index([("email", ASCENDING)], unique=True)
    await users.create_index([("created_at", DESCENDING)])
    await sessions.create_index([("token_hash", ASCENDING)], unique=True)
    await sessions.create_index([("expires_at", ASCENDING)], expireAfterSeconds=0)
    await accounts.create_index([("user_id", ASCENDING), ("platform", ASCENDING), ("account_id", ASCENDING)], unique=True)
    await accounts.create_index([("user_id", ASCENDING), ("platform", ASCENDING), ("updated_at", DESCENDING)])
    await posts.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
    # Results are unique per destination account, not just per platform.
    try:
        await results.drop_index("user_id_1_post_id_1_platform_1")
    except Exception:
        pass
    await results.update_many({"account_id": {"$exists": False}}, {"$set": {"account_id": "legacy"}})
    await results.create_index([("user_id", ASCENDING), ("post_id", ASCENDING), ("platform", ASCENDING), ("account_id", ASCENDING)], unique=True)
    await results.create_index([("status", ASCENDING), ("updated_at", DESCENDING)])
    await media.create_index([("user_id", ASCENDING), ("id", ASCENDING)], unique=True)
    await media.create_index([("uploaded_at", ASCENDING)])

async def cleanup_expired_content():
    cutoff = datetime.now(timezone.utc) - timedelta(days=MEDIA_RETENTION_DAYS)
    expired = [row async for row in posts.find({"created_at": {"$lt": cutoff}}, {"_id": 0, "id": 1, "user_id": 1, "media": 1})]
    for post in expired:
        for media_id in post.get("media", []):
            if Path(media_id).name != media_id:
                continue
            (UPLOADS / media_id).unlink(missing_ok=True)
            try:
                await delete_file(media_id)
            except Exception:
                pass
        await media.delete_many({"user_id": post["user_id"], "id": {"$in": post.get("media", [])}})
        await results.delete_many({"user_id": post["user_id"], "post_id": post["id"]})
        await posts.delete_one({"user_id": post["user_id"], "id": post["id"]})
    old_media = [row async for row in media.find({"uploaded_at": {"$lt": cutoff}}, {"_id": 0, "id": 1})]
    for item in old_media:
        media_id = item["id"]
        (UPLOADS / media_id).unlink(missing_ok=True)
        try:
            await delete_file(media_id)
        except Exception:
            pass
    if old_media:
        await media.delete_many({"id": {"$in": [item["id"] for item in old_media]}})
    # Also remove abandoned local cache files that are older than the retention window.
    for path in UPLOADS.iterdir():
        if path.is_file() and path.stat().st_mtime < cutoff.timestamp():
            path.unlink(missing_ok=True)

@asynccontextmanager
async def lifespan(_app):
    await initialize()
    await cleanup_expired_content()
    try: yield
    finally: await client.close()

async def ping():
    return await client.admin.command("ping")
