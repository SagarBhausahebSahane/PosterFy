import re
import secrets
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from ..auth import create_session, get_current_user, hash_password, require_csrf, set_session_cookies, verify_password
from ..config import CSRF_COOKIE_NAME, SESSION_COOKIE_NAME
from ..database import sessions, users
from ..schemas import LoginRequest, RegisterRequest

router = APIRouter(prefix="/api/auth", tags=["auth"])

def _email(value: str) -> str:
    value = value.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
        raise HTTPException(422, "Enter a valid email address")
    return value

def _public(user: dict) -> dict:
    return {"id": user["id"], "name": user["name"], "email": user["email"]}

@router.post("/register")
async def register(req: RegisterRequest, response: Response):
    if req.password != req.confirm_password: raise HTTPException(422, "Passwords do not match")
    email = _email(req.email)
    if await users.find_one({"email": email}): raise HTTPException(409, "An account with this email already exists")
    user = {"id": secrets.token_urlsafe(18), "name": req.name.strip(), "email": email, "password_hash": hash_password(req.password), "created_at": datetime.now(timezone.utc)}
    await users.insert_one(user)
    token, csrf = await create_session(user["id"])
    set_session_cookies(response, token, csrf)
    return {**_public(user), "csrf_token": csrf}

@router.post("/login")
async def login(req: LoginRequest, response: Response):
    user = await users.find_one({"email": _email(req.email)})
    if not user or not verify_password(req.password, user.get("password_hash", "")): raise HTTPException(401, "Invalid email or password")
    token, csrf = await create_session(user["id"])
    set_session_cookies(response, token, csrf)
    return {**_public(user), "csrf_token": csrf}

@router.get("/me")
async def me(user=Depends(get_current_user)):
    return _public(user)

@router.get("/csrf")
async def csrf(request: Request, user=Depends(get_current_user)):
    """Expose the session-bound CSRF token for a separate frontend origin."""
    return {"token": request.state.session["csrf_token"]}

@router.post("/logout")
async def logout(request: Request, response: Response, user=Depends(require_csrf)):
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if token:
        import hashlib
        await sessions.delete_one({"token_hash": hashlib.sha256(token.encode()).hexdigest()})
    response.delete_cookie(SESSION_COOKIE_NAME, path="/")
    response.delete_cookie(CSRF_COOKIE_NAME, path="/")
    return {"logged_out": True}
