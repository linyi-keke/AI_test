"""登录态管理接口：多套登录态、headed 捕获、Cookie 导入、默认项、删除保护。"""

import json
import re
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, SecretStr

from app import config, login_capture, login_state_crypto, repo
from app.auth import get_current_user
from app.login_state import (
    LoginStateUrlError,
    match_login_state,
    normalize_url,
    summarize_storage_state,
)

router = APIRouter(prefix="/api/login-states", tags=["login-states"])

# Cookie 名允许的字符（RFC 6265 token），以及 Set-Cookie 里常见的属性名。
# 用户如果把 Response 的 Set-Cookie 粘进来，会命中属性名，给出明确提示。
COOKIE_NAME_RE = re.compile(r"^[!#$%&'*+\-.^_`|~0-9A-Za-z]+$")
COOKIE_ATTR_NAMES = {
    "path",
    "domain",
    "expires",
    "max-age",
    "secure",
    "httponly",
    "samesite",
    "priority",
    "partitioned",
}
MAX_COOKIE_HEADER = 16 * 1024
MAX_COOKIES = 50
MAX_COOKIE_VALUE = 4096


class CaptureIn(BaseModel):
    name: str = ""
    login_url: str = ""
    profile_id: int | None = None


class SaveCaptureIn(BaseModel):
    is_default: bool = False


class ProfilePatch(BaseModel):
    name: str | None = None
    is_default: bool | None = None


class ImportIn(BaseModel):
    # 在模型层限长，避免超大名称/URL 先占内存再被业务校验拒绝。
    # Cookie 不在模型层限长：Pydantic 的 422 会把超长输入回显到 detail，
    # 这里交给 _parse_cookie_header 做 16KB 校验并返回通用错误。
    name: str = Field(default="", max_length=40)
    login_url: str = Field(default="", max_length=2048)
    # SecretStr：即使请求对象被意外打进日志，repr 里也不会出现 Cookie 值
    cookie_header: SecretStr = SecretStr("")
    is_default: bool = False


def _clean_name(value):
    name = str(value or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="给这套登录态起个名字")
    if len(name) > 40:
        raise HTTPException(status_code=400, detail="登录态名称最多 40 个字")
    return name


def _clean_url(value):
    try:
        return normalize_url(value)
    except LoginStateUrlError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


def _parse_cookie_header(raw):
    """把浏览器 Request Headers 里的 Cookie 行解析成 name -> value。

    只接受单行 Cookie 请求头；值里允许出现 =，按第一个 = 分割即可。
    """
    header = str(raw or "").strip()
    if not header:
        raise HTTPException(status_code=400, detail="请粘贴浏览器里的 Cookie")
    if len(header) > MAX_COOKIE_HEADER:
        raise HTTPException(
            status_code=400, detail="Cookie 太长了，请确认只粘贴了需要的那一行"
        )
    if "\n" in header or "\r" in header:
        raise HTTPException(
            status_code=400,
            detail="Cookie 必须是单行，请从 Request Headers 复制一整行",
        )
    if header.lower().startswith("cookie:"):
        header = header[7:].strip()

    cookies = {}
    for chunk in header.split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        name, sep, value = chunk.partition("=")
        name = name.strip()
        if not sep or not name:
            continue
        if not COOKIE_NAME_RE.match(name):
            raise HTTPException(
                status_code=400,
                detail="Cookie 名称里有不支持的字符，请确认复制的是 Cookie 请求头",
            )
        if name.lower() in COOKIE_ATTR_NAMES:
            raise HTTPException(
                status_code=400,
                detail="看起来粘贴的是 Set-Cookie 响应头，请复制 Request Headers 里的 Cookie 行",
            )
        value = value.strip()
        if len(value) > MAX_COOKIE_VALUE:
            raise HTTPException(status_code=400, detail="某个 Cookie 的值太长了")
        # 同名 Cookie 只保留最后一个（浏览器最终发送的也是最后一个值）
        cookies[name] = value

    if not cookies:
        raise HTTPException(status_code=400, detail="没有解析到 Cookie，请检查格式")
    if len(cookies) > MAX_COOKIES:
        raise HTTPException(
            status_code=400, detail=f"一次最多导入 {MAX_COOKIES} 个 Cookie"
        )
    return cookies


