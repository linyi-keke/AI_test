"""接口入口。

页面是静态 HTML（登录守卫在 pages.py），数据走 /api。
启动时建库、恢复中断的运行、清理过期会话。
"""

from contextlib import asynccontextmanager
from urllib.parse import urlparse

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app import (
    api_cases,
    api_login_states,
    api_runs,
    api_settings,
    auth,
    config,
    db,
    login_capture,
    pages,
    repo,
    runner,
)


@asynccontextmanager
async def lifespan(_app):
    db.init_db()
    # 上次进程没跑完的任务不可能续上，统一标失败，避免前端一直转圈
    repo.mark_stale_runs()
    repo.delete_expired_sessions()

    # 有头模式（调试看浏览器）强制单并发，避免同时弹好几个窗口
    workers = 1 if not config.HEADLESS else config.MAX_PARALLEL_RUNS
    await runner.start_workers(workers)
    try:
        yield
    finally:
        await login_capture.shutdown()
        await runner.stop_workers()


app = FastAPI(title="轻测", lifespan=lifespan)


def _origin_allowed(origin, host, forwarded_proto=""):
    """判断 Origin 是否与本次请求同源。

    反向代理必须把浏览器原始 Host（含端口）转发过来：
    Nginx 用 ``$http_host``，不能用 ``$host``（``$host`` 会丢掉端口）。
    否则从 http://IP:8080 进来的请求，Origin 带 :8080、Host 不带，
    所有写接口都会被误判成跨站。

    TLS 终结在反向代理时，scheme 以 X-Forwarded-Proto 为准。
    """
    try:
        parsed = urlparse(origin)
    except ValueError:
        return False
    if parsed.scheme not in ("http", "https") or not parsed.netloc or not host:
        return False
    if parsed.netloc.lower() != host.lower():
        return False

    proto = (forwarded_proto or "").split(",")[0].strip().lower()
    if proto and parsed.scheme != proto:
        return False
    return True


@app.get("/sandbox")
async def sandbox():
    """本地自测沙箱（静态控件页），用例可以直接指向它。"""
    return FileResponse(config.STATIC_DIR / "sandbox.html")


@app.middleware("http")
async def same_origin_guard(request: Request, call_next):
    """写接口只接受同源请求。

    Cookie 已经是 SameSite=Lax，这里再加一道 Origin 检查，
    防止同站子域或反向代理配置错误带来的 CSRF 面。
    """
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.url.path.startswith(
        "/api/"
    ):
        origin = request.headers.get("origin")
        if origin and not _origin_allowed(
            origin,
            request.headers.get("host", ""),
            request.headers.get("x-forwarded-proto", ""),
        ):
            return JSONResponse(status_code=403, content={"detail": "跨站请求被拒绝"})
    return await call_next(request)


@app.middleware("http")
async def cache_headers(request: Request, call_next):
    """HTML 和接口禁止缓存，静态资源每次协商。

    这个项目没有给 css/js 加版本号，如果浏览器强缓存了旧页面，
    升级后会出现「先看到旧页、刷新才变新页」的假象。
    - 页面/跳转/接口：no-store，永远回源
    - 静态资源：no-cache，用 ETag 协商，文件改了下次一定拿到新的
    """
    response = await call_next(request)
    if request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
    else:
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


app.include_router(auth.router)
app.include_router(api_cases.router)
app.include_router(api_settings.router)
app.include_router(api_login_states.router)
app.include_router(api_runs.router)
app.include_router(pages.router)

config.STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=config.STATIC_DIR), name="static")
