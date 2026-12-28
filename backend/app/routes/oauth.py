import base64
import hashlib
import hmac
import html
import json
import secrets
from fastapi import APIRouter, Depends, Form, HTTPException, Query
from fastapi.responses import HTMLResponse
from ..config import FACEBOOK_APP_SECRET, FRONTEND_ORIGIN, INSTAGRAM_CLIENT_SECRET, THREADS_APP_SECRET
from ..database import accounts
from ..auth import get_current_user
from ..services.oauth import PROVIDERS, authorization_url, configured, state_payload, exchange, save_account

router = APIRouter(prefix="/api/oauth", tags=["oauth"])

def _meta_payload(signed_request: str, secret: str) -> dict:
    try:
        signature, encoded = signed_request.split(".", 1)
        expected = hmac.new(secret.encode(), encoded.encode(), hashlib.sha256).digest()
        actual = base64.urlsafe_b64decode(signature + "=" * (-len(signature) % 4))
        if not hmac.compare_digest(actual, expected): raise ValueError
        payload = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
        data = json.loads(payload.decode())
    except (ValueError, TypeError, UnicodeDecodeError, json.JSONDecodeError):
        raise HTTPException(400, "Invalid Meta signed_request")
    if not isinstance(data, dict) or not data.get("user_id"):
        raise HTTPException(400, "Meta signed_request has no user identity")
    return data

def _meta_secret(platform: str) -> str:
    return {"facebook": FACEBOOK_APP_SECRET, "instagram": INSTAGRAM_CLIENT_SECRET, "threads": THREADS_APP_SECRET}.get(platform, "")

async def _delete_meta_account(platform: str, signed_request: str) -> str:
    if platform not in {"facebook", "instagram", "threads"} or not _meta_secret(platform):
        raise HTTPException(503, "Meta deauthorization is not configured for this platform")
    payload = _meta_payload(signed_request, _meta_secret(platform))
    await accounts.delete_many({"platform": platform, "account_id": str(payload["user_id"])})
    return str(payload["user_id"])

@router.get("/{platform}/start")
async def start(platform: str, user=Depends(get_current_user)):
    if platform not in PROVIDERS: raise HTTPException(404, "Unsupported platform")
    if not configured(platform): raise HTTPException(503, f"{platform} OAuth credentials are missing")
    # Return JSON only. The frontend performs the external authorization as a
    # top-level browser navigation; fetch/XHR must never follow provider redirects.
    return {"authorization_url": authorization_url(platform, user["id"])}

@router.get("/{platform}/callback")
async def callback(platform: str, code: str | None = Query(None), state: str | None = Query(None), error: str | None = Query(None)):
    if platform not in PROVIDERS: raise HTTPException(404, "Unsupported platform")
    if error:
        safe_error = html.escape(error)
        return HTMLResponse(f"<h1>{platform} authorization failed</h1><p>{safe_error}</p><p><a href=\"{html.escape(FRONTEND_ORIGIN)}#accounts\">Return to PosterFy</a></p>", status_code=400)
    payload = state_payload(platform, state)
    if not payload: raise HTTPException(400, "Invalid or expired OAuth state")
    if not code: raise HTTPException(400, "Authorization code missing")
    try: account = await save_account(platform, await exchange(platform, code), payload["user_id"])
    except Exception as exc:
        detail = str(exc).strip() or type(exc).__name__
        raise HTTPException(502, f"{platform} authorization failed: {detail}") from exc
    target = f"{FRONTEND_ORIGIN.rstrip('/')}/?oauth=connected&platform={platform}#accounts"
    message = html.escape(str(account['name']))
    message += f"</p><script>if (window.opener && !window.opener.closed) {{ window.opener.postMessage({{source:'posterfy-oauth',status:'connected',platform:{json.dumps(platform)}}}, {json.dumps(FRONTEND_ORIGIN)}); window.close(); }}</script><p>"
    return HTMLResponse(f"<h1>{platform} connected</h1><p>{message}</p><p>Returning to PosterFy…</p><script>window.location.replace({json.dumps(target)})</script>")

@router.post("/meta/deauthorize")
async def meta_deauthorize(platform: str = Query(...), signed_request: str = Form(...)):
    await _delete_meta_account(platform, signed_request)
    return {"status": "deleted"}

@router.post("/meta/data-deletion")
async def meta_data_deletion(platform: str = Query(...), signed_request: str = Form(...)):
    await _delete_meta_account(platform, signed_request)
    confirmation = secrets.token_urlsafe(18)
    return {"url": f"{FRONTEND_ORIGIN.rstrip('/')}/?data-deletion={confirmation}", "confirmation_code": confirmation}
