import asyncio
import httpx
from ..config import UPLOADS, PUBLIC_MEDIA_BASE_URL

async def publish(account, content):
    public_base=content.get("public_media_base_url") or PUBLIC_MEDIA_BASE_URL
    if not public_base: raise RuntimeError("Instagram publishing requires PUBLIC_MEDIA_BASE_URL with publicly reachable HTTPS media")
    base=f"https://graph.instagram.com/v22.0/{account['account_id']}"; token=account["access_token"]; media=[UPLOADS/m for m in content.get("media",[]) if (UPLOADS/m).is_file()]
    if not media: raise RuntimeError("Instagram requires image or video media")
    async with httpx.AsyncClient(timeout=120) as client:
        created=[]
        for item in media:
            kind="IMAGE" if item.suffix.lower() in {".png",".jpg",".jpeg",".webp"} else "REELS"; payload={"access_token":token,"caption":content.get("caption", ""),"media_type":kind, "image_url":f"{public_base.rstrip('/')}/{item.name}"} if kind=="IMAGE" else {"access_token":token,"caption":content.get("caption", ""),"media_type":kind,"video_url":f"{public_base.rstrip('/')}/{item.name}"}
            response=await client.post(base+"/media",data=payload); response.raise_for_status(); container=response.json()["id"]
            for attempt in range(30):
                status=(await client.get(f"https://graph.instagram.com/v22.0/{container}",params={"fields":"status_code","access_token":token})).json().get("status_code")
                if status in (None,"FINISHED"): break
                if status == "ERROR": raise RuntimeError("Instagram media processing failed")
                await asyncio.sleep(2)
            else: raise RuntimeError("Instagram media is still processing")
            created.append(container)
        payload={"creation_id":created[0],"access_token":token} if len(created)==1 else {"media_type":"CAROUSEL","children":','.join(created),"caption":content.get("caption", ""),"access_token":token}; response=await client.post(base+"/media_publish",data=payload); response.raise_for_status(); remote=response.json()["id"]
    return {"status":"published","id":remote,"url":f"https://www.instagram.com/p/{remote}/"}
