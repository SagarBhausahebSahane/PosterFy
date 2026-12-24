from ..config import UPLOADS
import httpx

async def publish(account, content):
    media = next((UPLOADS / m for m in content.get("media", []) if (UPLOADS / m).suffix.lower() in {".mp4", ".mov", ".webm"}), None)
    if not media: raise RuntimeError("YouTube requires a video file")
    metadata = {"snippet": {"title": content.get("title") or "PosterFy video", "description": content.get("caption", ""), "tags": content.get("tags", [])}, "status": {"privacyStatus": content.get("privacy", "private"), "selfDeclaredMadeForKids": bool(content.get("made_for_kids", False))}}
    headers = {"Authorization": f"Bearer {account['access_token']}", "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(media.stat().st_size)}
    async with httpx.AsyncClient(timeout=120) as client:
        init = await client.post("https://www.googleapis.com/upload/youtube/v3/videos", params={"uploadType":"resumable", "part":"snippet,status"}, headers={**headers, "Content-Type":"application/json"}, json=metadata); init.raise_for_status(); upload_url = init.headers["location"]
        response = await client.put(upload_url, content=media.read_bytes(), headers={"Content-Type": "video/mp4"}); response.raise_for_status()
    item = response.json(); return {"status": "published", "id": item["id"], "url": f"https://www.youtube.com/watch?v={item['id']}"}
