import asyncio
from pathlib import Path
from urllib.parse import urlparse

from minio import Minio
from minio.error import S3Error
from minio.commonconfig import Filter
from minio.lifecycleconfig import Expiration, LifecycleConfig, Rule

from .config import RUSTFS_ENDPOINT, RUSTFS_BUCKET, RUSTFS_ACCESS_KEY, RUSTFS_SECRET_KEY


def _client() -> Minio:
    parsed = urlparse(RUSTFS_ENDPOINT)
    endpoint = parsed.netloc or parsed.path
    return Minio(endpoint, access_key=RUSTFS_ACCESS_KEY, secret_key=RUSTFS_SECRET_KEY, secure=parsed.scheme == "https")


def _ensure_bucket() -> None:
    client = _client()
    if not client.bucket_exists(RUSTFS_BUCKET):
        client.make_bucket(RUSTFS_BUCKET)
    client.set_bucket_lifecycle(RUSTFS_BUCKET, LifecycleConfig([
        Rule("Enabled", rule_filter=Filter(prefix=""), rule_id="posterfy-30-day-retention", expiration=Expiration(days=30))
    ]))


async def put_file(path: Path, object_name: str, content_type: str) -> None:
    await asyncio.to_thread(_ensure_bucket)
    await asyncio.to_thread(_client().fput_object, RUSTFS_BUCKET, object_name, str(path), content_type=content_type)


async def delete_file(object_name: str) -> None:
    await asyncio.to_thread(_client().remove_object, RUSTFS_BUCKET, object_name)


async def presigned_url(object_name: str) -> str:
    return await asyncio.to_thread(_client().presigned_get_object, RUSTFS_BUCKET, object_name)


async def verify() -> bool:
    try:
        await asyncio.to_thread(_ensure_bucket)
        return True
    except (S3Error, OSError, ValueError):
        return False
