import secrets
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
import httpx
from itsdangerous import BadSignature, URLSafeTimedSerializer
from ..config import *
from ..database import accounts
from ..security import encrypt_token

PROVIDERS = {
    "youtube": {"authorize": "https://accounts.google.com/o/oauth2/v2/auth", "token": "https://oauth2.googleapis.com/token", "client": lambda: (YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET), "scope": "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"},
    "linkedin": {"authorize": "https://www.linkedin.com/oauth/v2/authorization", "token": "https://www.linkedin.com/oauth/v2/accessToken", "client": lambda: (LINKEDIN_CLIENT_ID, LINKEDIN_CLIENT_SECRET), "scope": "openid profile w_member_social"},
    "instagram": {"authorize": "https://www.instagram.com/oauth/authorize", "token": "https://api.instagram.com/oauth/access_token", "client": lambda: (INSTAGRAM_CLIENT_ID, INSTAGRAM_CLIENT_SECRET), "scope": "instagram_business_basic,instagram_business_content_publish,instagram_business_manage_insights"},
    "facebook": {"authorize": f"https://www.facebook.com/{META_GRAPH_API_VERSION}/dialog/oauth", "token": "https://graph.facebook.com/oauth/access_token", "client": lambda: (FACEBOOK_APP_ID, FACEBOOK_APP_SECRET), "scope": "pages_show_list,pages_read_engagement,pages_manage_posts,pages_manage_metadata,business_management"},
    "threads": {"authorize": "https://threads.net/oauth/authorize", "token": "https://graph.threads.net/oauth/access_token", "client": lambda: (THREADS_APP_ID, THREADS_APP_SECRET), "scope": "threads_basic,threads_content_publish"},
}

REDIRECT_URIS = {"youtube": YOUTUBE_REDIRECT_URI, "linkedin": LINKEDIN_REDIRECT_URI, "instagram": INSTAGRAM_REDIRECT_URI, "facebook": FACEBOOK_REDIRECT_URI, "threads": THREADS_REDIRECT_URI}
def redirect_uri(platform: str) -> str: return REDIRECT_URIS.get(platform) or f"{OAUTH_REDIRECT_BASE.rstrip('/')}/{platform}/callback"
def _serializer(): return URLSafeTimedSerializer(OAUTH_STATE_SECRET, salt="posterfy-oauth")

def configured(platform: str) -> bool:
    client, secret = PROVIDERS[platform]["client"]()
    return bool(client and secret)

def authorization_url(platform: str, user_id: str) -> str:
    cfg = PROVIDERS[platform]
    client, _ = cfg["client"]()
    if not client: raise RuntimeError(f"{platform} OAuth client is not configured")
    state = _serializer().dumps({"platform": platform, "user_id": user_id, "nonce": secrets.token_urlsafe(16)})
    params = {"client_id": client, "redirect_uri": redirect_uri(platform), "response_type": "code", "scope": cfg["scope"], "state": state}
    if platform == "youtube": params.update({"access_type": "offline", "prompt": "select_account consent", "include_granted_scopes": "true"})
    if platform == "linkedin": params.update({"enable_extended_login": "true"})
    return cfg["authorize"] + "?" + urlencode(params)

def validate_state(platform: str, state: str | None) -> bool:
    return state_payload(platform, state) is not None

def state_payload(platform: str, state: str | None) -> dict | None:
    if not state: return None
    try:
        payload = _serializer().loads(state, max_age=600)
        return payload if payload.get("platform") == platform and payload.get("user_id") else None
    except BadSignature: return None

async def exchange(platform: str, code: str) -> dict:
    cfg = PROVIDERS[platform]; client_id, secret = cfg["client"]()
    if platform == "threads":
        from .threads import exchange_code
        return await exchange_code(code, client_id, secret, redirect_uri(platform))
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(cfg["token"], data={"client_id": client_id, "client_secret": secret, "code": code, "redirect_uri": redirect_uri(platform), "grant_type": "authorization_code"}, headers={"Accept": "application/json"})
    response.raise_for_status(); return response.json()

