import base64
import hashlib
from cryptography.fernet import Fernet
from .config import TOKEN_ENCRYPTION_KEY

def _fernet() -> Fernet:
    if TOKEN_ENCRYPTION_KEY:
        raw = TOKEN_ENCRYPTION_KEY.encode()
        try:
            Fernet(raw)
            return Fernet(raw)
        except Exception:
            digest = hashlib.sha256(raw).digest()
            return Fernet(base64.urlsafe_b64encode(digest))
    # Development fallback is deterministic but never suitable for production.
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(b"posterfy-development-key").digest()))

def encrypt_token(value: str | None) -> str | None:
    return _fernet().encrypt(value.encode()).decode() if value else None

def decrypt_token(value: str | None) -> str | None:
    return _fernet().decrypt(value.encode()).decode() if value else None
