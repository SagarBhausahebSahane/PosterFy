import httpx
from ..config import UPLOADS

async def _upload_image(client, account, media):
    token=account["access_token"]; owner=f"urn:li:person:{account['account_id']}"; headers={"Authorization":f"Bearer {token}","Linkedin-Version":"202604","X-Restli-Protocol-Version":"2.0.0","Content-Type":"application/json"}
    init=await client.post("https://api.linkedin.com/rest/images?action=initializeUpload",headers=headers,json={"initializeUploadRequest":{"owner":owner}});init.raise_for_status(); value=init.json().get("value",{}); upload_url=value.get("uploadUrl"); urn=value.get("image")
    if not upload_url or not urn: raise RuntimeError("LinkedIn image upload was not initialized")
    response=await client.put(upload_url,content=media.read_bytes(),headers={"Authorization":f"Bearer {token}","Content-Type":"application/octet-stream"});response.raise_for_status();return urn

async def _upload_video(client, account, media):
    token=account["access_token"]; owner=f"urn:li:person:{account['account_id']}"; headers={"Authorization":f"Bearer {token}","Linkedin-Version":"202604","X-Restli-Protocol-Version":"2.0.0","Content-Type":"application/json"}
    init=await client.post("https://api.linkedin.com/rest/videos?action=initializeUpload",headers=headers,json={"initializeUploadRequest":{"owner":owner,"fileSizeBytes":media.stat().st_size,"uploadCaptions":False,"uploadThumbnail":False}});init.raise_for_status(); value=init.json().get("value",{}); urn=value.get("video"); instructions=value.get("uploadInstructions",[])
    if not urn or not instructions: raise RuntimeError("LinkedIn video upload was not initialized")
    parts=[]; data=media.read_bytes()
    for instruction in instructions:
        first,last=int(instruction["firstByte"]),int(instruction["lastByte"]); response=await client.put(instruction["uploadUrl"],content=data[first:last+1],headers={"Content-Type":"application/octet-stream"});response.raise_for_status();parts.append(response.headers.get("etag","").strip('"'))
    await client.post("https://api.linkedin.com/rest/videos?action=finalizeUpload",headers=headers,json={"finalizeUploadRequest":{"video":urn,"uploadToken":value.get("uploadToken",""),"uploadedPartIds":parts}});return urn

async def publish(account, content):
    token=account["access_token"]; owner=f"urn:li:person:{account['account_id']}"; headers={"Authorization":f"Bearer {token}","Linkedin-Version":"202604","X-Restli-Protocol-Version":"2.0.0","Content-Type":"application/json"}; media=next((UPLOADS/m for m in content.get("media",[]) if (UPLOADS/m).is_file()),None)
    body={"author":owner,"commentary":content.get("caption", ""),"visibility":"PUBLIC","distribution":{"feedDistribution":"MAIN_FEED"},"lifecycleState":"PUBLISHED"}
    async with httpx.AsyncClient(timeout=60) as client:
        if media:
            urn=await (_upload_image(client,account,media) if media.suffix.lower() in {".png",".jpg",".jpeg",".webp"} else _upload_video(client,account,media)); body["content"]={"media":{"id":urn}}
        response=await client.post("https://api.linkedin.com/rest/posts",headers=headers,json=body); response.raise_for_status()
        remote=response.headers.get("x-restli-id", "")
        if not remote:
            try:
                remote=response.json().get("id", "")
            except ValueError:
                remote=""
        if not remote:
            raise RuntimeError("LinkedIn did not return a post id")
    return {"status":"published","id":remote,"url":f"https://www.linkedin.com/feed/update/{remote}/"}