def _state_from_cookie_header(login_url, cookie_header):
    """把 Cookie 请求头转成 Playwright storage_state。

    Cookie 按登录地址的 host 做 host-only，path=/。
    __Host- / __Secure- 前缀要求 https，否则浏览器本来也不会发送。
    """
    parsed = urlparse(login_url)
    host = (parsed.hostname or "").lower()
    secure = parsed.scheme == "https"
    cookies = _parse_cookie_header(cookie_header)

    if not secure and any(
        name.startswith(("__Secure-", "__Host-")) for name in cookies
    ):
        raise HTTPException(
            status_code=400,
            detail="Cookie 里有 __Secure-/__Host- 前缀，登录地址必须是 https://",
        )

    cookies_state = []
    for name, value in cookies.items():
        cookies_state.append(
            {
                "name": name,
                "value": value,
                "domain": host,
                "path": "/",
                "expires": -1,
                # Cookie 请求头不带 HttpOnly 标记。前缀 Cookie 按 HttpOnly 处理；
                # 其余保持非 HttpOnly，避免站点前端用 JS 读 Cookie 时行为不一致。
                "httpOnly": name.startswith(("__Secure-", "__Host-")),
                "secure": secure,
                "sameSite": "Lax",
            }
        )
    return {"cookies": cookies_state, "origins": []}


def _profile_view(item, url=None):
    view = {
        "id": item["id"],
        "name": item["name"],
        "login_url": item["login_url"],
        "domains": item.get("domains", []),
        "origins": item.get("origins", []),
        "cookie_count": item.get("cookie_count", 0),
        "origin_count": item.get("origin_count", 0),
        "is_default": bool(item.get("is_default")),
        "status": item.get("status", "ready"),
        "created_at": item.get("created_at"),
        "updated_at": item.get("updated_at"),
        "last_used_at": item.get("last_used_at"),
    }
    if url:
        view.update(match_login_state(view["domains"], view["origins"], url))
    return view


@router.get("")
async def list_login_states(url: str = "", user=Depends(get_current_user)):
    target = ""
    if url.strip():
        target = _clean_url(url)
    states = repo.list_login_states(user["id"])
    items = [_profile_view(state, target or None) for state in states]
    return {
        "items": items,
        "count": len(items),
        "max": config.LOGIN_STATE_MAX,
    }


@router.post("/import")
async def import_login_state(payload: ImportIn, user=Depends(get_current_user)):
    """从浏览器 Cookie 请求头导入登录态（无桌面/云端可用）。"""
    name = _clean_name(payload.name)
    login_url = _clean_url(payload.login_url)
    state = _state_from_cookie_header(
        login_url, payload.cookie_header.get_secret_value()
    )

    try:
        summary = summarize_storage_state(state)
    except LoginStateUrlError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    try:
        encrypted = login_state_crypto.encrypt_state(state)
    except login_state_crypto.LoginStateCryptoError:
        raise HTTPException(
            status_code=500, detail="登录态加密失败，请检查服务端密钥配置"
        )

    try:
        item = repo.create_login_state(
            user["id"],
            name,
            login_url,
            encrypted,
            summary["domains"],
            summary["origins"],
            summary["cookie_count"],
            summary["origin_count"],
            is_default=payload.is_default,
        )
    except repo.DuplicateLoginState:
        raise HTTPException(status_code=400, detail="已有一套同名登录态")
    except repo.LoginStateLimit:
        raise HTTPException(
            status_code=400,
            detail=f"最多保存 {config.LOGIN_STATE_MAX} 套登录态，先删一套再新建",
        )

    return _profile_view(item)


@router.post("/captures")
async def start_capture(payload: CaptureIn, user=Depends(get_current_user)):
    profile = None
    if payload.profile_id is not None:
        profile = repo.get_login_state(user["id"], payload.profile_id)
        if not profile:
            raise HTTPException(status_code=404, detail="这套登录态不存在")
        name = _clean_name(payload.name or profile["name"])
        login_url = _clean_url(payload.login_url or profile["login_url"])
    else:
        name = _clean_name(payload.name)
        login_url = _clean_url(payload.login_url)
        count = repo.count_login_states(user["id"])
        if count >= config.LOGIN_STATE_MAX:
            raise HTTPException(
                status_code=400,
                detail=f"最多保存 {config.LOGIN_STATE_MAX} 套登录态，先删一套再新建",
            )
        if any(item["name"] == name for item in repo.list_login_states(user["id"])):
            raise HTTPException(status_code=400, detail="已有一套同名登录态")

    try:
        capture = await login_capture.start_capture(
            user["id"], name, login_url, payload.profile_id
        )
    except login_capture.CaptureBusy as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except login_capture.LoginCaptureError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return capture


