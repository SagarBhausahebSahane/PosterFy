import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from fastapi import Depends, HTTPException, Request
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from .config import COOKIE_SECURE, CSRF_COOKIE_NAME, SESSION_COOKIE_NAME, SESSION_TTL_SECONDS
from .database import sessions, users

password_hasher = PasswordHasher(type=Type.ID)

def hash_password(password: str) -> str:
    return password_hasher.hash(password)

def verify_password(password: str, encoded: str) -> bool:
    try:
        return password_hasher.verify(encoded, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False

def _hash_session(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()

async def create_session(user_id: str) -> tuple[str, str]:
    token = secrets.token_urlsafe(48)
    csrf = secrets.token_urlsafe(32)
    await sessions.insert_one({"token_hash": _hash_session(token), "user_id": user_id, "csrf_token": csrf, "created_at": datetime.now(timezone.utc), "expires_at": datetime.now(timezone.utc) + timedelta(seconds=SESSION_TTL_SECONDS)})
    return token, csrf

def set_session_cookies(response, token: str, csrf: str) -> None:
    # The deployed frontend and API use different origins. Secure production
    # cookies therefore need SameSite=None for credentialed cross-origin fetches;
    # local HTTP development keeps the safer lax default.
    same_site = "none" if COOKIE_SECURE else "lax"
    options = {"max_age": SESSION_TTL_SECONDS, "httponly": True, "secure": COOKIE_SECURE, "samesite": same_site, "path": "/"}
    response.set_cookie(SESSION_COOKIE_NAME, token, **options)
    response.set_cookie(CSRF_COOKIE_NAME, csrf, max_age=SESSION_TTL_SECONDS, httponly=False, secure=COOKIE_SECURE, samesite=same_site, path="/")

async def get_current_user(request: Request):
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        raise HTTPException(401, "Login required")
    session = await sessions.find_one({"token_hash": _hash_session(token), "expires_at": {"$gt": datetime.now(timezone.utc)}}, {"_id": 0})
    if not session:
        raise HTTPException(401, "Session expired. Please log in again.")
    user = await users.find_one({"id": session["user_id"]}, {"_id": 0, "password_hash": 0})
    if not user:
        raise HTTPException(401, "User account not found")
    request.state.session = session
    return user

async def require_csrf(request: Request, user=Depends(get_current_user)):
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        provided = request.headers.get("X-CSRF-Token")
        if not provided or not secrets.compare_digest(provided, request.state.session["csrf_token"]):
            raise HTTPException(403, "CSRF validation failed")
    return user
