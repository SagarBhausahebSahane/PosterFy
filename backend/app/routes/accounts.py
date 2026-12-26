from fastapi import APIRouter, Depends, HTTPException
from ..database import accounts
from ..auth import require_csrf, get_current_user
from ..security import decrypt_token

router = APIRouter(prefix="/api/accounts", tags=["accounts"])
PLATFORMS = ("youtube", "linkedin", "instagram", "facebook", "threads")

@router.get("")
async def list_accounts(user=Depends(get_current_user)):
    try:
        grouped = {platform: [] for platform in PLATFORMS}
        async for row in accounts.find({"user_id": user["id"]}, {"_id": 0, "platform": 1, "account_id": 1, "name": 1, "expires_at": 1, "updated_at": 1, "status": 1}).sort("updated_at", -1):
            grouped.setdefault(row["platform"], []).append(row)
    except Exception as exc:
        raise HTTPException(503, "Database unavailable while loading connected accounts") from exc
    return [{"platform": p, "connected": any(row.get("status", "connected") == "connected" for row in grouped[p]), "accounts": grouped[p], "account": grouped[p][0] if grouped[p] else None} for p in PLATFORMS]

@router.delete("/{platform}")
async def disconnect(platform: str, account_id: str | None = None, user=Depends(require_csrf)):
    if platform not in PLATFORMS: raise HTTPException(404, "Unsupported platform")
    query = {"user_id": user["id"], "platform": platform}
    if account_id:
        query["account_id"] = account_id
    await accounts.delete_many(query)
    return {"platform": platform, "connected": False}

async def get_account(platform: str, user_id: str, account_id: str | None = None):
    query = {"user_id": user_id, "platform": platform, "status": "connected"}
    if account_id:
        query["account_id"] = account_id
    row = await accounts.find_one(query, sort=[("updated_at", -1)])
    if not row: return None
    row["access_token"] = decrypt_token(row.get("access_token"))
    row["refresh_token"] = decrypt_token(row.get("refresh_token"))
    if platform == "threads":
        from ..services.threads import refresh_account
        row = await refresh_account(row, accounts)
    return row