async def save_account(platform: str, token: dict, user_id: str) -> dict:
    access = token.get("access_token")
    if not access: raise RuntimeError("Provider did not return an access token")
    expires = datetime.now(timezone.utc) + timedelta(seconds=int(token.get("expires_in", 5184000)))
    if platform == "facebook":
        pages = await facebook_pages(access)
        if not pages:
            raise RuntimeError("No Facebook Page is available for this account. Grant Page access and try again.")
        saved = []
        for page in pages:
            page_token = page.get("access_token")
            page_id = str(page.get("id") or "")
            if not page_token or not page_id:
                continue
            doc = {"user_id": user_id, "platform": platform, "account_id": page_id, "page_id": page_id, "name": page.get("name", "Facebook Page"), "access_token": encrypt_token(page_token), "refresh_token": encrypt_token(token.get("refresh_token")), "expires_at": expires, "status": "connected", "scopes": token.get("scope", ""), "updated_at": datetime.now(timezone.utc)}
            await accounts.update_one({"user_id": user_id, "platform": platform, "account_id": page_id}, {"$set": doc}, upsert=True)
            saved.append(doc)
        if not saved:
            raise RuntimeError("Facebook returned no usable Page access token")
        return {"platform": platform, "account_id": saved[0]["account_id"], "name": saved[0]["name"]}
    account_id, name = await account_identity(platform, access)
    doc = {"user_id": user_id, "platform": platform, "account_id": account_id, "name": name, "access_token": encrypt_token(access), "refresh_token": encrypt_token(token.get("refresh_token")), "expires_at": expires, "status": "connected", "scopes": token.get("scope", ""), "updated_at": datetime.now(timezone.utc)}
    await accounts.update_one({"user_id": user_id, "platform": platform, "account_id": account_id}, {"$set": doc}, upsert=True)
    return {"platform": platform, "account_id": account_id, "name": name}

async def facebook_pages(access: str) -> list[dict]:
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.get(f"https://graph.facebook.com/{META_GRAPH_API_VERSION}/me/accounts", params={"fields": "id,name,access_token,tasks", "access_token": access})
    if response.is_error:
        try:
            detail = response.json().get("error", {}).get("message")
        except ValueError:
            detail = None
        raise RuntimeError(detail or f"Facebook Page lookup failed ({response.status_code})")
    return response.json().get("data") or []

async def account_identity(platform: str, access: str) -> tuple[str, str]:
    headers = {"Authorization": f"Bearer {access}"}
    async with httpx.AsyncClient(timeout=20) as client:
        if platform == "youtube":
            response = await client.get("https://www.googleapis.com/youtube/v3/channels", params={"part": "snippet", "mine": "true"}, headers=headers)
            response.raise_for_status()
            data = response.json(); item = (data.get("items") or [{}])[0]
            if not item.get("id"): raise RuntimeError("YouTube did not return a channel identity")
            return item["id"], item.get("snippet", {}).get("title", "YouTube channel")
        if platform == "linkedin":
            response = await client.get("https://api.linkedin.com/v2/userinfo", headers=headers)
            response.raise_for_status(); item = response.json()
            if not item.get("sub"): raise RuntimeError("LinkedIn did not return a member identity")
            return item["sub"], item.get("name", "LinkedIn member")
        if platform == "instagram":
            response = await client.get("https://graph.instagram.com/v22.0/me", params={"fields":"id,username", "access_token":access})
            response.raise_for_status(); item = response.json()
            if not item.get("id"): raise RuntimeError("Instagram did not return a profile identity")
            return item["id"], item.get("username", "Instagram account")
        if platform == "threads":
            response = await client.get(f"https://graph.threads.net/{THREADS_API_VERSION}/me", params={"fields":"id,username", "access_token":access})
            response.raise_for_status(); item = response.json()
            if not item.get("id"): raise RuntimeError("Threads did not return a profile identity")
            return item["id"], f"@{item.get('username', 'Threads account')}"
        response = await client.get("https://graph.facebook.com/v21.0/me", params={"fields":"id,name", "access_token":access})
        response.raise_for_status(); data = response.json()
        if not data.get("id"): raise RuntimeError("Facebook did not return an account identity")
        return data["id"], data.get("name", "Facebook account")
