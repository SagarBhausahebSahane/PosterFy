"""Official Meta Threads OAuth and publishing adapter."""
import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode

import httpx

from ..config import PUBLIC_MEDIA_BASE_URL, THREADS_API_VERSION, UPLOADS
from ..security import decrypt_token, encrypt_token
from ..storage import presigned_url

API = "https://graph.threads.com"
SCOPES = "threads_basic,threads_content_publish"


def _raise_provider_error(response: httpx.Response, operation: str) -> None:
    if not response.is_error:
        return
    try:
        payload = response.json()
    except ValueError:
        payload = {}
    detail = payload.get("error_message") or payload.get("message") or payload.get("error", {}).get("message")
    raise RuntimeError(f"Threads {operation} failed ({response.status_code}): {detail or 'provider returned an error'}")


def _url(path: str) -> str:
    return f"{API}/{THREADS_API_VERSION}/{path.lstrip('/')}"


async def exchange_code(code: str, client_id: str, client_secret: str, redirect_uri: str) -> dict:
    async with httpx.AsyncClient(timeout=20) as client:
        short_response = await client.post(f"{API}/oauth/access_token", data={
            "client_id": client_id,
            "client_secret": client_secret,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": redirect_uri,
        })
        _raise_provider_error(short_response, "short-lived token exchange")
        short = short_response.json()
        access = short.get("access_token")
        if not access:
            raise RuntimeError("Threads did not return a short-lived access token")
        long_response = await client.get(f"{API}/access_token", params={
            "grant_type": "th_exchange_token",
            "client_secret": client_secret,
            "access_token": access,
        })
        _raise_provider_error(long_response, "long-lived token exchange")
        long = long_response.json()
    if not long.get("access_token"):
        raise RuntimeError("Threads did not return a long-lived access token")
    return {**short, **long, "scope": SCOPES}


async def refresh_account(account: dict, collection) -> dict:
    """Refresh a near-expiry Threads token and return a decrypted account."""
    def plain(value):
        if not value:
            return ""
        try:
            return decrypt_token(value)
        except Exception:
            return value
    expires = account.get("expires_at")
    if not expires or expires > datetime.now(timezone.utc) + timedelta(days=3):
        account["access_token"] = plain(account.get("access_token"))
        return account
    old = plain(account.get("access_token"))
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.get(_url("refresh_access_token"), params={
            "grant_type": "th_refresh_token", "access_token": old,
        })
    if response.status_code >= 400:
        if expires <= datetime.now(timezone.utc):
            await collection.update_one({"platform": "threads", "account_id": account["account_id"]}, {"$set": {"status": "needs_reconnect"}})
            raise RuntimeError("Threads authorization expired; reconnect required")
        account["access_token"] = old
        return account
    refreshed = response.json()
    token = refreshed.get("access_token")
    if not token:
        raise RuntimeError("Threads refresh returned no access token")
    new_expiry = datetime.now(timezone.utc) + timedelta(seconds=int(refreshed.get("expires_in") or 60 * 24 * 3600))
    await collection.update_one({"platform": "threads", "account_id": account["account_id"]}, {"$set": {"access_token": encrypt_token(token), "expires_at": new_expiry, "updated_at": datetime.now(timezone.utc)}})
    account["access_token"] = token
    account["expires_at"] = new_expiry
    return account


def _media_paths(content: dict) -> list[Path]:
    paths = []
    for name in content.get("media", []):
        path = UPLOADS / Path(name).name
        if Path(name).name != name or not path.is_file():
            raise RuntimeError("Selected Threads media was not found")
        paths.append(path)
    return paths


async def _public_url(path: Path) -> str:
    if not PUBLIC_MEDIA_BASE_URL or not PUBLIC_MEDIA_BASE_URL.lower().startswith("https://"):
        return await presigned_url(path.name)
    return f"{PUBLIC_MEDIA_BASE_URL.rstrip('/')}/{path.name}"


def _check(response: httpx.Response) -> None:
    if response.status_code == 429:
        raise RuntimeError("Threads rate limit reached; retry later")
    if response.status_code >= 500:
        raise RuntimeError(f"Threads service unavailable ({response.status_code})")
    if response.status_code >= 400:
        raise RuntimeError(f"Threads rejected the request ({response.status_code})")


async def _wait_for_container(client: httpx.AsyncClient, container_id: str, token: str) -> None:
    status = ""
    for _ in range(30):
        response = await client.get(_url(container_id), params={"fields": "status,error_message", "access_token": token})
        _check(response)
        payload = response.json()
        status = str(payload.get("status") or payload.get("status_code") or "")
        if status in {"FINISHED", "READY"}:
            return
        if status in {"ERROR", "EXPIRED"}:
            raise RuntimeError("Threads media processing failed")
        await asyncio.sleep(2)
    raise RuntimeError("Threads media is still processing; retry later")


async def _create_and_publish(client: httpx.AsyncClient, token: str, data: dict[str, str]) -> dict:
    created = await client.post(_url("me/threads"), data={**data, "access_token": token})
    _check(created)
    container_id = str(created.json().get("id") or "")
    if not container_id:
        raise RuntimeError("Threads did not return a media container id")
    await _wait_for_container(client, container_id, token)
    published = await client.post(_url("me/threads_publish"), data={"creation_id": container_id, "access_token": token})
    _check(published)
    post_id = str(published.json().get("id") or "")
    if not post_id:
        raise RuntimeError("Threads did not confirm the published post id")
    details = await client.get(_url(post_id), params={"fields": "permalink", "access_token": token})
    permalink = str(details.json().get("permalink") or "") if details.status_code < 400 else ""
    return {"status": "published", "id": post_id, "url": permalink or f"https://www.threads.net/@/{post_id}"}


async def publish(account: dict, content: dict) -> dict:
    token = account["access_token"]
    paths = _media_paths(content)
    post_type = (content.get("post_type") or {}).get("threads") or ("Text" if not paths else "Video" if paths[0].suffix.lower() in {".mp4", ".mov", ".webm"} else "Image")
    caption = content.get("caption", "")
    async with httpx.AsyncClient(timeout=60) as client:
        if post_type == "Text":
            return await _create_and_publish(client, token, {"media_type": "TEXT", "text": caption})
        if post_type in {"Image", "Video"}:
            if len(paths) != 1:
                raise RuntimeError(f"Threads {post_type.lower()} posts require exactly one media file")
            key = "image_url" if post_type == "Image" else "video_url"
            return await _create_and_publish(client, token, {"media_type": post_type.upper(), key: await _public_url(paths[0]), "text": caption})
        if post_type == "Carousel":
            if not 2 <= len(paths) <= 20:
                raise RuntimeError("Threads carousels require 2 to 20 media files")
            children: list[str] = []
            for path in paths:
                media_type = "VIDEO" if path.suffix.lower() in {".mp4", ".mov", ".webm"} else "IMAGE"
                key = "video_url" if media_type == "VIDEO" else "image_url"
                item = await client.post(_url("me/threads"), data={"media_type": media_type, key: await _public_url(path), "is_carousel_item": "true", "access_token": token})
                _check(item)
                child = str(item.json().get("id") or "")
                if not child:
                    raise RuntimeError("Threads did not return a carousel item id")
                children.append(child)
            for child in children:
                await _wait_for_container(client, child, token)
            return await _create_and_publish(client, token, {"media_type": "CAROUSEL", "children": ",".join(children), "text": caption})
        raise RuntimeError(f"Unsupported Threads post type: {post_type}")
