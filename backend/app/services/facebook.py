import httpx
from ..config import UPLOADS, META_GRAPH_API_VERSION

async def publish(account, content):
    token=account["access_token"]; page=account.get("page_id", account["account_id"]); media=next((UPLOADS/m for m in content.get("media",[]) if (UPLOADS/m).is_file()),None); base=f"https://graph.facebook.com/{META_GRAPH_API_VERSION}/{page}"
    async with httpx.AsyncClient(timeout=120) as client:
        if not media: response=await client.post(base+"/feed",data={"message":content.get("caption", ""),"access_token":token})
        elif media.suffix.lower() in {".png",".jpg",".jpeg",".webp"}: response=await client.post(base+"/photos",data={"caption":content.get("caption", ""),"access_token":token},files={"source":(media.name,media.read_bytes(),"image/jpeg")})
        elif content.get("post_type", {}).get("facebook", "").lower() == "reel":
            start=await client.post(base+"/video_reels",data={"upload_phase":"start","access_token":token});start.raise_for_status(); session=start.json(); upload_url=session.get("upload_url"); video_id=session.get("video_id")
            if not upload_url or not video_id: raise RuntimeError("Facebook Reel upload was not initialized")
            uploaded=await client.post(upload_url,headers={"Authorization":f"OAuth {token}","offset":"0","file_size":str(media.stat().st_size)},content=media.read_bytes());uploaded.raise_for_status()
            response=await client.post(base+"/video_reels",data={"upload_phase":"finish","video_id":video_id,"description":content.get("caption", ""),"access_token":token})
        else: response=await client.post(base+"/videos",data={"description":content.get("caption", ""),"access_token":token},files={"source":(media.name,media.read_bytes(),"video/mp4")})
        response.raise_for_status(); remote=response.json().get("post_id") or response.json().get("id")
    return {"status":"published","id":remote,"url":f"https://www.facebook.com/{remote}"}
