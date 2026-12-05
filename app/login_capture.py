"""本机 headed 浏览器登录态捕获。

用户在浏览器窗口里自己完成登录，服务端在用户点“保存”时读取
Playwright storage_state。浏览器会话跨 HTTP 请求保存在内存里，
只支持单进程（当前项目就是单进程）。
"""

import asyncio
import secrets
import time

from playwright.async_api import async_playwright

from app import config


class LoginCaptureError(Exception):
    pass


class CaptureBusy(LoginCaptureError):
    pass


class CaptureNotFound(LoginCaptureError):
    pass


class CaptureClosed(LoginCaptureError):
    pass


_SESSIONS = {}
_LOCK = asyncio.Lock()


def _session_view(session):
    return {
        "id": session["id"],
        "status": session["status"],
        "login_url": session["login_url"],
        "name": session["name"],
        "profile_id": session["profile_id"],
        "elapsed": round(time.time() - session["started"], 1),
        "timeout": config.LOGIN_CAPTURE_TIMEOUT,
    }


async def _close_session(session):
    task = session.get("timeout_task")
    if task and task is not asyncio.current_task():
        task.cancel()
    for key in ("context", "browser"):
        obj = session.get(key)
        if obj is not None:
            try:
                await obj.close()
            except Exception:
                pass
    playwright = session.get("playwright")
    if playwright is not None:
        try:
            await playwright.stop()
        except Exception:
            pass
    session["status"] = "closed"


async def _timeout_session(capture_id):
    await asyncio.sleep(config.LOGIN_CAPTURE_TIMEOUT)
    session = _SESSIONS.get(capture_id)
    if not session or session["status"] != "waiting":
        return
    session["status"] = "expired"
    await _close_session(session)


def _check_alive(session):
    page = session.get("page")
    browser = session.get("browser")
    try:
        if page is None or page.is_closed():
            session["status"] = "closed"
            return False
    except Exception:
        session["status"] = "closed"
        return False
    try:
        if browser is not None and not browser.is_connected():
            session["status"] = "closed"
            return False
    except Exception:
        session["status"] = "closed"
        return False
    return True


async def start_capture(owner_id, name, login_url, profile_id=None):
    """启动一个 headed 浏览器窗口并打开登录页。"""
    async with _LOCK:
        for existing in list(_SESSIONS.values()):
            if existing["owner_id"] == owner_id and existing["status"] in (
                "waiting",
                "saving",
            ):
                if _check_alive(existing):
                    raise CaptureBusy("你已经有一个登录窗口开着，先完成或取消它")
                existing["status"] = "closed"
                await _close_session(existing)
                _SESSIONS.pop(existing["id"], None)

        playwright = await async_playwright().start()
        browser = None
        try:
            launch_options = {"headless": False}
            if config.BROWSER_EXECUTABLE:
                launch_options["executable_path"] = config.BROWSER_EXECUTABLE
            browser = await playwright.chromium.launch(**launch_options)
            context = await browser.new_context(
                viewport={
                    "width": config.VIEWPORT_WIDTH,
                    "height": config.VIEWPORT_HEIGHT,
                },
                locale="zh-CN",
            )
            page = await context.new_page()
            await page.goto(
                login_url,
                wait_until="domcontentloaded",
                timeout=config.PAGE_OPEN_TIMEOUT,
            )
        except Exception as exc:
            if browser is not None:
                try:
                    await browser.close()
                except Exception:
                    pass
            try:
                await playwright.stop()
            except Exception:
                pass
            raise LoginCaptureError(
                "没能打开登录页，请确认地址可访问，并且当前服务运行在有桌面的 Windows 会话里"
            ) from exc

        capture_id = secrets.token_urlsafe(18)
        session = {
            "id": capture_id,
            "owner_id": owner_id,
            "name": name,
            "login_url": login_url,
            "profile_id": profile_id,
            "playwright": playwright,
            "browser": browser,
            "context": context,
            "page": page,
            "status": "waiting",
            "started": time.time(),
        }
        _SESSIONS[capture_id] = session
        session["timeout_task"] = asyncio.create_task(_timeout_session(capture_id))
        return _session_view(session)


def get_capture(owner_id, capture_id):
    session = _SESSIONS.get(capture_id)
    if not session:
        raise CaptureNotFound("登录窗口不存在或已经关闭，请重新打开")
    if session["owner_id"] != owner_id:
        raise CaptureNotFound("登录窗口不存在或已经关闭，请重新打开")

    if session["status"] == "waiting" and not _check_alive(session):
        session["status"] = "closed"
    return _session_view(session)


async def snapshot_state(owner_id, capture_id):
    """读取当前 storage_state，不清空浏览器，校验失败时用户还能继续登录重试。"""
    session = _SESSIONS.get(capture_id)
    if not session or session["owner_id"] != owner_id:
        raise CaptureNotFound("登录窗口不存在或已经关闭，请重新打开")
    if session["status"] != "waiting":
        raise CaptureClosed("登录窗口已经关闭，请重新打开")
    if not _check_alive(session):
        session["status"] = "closed"
        raise CaptureClosed("登录窗口已经关闭，请重新打开")

    session["status"] = "saving"
    try:
        state = await session["context"].storage_state()
    except Exception as exc:
        session["status"] = "waiting"
        raise LoginCaptureError("读取登录态失败，请确认浏览器窗口还开着") from exc
    return state


async def resume_capture(owner_id, capture_id):
    """保存前校验失败时，把窗口恢复成等待状态，允许用户继续登录后重试。"""
    session = _SESSIONS.get(capture_id)
    if not session or session["owner_id"] != owner_id:
        return
    if session["status"] == "saving" and _check_alive(session):
        session["status"] = "waiting"


async def finish_capture(owner_id, capture_id):
    session = _SESSIONS.get(capture_id)
    if not session or session["owner_id"] != owner_id:
        return
    session["status"] = "saved"
    await _close_session(session)
    _SESSIONS.pop(capture_id, None)


async def cancel_capture(owner_id, capture_id):
    session = _SESSIONS.get(capture_id)
    if not session or session["owner_id"] != owner_id:
        raise CaptureNotFound("登录窗口不存在或已经关闭")
    session["status"] = "cancelled"
    await _close_session(session)
    _SESSIONS.pop(capture_id, None)


async def shutdown():
    for capture_id in list(_SESSIONS):
        session = _SESSIONS.pop(capture_id, None)
        if session:
            await _close_session(session)
