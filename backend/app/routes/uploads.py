import uuid
from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from datetime import datetime, timezone
from ..config import UPLOADS, MAX_UPLOAD
from ..auth import require_csrf, get_current_user
from ..database import media
from ..storage import delete_file, presigned_url, put_file

router = APIRouter(prefix="/api/uploads", tags=["uploads"])
IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
VIDEO_TYPES = {"video/mp4", "video/quicktime", "video/webm"}

@router.post("")
async def upload(file: UploadFile = File(...), user=Depends(require_csrf)):
    if file.content_type not in IMAGE_TYPES | VIDEO_TYPES: raise HTTPException(415, "Use JPEG, PNG, WebP, GIF, MP4, MOV, or WebM media.")
    suffix = Path(file.filename or "media").suffix.lower()
    safe_name = f"{uuid.uuid4().hex}{suffix}"
    target = UPLOADS / safe_name
    size = 0
    try:
        with target.open("wb") as out:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD:
                    raise HTTPException(413, "Media exceeds configured upload limit.")
                out.write(chunk)
    except HTTPException:
        target.unlink(missing_ok=True)
        raise
    except OSError as error:
        target.unlink(missing_ok=True)
        raise HTTPException(507, "Media could not be stored on the server. Check available disk space and try again.") from error
    finally:
        await file.close()
    try:
        await put_file(target, safe_name, file.content_type)
    except Exception as error:
        target.unlink(missing_ok=True)
        raise HTTPException(503, "RustFS media storage is unavailable. Check the RustFS service and credentials.") from error
    await media.insert_one({"id": safe_name, "user_id": user["id"], "name": file.filename, "content_type": file.content_type, "size": size, "uploaded_at": datetime.now(timezone.utc)})
    return {"id": safe_name, "name": file.filename, "type": file.content_type, "size": size, "url": f"/media/{safe_name}"}

@router.delete("/{media_id}")
async def delete_media(media_id: str, user=Depends(require_csrf)):
    if Path(media_id).name != media_id: raise HTTPException(400, "Invalid media id")
    if not await media.find_one({"id": media_id, "user_id": user["id"]}):
        raise HTTPException(404, "Media not found")
    (UPLOADS / media_id).unlink(missing_ok=True)
    try:
        await delete_file(media_id)
    except Exception:
        # Keep delete idempotent if the object was already removed from RustFS.
        pass
    await media.delete_one({"id": media_id, "user_id": user["id"]})
    return {"deleted": True}


