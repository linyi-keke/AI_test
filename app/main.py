"""接口入口。

三个接口：
- POST /api/runs          提交一次测试
- GET  /api/runs/{id}     查任务进度和结果（前端轮询用）
- GET  /                  打开填写页面

另外把 runs 目录挂成静态资源，报告和截图直接能访问。
"""

import asyncio

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app import config, human, runner
from app.models import RunIn

app = FastAPI(title="AI 测试")

# 后台任务的引用要存住，不然可能被 Python 回收掉，任务就悄悄停了
_background_tasks = set()


@app.post("/api/runs")
async def create_run(payload: RunIn):
    """提交一次测试，立刻返回任务号，实际执行在后台跑。"""
    if not payload.url.startswith("http"):
        raise HTTPException(status_code=400, detail="被测地址要以 http 开头")

    # 过滤掉空步骤，只保留填了内容的
    steps = [step for step in payload.steps if step.desc.strip()]
    if not steps:
        raise HTTPException(status_code=400, detail="至少要填一个步骤")

    # 同一秒提交两次会撞名，加个后缀区分
    run_id = runner.new_run_id()
    suffix = 1
    while run_id in runner.RUNS or (config.RUNS_DIR / run_id).exists():
        suffix += 1
        run_id = f"{runner.new_run_id()}_{suffix}"

    runner.RUNS[run_id] = {
        "status": "running",
        "total": len(steps),
        "current": 0,
        "current_desc": "",
        "results": [],
        "summary": None,
        "error": "",
        "waiting_human": False,
        "waiting_reason": "",
    }

    task = asyncio.create_task(runner.run_task(run_id, payload.url, steps))
    _background_tasks.add(task)
    # 任务结束后从集合里移除，避免越积越多
    task.add_done_callback(_background_tasks.discard)

    return {"run_id": run_id}


@app.get("/api/runs/{run_id}")
async def get_run(run_id: str):
    """查任务状态。前端每两秒调一次，直到状态不是 running。"""
    state = runner.RUNS.get(run_id)
    if not state:
        raise HTTPException(status_code=404, detail="没有这个任务")
    return JSONResponse(state)


@app.post("/api/runs/{run_id}/resume")
async def resume_run(run_id: str):
    """人工完成验证码后，通知暂停中的任务继续。"""
    state = runner.RUNS.get(run_id)
    if not state:
        raise HTTPException(status_code=404, detail="没有这个任务")
    if not state.get("waiting_human"):
        raise HTTPException(status_code=409, detail="当前没有等待人工验证")
    if not human.resume(run_id):
        raise HTTPException(status_code=409, detail="继续信号发送失败，请稍后重试")
    return {"ok": True}


@app.get("/")
async def index():
    """返回填写页面。"""
    return FileResponse(config.STATIC_DIR / "index.html")


# runs 目录要先建出来，不然挂载静态资源会报错
config.RUNS_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/runs", StaticFiles(directory=config.RUNS_DIR), name="runs")
