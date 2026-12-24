from fastapi import APIRouter, HTTPException
from ..database import accounts
from ..security import decrypt_token

router = APIRouter(prefix="/api/accounts", tags=["accounts"])
PLATFORMS = ("youtube", "linkedin", "instagram", "facebook", "threads")

@router.get("")
async def list_accounts():
    try:
        rows = {row["platform"]: row async for row in accounts.find({}, {"_id": 0, "platform": 1, "account_id": 1, "name": 1, "expires_at": 1, "updated_at": 1, "status": 1})}
    except Exception as exc:
        raise HTTPException(503, "Database unavailable while loading connected accounts") from exc
    return [{"platform": p, "connected": p in rows and rows[p].get("status", "connected") == "connected", "account": rows.get(p)} for p in PLATFORMS]

@router.delete("/{platform}")
async def disconnect(platform: str):
    if platform not in PLATFORMS: raise HTTPException(404, "Unsupported platform")
    await accounts.delete_many({"platform": platform})
    return {"platform": platform, "connected": False}

async def get_account(platform: str):
    row = await accounts.find_one({"platform": platform, "status": "connected"})
    if not row: return None
    row["access_token"] = decrypt_token(row.get("access_token"))
    row["refresh_token"] = decrypt_token(row.get("refresh_token"))
    if platform == "threads":
        from ..services.threads import refresh_account
        row = await refresh_account(row, accounts)
    return row