@router.get("/captures/{capture_id}")
async def get_capture(capture_id: str, user=Depends(get_current_user)):
    try:
        return login_capture.get_capture(user["id"], capture_id)
    except login_capture.CaptureNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/captures/{capture_id}/save")
async def save_capture(
    capture_id: str,
    payload: SaveCaptureIn,
    user=Depends(get_current_user),
):
    try:
        capture = login_capture.get_capture(user["id"], capture_id)
    except login_capture.CaptureNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    if capture["status"] != "waiting":
        raise HTTPException(status_code=400, detail="这个登录窗口已经关闭，请重新打开")

    try:
        state = await login_capture.snapshot_state(user["id"], capture_id)
        summary = summarize_storage_state(state)
        encrypted = login_state_crypto.encrypt_state(state)
    except login_capture.LoginCaptureError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except (LoginStateUrlError, login_state_crypto.LoginStateCryptoError) as exc:
        await login_capture.resume_capture(user["id"], capture_id)
        raise HTTPException(status_code=400, detail=str(exc))

    try:
        if capture["profile_id"]:
            fields = {
                "name": capture["name"],
                "login_url": capture["login_url"],
                "state_encrypted": encrypted,
                "domains_json": json.dumps(summary["domains"], ensure_ascii=False),
                "origins_json": json.dumps(summary["origins"], ensure_ascii=False),
                "cookie_count": summary["cookie_count"],
                "origin_count": summary["origin_count"],
            }
            if payload.is_default:
                fields["is_default"] = 1
            item = repo.update_login_state(
                user["id"], capture["profile_id"], fields
            )
            if not item:
                raise HTTPException(
                    status_code=404, detail="这套登录态已经被删除，请重新新建"
                )
        else:
            item = repo.create_login_state(
                user["id"],
                capture["name"],
                capture["login_url"],
                encrypted,
                summary["domains"],
                summary["origins"],
                summary["cookie_count"],
                summary["origin_count"],
                is_default=payload.is_default,
            )
    except repo.DuplicateLoginState:
        await login_capture.resume_capture(user["id"], capture_id)
        raise HTTPException(status_code=400, detail="已有一套同名登录态")
    except repo.LoginStateLimit:
        await login_capture.resume_capture(user["id"], capture_id)
        raise HTTPException(
            status_code=400,
            detail=f"最多保存 {config.LOGIN_STATE_MAX} 套登录态",
        )
    except HTTPException:
        await login_capture.resume_capture(user["id"], capture_id)
        raise
    except Exception as exc:
        await login_capture.resume_capture(user["id"], capture_id)
        raise HTTPException(status_code=500, detail=f"保存登录态失败：{exc}")

    await login_capture.finish_capture(user["id"], capture_id)
    return _profile_view(item)


@router.delete("/captures/{capture_id}")
async def cancel_capture(capture_id: str, user=Depends(get_current_user)):
    try:
        await login_capture.cancel_capture(user["id"], capture_id)
    except login_capture.CaptureNotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return {"ok": True}


@router.put("/{state_id}")
async def update_profile(
    state_id: int, payload: ProfilePatch, user=Depends(get_current_user)
):
    fields = {}
    if payload.name is not None:
        fields["name"] = _clean_name(payload.name)
    if payload.is_default is not None:
        fields["is_default"] = 1 if payload.is_default else 0
    try:
        item = repo.update_login_state(user["id"], state_id, fields)
    except repo.DuplicateLoginState:
        raise HTTPException(status_code=400, detail="已有一套同名登录态")
    if not item:
        raise HTTPException(status_code=404, detail="这套登录态不存在")
    return _profile_view(item)


@router.delete("/{state_id}")
async def delete_profile(state_id: int, user=Depends(get_current_user)):
    try:
        deleted = repo.delete_login_state(user["id"], state_id)
    except repo.LoginStateInUse as exc:
        raise HTTPException(
            status_code=400,
            detail=f"还有 {exc.count} 条用例在使用这套登录态，先把用例改掉再删除",
        )
    if not deleted:
        raise HTTPException(status_code=404, detail="这套登录态不存在")
    return {"ok": True}
