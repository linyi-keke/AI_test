"""注册、登录、会话与当前用户依赖。

登录态放在服务端 sessions 表，Cookie 只带随机令牌：
- 服务端能主动注销
- 令牌不可枚举
- 改密码/踢下线只删一行
"""

import os
import re
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel

from app import repo, security, settings_store

router = APIRouter(prefix="/api/auth", tags=["auth"])

SESSION_COOKIE = "sid"
SESSION_DAYS = 30
# 本地 http 调试需要 false；上 HTTPS 后设 SESSION_COOKIE_SECURE=true
COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"

USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,20}$")


class RegisterIn(BaseModel):
    username: str
    nickname: str = ""
    password: str


class LoginIn(BaseModel):
    username: str
    password: str


def user_public(user):
    return {
        "id": user["id"],
        "username": user["username"],
        "display_name": user["display_name"],
    }


def _set_session(response, user_id, user_agent=""):
    token = security.new_session_token()
    expires = datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)
    repo.create_session(user_id, token, expires.isoformat(timespec="seconds"), user_agent)
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        max_age=SESSION_DAYS * 24 * 3600,
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
        path="/",
    )


def get_current_user(request: Request):
    token = request.cookies.get(SESSION_COOKIE)
    user = repo.get_user_by_session(token)
    if not user:
        raise HTTPException(status_code=401, detail="未登录")
    return user


def get_optional_user(request: Request):
    return repo.get_user_by_session(request.cookies.get(SESSION_COOKIE))


@router.post("/register")
async def register(payload: RegisterIn, request: Request, response: Response):
    username = payload.username.strip()
    nickname = payload.nickname.strip()
    password = payload.password

    if not USERNAME_RE.match(username):
        raise HTTPException(
            status_code=400, detail="用户名要 3–20 位，只能用字母、数字和下划线"
        )
    if len(password) < 6:
        raise HTTPException(status_code=400, detail="密码至少 6 位")
    if len(password) > 128:
        raise HTTPException(status_code=400, detail="密码太长了")
    if len(nickname) > 20:
        raise HTTPException(status_code=400, detail="昵称最多 20 个字")

    try:
        user = repo.create_user(
            username,
            security.hash_password(password),
            nickname or username,
        )
    except repo.DuplicateUsername:
        raise HTTPException(status_code=400, detail="这个用户名已经有人用了")

    _set_session(response, user["id"], request.headers.get("user-agent", ""))
    return {"user": user_public(user)}


@router.post("/login")
async def login(payload: LoginIn, request: Request, response: Response):
    user = repo.get_user_by_username(payload.username.strip())
    if not user or not security.verify_password(payload.password, user["password_hash"]):
        # 不区分「用户不存在」和「密码错」，避免被拿来枚举用户名
        raise HTTPException(status_code=401, detail="用户名或密码不对，再试一次。")

    repo.touch_login(user["id"])
    repo.delete_expired_sessions()
    _set_session(response, user["id"], request.headers.get("user-agent", ""))
    return {"user": user_public(user)}


@router.post("/logout")
async def logout(request: Request, response: Response):
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        repo.delete_session(token)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


@router.get("/me")
async def me(user=Depends(get_current_user)):
    return {
        "user": user_public(user),
        "settings_configured": settings_store.is_configured(user["id"]),
    }
