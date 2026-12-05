"""页面路由与运行产物。

页面本身是静态 HTML，数据由前端 fetch 接口拿；
这里只负责登录守卫和把 HTML 发回去。
"""

from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse

from app import config, repo
from app.auth import SESSION_COOKIE

router = APIRouter()


def _current_user(request: Request):
    return repo.get_user_by_session(request.cookies.get(SESSION_COOKIE))


def _login_redirect(request: Request):
    target = request.url.path
    if request.url.query:
        target += "?" + request.url.query
    return RedirectResponse(url=f"/login?next={quote(target)}", status_code=302)


def _page(request: Request, filename):
    if not _current_user(request):
        return _login_redirect(request)
    path = Path(config.STATIC_DIR) / filename
    if not path.is_file():
        raise HTTPException(status_code=500, detail=f"页面文件缺失：{filename}")
    return FileResponse(path)


@router.get("/")
async def index(request: Request):
    if _current_user(request):
        return RedirectResponse(url="/home", status_code=302)
    return RedirectResponse(url="/login", status_code=302)


@router.get("/login")
async def login_page(request: Request):
    if _current_user(request):
        return RedirectResponse(url="/home", status_code=302)
    return FileResponse(Path(config.STATIC_DIR) / "login.html")


@router.get("/home")
async def home_page(request: Request):
    return _page(request, "home.html")


@router.get("/sets")
async def sets_page(request: Request):
    return _page(request, "sets.html")


@router.get("/sets/{set_id:int}")
async def cases_page(request: Request, set_id: int):
    return _page(request, "cases.html")


@router.get("/editor/{case_id:int}")
async def editor_page(request: Request, case_id: int):
    return _page(request, "editor.html")


@router.get("/login-state")
async def login_state_page(request: Request):
    return _page(request, "login_state.html")


@router.get("/settings")
async def settings_page(request: Request):
    return _page(request, "settings.html")


@router.get("/runs/{run_id}")
async def run_page(request: Request, run_id: str):
    # 单条和批量共用同一套三段式执行页；前端文件上线前先回退到旧版
    target = Path(config.STATIC_DIR) / "execution.html"
    if not target.is_file():
        target = Path(config.STATIC_DIR) / "run.html"
    return _page(request, target.name)


@router.get("/batches/{batch_id}")
async def batch_page(request: Request, batch_id: str):
    target = Path(config.STATIC_DIR) / "execution.html"
    if not target.is_file():
        raise HTTPException(status_code=500, detail="执行页文件缺失：execution.html")
    return _page(request, target.name)


@router.get("/quick")
async def quick_page(request: Request):
    # 旧版临时跑页面迁移到新引擎排在下一阶段，先回首页
    if not _current_user(request):
        return _login_redirect(request)
    return RedirectResponse(url="/home", status_code=302)


@router.get("/runs/{run_id}/{filename:path}")
async def run_artifact(request: Request, run_id: str, filename: str):
    user = _current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="未登录")

    run = repo.get_run(run_id, user["id"])
    if not run:
        # 别人的运行一律 404，不暴露是否存在
        raise HTTPException(status_code=404, detail="没有找到这次运行")

    base = (Path(config.RUNS_DIR) / run_id).resolve()
    target = (base / filename).resolve()
    if base not in target.parents and target != base:
        raise HTTPException(status_code=404, detail="没有找到这个文件")
    if not target.is_file():
        raise HTTPException(status_code=404, detail="没有找到这个文件")

    return FileResponse(target)
