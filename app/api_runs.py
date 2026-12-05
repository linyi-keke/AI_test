"""运行接口：单条运行、批量运行、批次查询、重跑失败项。"""

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app import config, repo, runner, settings_store
from app.auth import get_current_user
from app.login_state import match_login_state

router = APIRouter(prefix="/api", tags=["runs"])


class BatchIn(BaseModel):
    # 在模型层就限制数量，避免超大请求先落进 handler 再逐条查库
    case_ids: list[int] = Field(
        default_factory=list, max_length=config.MAX_BATCH_CASES
    )
    mode: str = "parallel"


def _artifact_url(run_id, relative):
    if not relative:
        return ""
    return f"/runs/{run_id}/{relative}"


def _elapsed(run):
    started = run.get("started_at")
    if not started:
        return None
    try:
        start = datetime.fromisoformat(started)
        finished = run.get("finished_at")
        end = datetime.fromisoformat(finished) if finished else datetime.now(timezone.utc)
        return round((end - start).total_seconds(), 1)
    except (TypeError, ValueError):
        return None


def serialize_run(run):
    steps = repo.get_run_steps(run["id"])

    precondition = None
    raw_precondition = run.get("precondition_json")
    if raw_precondition:
        try:
            precondition = json.loads(raw_precondition)
        except ValueError:
            precondition = None
    elif (
        run.get("precondition")
        or run.get("depends_on_case_id")
        or run.get("login_state_id")
    ):
        precondition = {
            "text": run.get("precondition") or "",
            "dependency": None,
            "login_state": (
                {
                    "id": run.get("login_state_id"),
                    "name": run.get("login_state_name") or "",
                    "status": "used",
                    "reason": "",
                }
                if run.get("login_state_id")
                else None
            ),
            "check": None,
            "met": True,
            "blocked_reason": "",
        }

    return {
        "id": run["id"],
        "status": run["status"],
        "result": run["result"],
        "url": run["url"],
        "set_id": run["set_id"],
        "case_id": run["case_id"],
        "batch_id": run.get("batch_id"),
        "depends_on_case_id": run.get("depends_on_case_id"),
        "login_state": (
            {
                "id": run.get("login_state_id"),
                "name": run.get("login_state_name") or "",
            }
            if run.get("login_state_id")
            else None
        ),
        "set_name": run["set_name"],
        "case_name": run["case_name"],
        "total": run["total"],
        "current": run["current"],
        "current_desc": run["current_desc"],
        "error": run["error"],
        "summary": run["summary"],
        "precondition": precondition,
        "created_at": run["created_at"],
        "started_at": run["started_at"],
        "finished_at": run["finished_at"],
        "duration": _elapsed(run),
        "report_url": (
            f"/runs/{run['id']}/{run['report_path']}" if run.get("report_path") else ""
        ),
        "steps": [
            {
                "position": step["position"],
                "desc": step["desc_text"],
                "expect": step["expect_text"],
                "status": step["status"],
                "duration": step["duration"],
                "blocked_reason": step["blocked_reason"],
                "assert": step["assert"],
                "before_url": _artifact_url(run["id"], step["before_rel"]),
                "after_url": _artifact_url(run["id"], step["after_rel"]),
            }
            for step in steps
        ],
    }


def _unique_run_id():
    for _ in range(10):
        run_id = runner.new_run_id()
        if not repo.get_run(run_id):
            return run_id
    raise HTTPException(status_code=500, detail="生成运行号失败，再试一次")


def _unique_batch_id():
    for _ in range(10):
        batch_id = runner.new_run_id()
        if not repo.get_batch(batch_id):
            return batch_id
    raise HTTPException(status_code=500, detail="生成批次号失败，再试一次")


def _check_settings(user):
    if not settings_store.is_configured(user["id"]):
        raise HTTPException(
            status_code=400,
            detail="请先在系统设置里配置模型服务（接口地址和模型名称）",
        )


def _case_snapshot(case, set_item):
    """把当前用例转成运行快照，顺便检查能不能跑。"""
    if not case["steps"]:
        raise HTTPException(
            status_code=400, detail=f"「{case['name']}」还没有步骤，先补上再执行"
        )
    url = (case.get("url") or "").strip() or (set_item.get("base_url") or "").strip()
    if not url:
        raise HTTPException(
            status_code=400, detail=f"「{case['name']}」没有被测地址，先补上再执行"
        )
    return {
        "case_id": case["id"],
        "case_name": case["name"],
        "url": url,
        "steps": case["steps"],
        "precondition": case.get("precondition") or "",
        "depends_on_case_id": case.get("depends_on_case_id"),
        "login_state_id": case.get("login_state_id"),
        "login_state_name": (case.get("login_state") or {}).get("name") or "",
    }


def _check_case_login_state(user, case, snapshot):
    state_id = snapshot.get("login_state_id")
    if not state_id:
        return
    state = repo.get_login_state(user["id"], state_id)
    if not state:
        raise HTTPException(
            status_code=400,
            detail=f"「{case['name']}」使用的登录态已被删除，请先修改用例",
        )
    if state.get("status") != "ready":
        raise HTTPException(
            status_code=400,
            detail=f"「{case['name']}」使用的登录态「{state['name']}」还没有保存",
        )

    match = match_login_state(state["domains"], state["origins"], snapshot["url"])
    if not match["compatible"]:
        raise HTTPException(
            status_code=400,
            detail=(
                f"「{case['name']}」使用的登录态「{state['name']}」和地址不匹配："
                f"{match['reason']}"
            ),
        )
    snapshot["login_state_name"] = state["name"]


def _missing_dependencies(user, cases):
    """返回缺失的依赖用例 {id: name}，包含链式祖先。"""
    selected = {case["id"]: case for case in cases}
    missing = {}
    seen = set()

    def walk(case, depth):
        if depth > 30:
            return
        dep_id = case.get("depends_on_case_id")
        if not dep_id:
            return
        if dep_id in seen:
            return
        seen.add(dep_id)

        dep = selected.get(dep_id)
        if dep:
            walk(dep, depth + 1)
            return

        dep_case = repo.get_case(user["id"], dep_id)
        if dep_case:
            missing[dep_id] = dep_case["name"]
            walk(dep_case, depth + 1)
        else:
            dependency = case.get("dependency") or {}
            missing[dep_id] = dependency.get("name") or "已删除的用例"

    for case in cases:
        walk(case, 0)
    return missing


def _topological_order(cases, user):
    """依赖在前、被依赖在后；有环直接 400。"""
    selected = {case["id"]: case for case in cases}
    visited = set()
    stack = []
    order = []

    def visit(case):
        case_id = case["id"]
        if case_id in visited:
            return
        if case_id in stack:
            index = stack.index(case_id)
            cycle_ids = stack[index:] + [case_id]
            names = [
                selected.get(item, {}).get("name")
                or (repo.get_case(user["id"], item) or {}).get("name")
                or str(item)
                for item in cycle_ids
            ]
            raise HTTPException(
                status_code=400,
                detail="前置依赖有环：" + " → ".join(names),
            )

        stack.append(case_id)
        dep_id = case.get("depends_on_case_id")
        if dep_id:
            dep = selected.get(dep_id)
            if not dep:
                dep = repo.get_case(user["id"], dep_id)
            if dep:
                visit(dep)
        stack.pop()
        visited.add(case_id)
        order.append(case)

    for case in cases:
        visit(case)
    return order


def _create_batch(user, set_item, cases, mode):
    if mode not in ("parallel", "serial"):
        raise HTTPException(status_code=400, detail="执行方式只能是 parallel 或 serial")
    if not cases:
        raise HTTPException(status_code=400, detail="至少勾选一条用例")

    # 去重，保留用户勾选顺序
    seen = set()
    unique_cases = []
    for case in cases:
        if case["id"] in seen:
            continue
        seen.add(case["id"])
        if case["set_id"] != set_item["id"]:
            raise HTTPException(status_code=400, detail="有用例不属于这个用例集")
        if case.get("dependency_missing"):
            raise HTTPException(
                status_code=400,
                detail=f"「{case['name']}」的依赖用例已被删除，请先修改用例",
            )
        unique_cases.append(case)

    if len(unique_cases) > config.MAX_BATCH_CASES:
        raise HTTPException(
            status_code=400, detail=f"一次最多执行 {config.MAX_BATCH_CASES} 条用例"
        )

    missing = _missing_dependencies(user, unique_cases)
    if missing:
        names = "、".join(f"「{name}」" for name in missing.values())
        raise HTTPException(
            status_code=400,
            detail=f"缺少前置用例{names}，请一起勾选",
        )

    ordered_cases = _topological_order(unique_cases, user)
    has_dependency = any(case.get("depends_on_case_id") for case in unique_cases)
    if has_dependency:
        mode = "serial"

    _check_settings(user)
    try:
        runner.ensure_capacity(len(ordered_cases))
    except runner.QueueFull as exc:
        raise HTTPException(status_code=429, detail=str(exc))

    items = []
    for position, case in enumerate(ordered_cases, start=1):
        snapshot = _case_snapshot(case, set_item)
        _check_case_login_state(user, case, snapshot)
        snapshot["run_id"] = _unique_run_id()
        snapshot["position"] = position
        items.append(snapshot)

    batch_id = _unique_batch_id()
    parallelism = config.MAX_PARALLEL_RUNS if mode == "parallel" else 1
    repo.create_batch(
        batch_id,
        user["id"],
        set_item["id"],
        set_item["name"],
        set_item.get("base_url") or "",
        mode,
        parallelism,
        items,
    )

    run_ids = [item["run_id"] for item in items]
    try:
        runner.dispatch(run_ids, mode)
    except runner.QueueFull as exc:
        for run_id in run_ids:
            repo.finish_run(
                run_id, status="failed", result="fail", summary=None, error=str(exc)
            )
        raise HTTPException(status_code=429, detail=str(exc))

    return batch_id, run_ids, mode


def _batch_case(run, run_map):
    precondition = None
    raw = run.get("precondition_json")
    if raw:
        try:
            precondition = json.loads(raw)
        except ValueError:
            precondition = None

    dep_run_id = run.get("depends_on_run_id")
    return {
        "run_id": run["id"],
        "case_id": run["case_id"],
        "case_name": run["case_name"],
        "position": run.get("batch_position", 0),
        "status": run["status"],
        "result": run["result"],
        "current": run["current"],
        "total": run["total"],
        "current_desc": run["current_desc"],
        "duration": _elapsed(run),
        "error": run["error"],
        "summary": run["summary"],
        "precondition": run.get("precondition") or "",
        "depends_on_case_id": run.get("depends_on_case_id"),
        "depends_on_case_name": run_map.get(dep_run_id, ""),
        "login_state_id": run.get("login_state_id"),
        "login_state_name": run.get("login_state_name") or "",
        "precondition_met": (
            precondition.get("met") if isinstance(precondition, dict) else None
        ),
        "precondition_blocked_reason": (
            precondition.get("blocked_reason")
            if isinstance(precondition, dict)
            else ""
        ),
        "report_url": (
            f"/runs/{run['id']}/{run['report_path']}" if run.get("report_path") else ""
        ),
    }


def _serialize_batch(batch):
    run_map = {run["id"]: run["case_name"] for run in batch["runs"]}
    return {
        "id": batch["id"],
        "set_id": batch["set_id"],
        "set_name": batch["set_name"],
        "url": batch["url"],
        "mode": batch["mode"],
        "parallelism": batch["parallelism"],
        "created_at": batch["created_at"],
        "status": batch["status"],
        "result": batch["result"],
        "progress": batch["progress"],
        "can_rerun_failures": batch["can_rerun_failures"],
        "cases": [_batch_case(run, run_map) for run in batch["runs"]],
    }


# ============================ 单条运行 ============================


@router.post("/cases/{case_id}/runs")
async def create_run(case_id: int, user=Depends(get_current_user)):
    case = repo.get_case(user["id"], case_id)
    if not case:
        raise HTTPException(status_code=404, detail="没有找到这条用例")

    if case.get("depends_on_case_id"):
        dependency = case.get("dependency") or {}
        name = dependency.get("name") or "依赖用例"
        raise HTTPException(
            status_code=400,
            detail=f"这条用例依赖「{name}」，请到用例集里批量执行，并同时勾选依赖用例",
        )

    set_item = repo.get_set(user["id"], case["set"]["id"])
    if not set_item:
        raise HTTPException(status_code=404, detail="没有找到这个用例集")
    snapshot = _case_snapshot(case, set_item)
    _check_case_login_state(user, case, snapshot)
    _check_settings(user)

    try:
        runner.ensure_capacity(1)
    except runner.QueueFull as exc:
        raise HTTPException(status_code=429, detail=str(exc))

    run_id = _unique_run_id()
    repo.create_run(
        run_id,
        user["id"],
        set_item["id"],
        case["id"],
        set_item["name"],
        case["name"],
        snapshot["url"],
        case["steps"],
        precondition=case.get("precondition") or "",
        login_state_id=snapshot.get("login_state_id"),
        login_state_name=snapshot.get("login_state_name", ""),
    )
    try:
        runner.schedule(run_id)
    except runner.QueueFull as exc:
        repo.finish_run(
            run_id, status="failed", result="fail", summary=None, error=str(exc)
        )
        raise HTTPException(status_code=429, detail=str(exc))
    return JSONResponse(status_code=202, content={"run_id": run_id})


# ============================ 批量运行 ============================


@router.post("/sets/{set_id}/runs")
async def create_batch_run(
    set_id: int, payload: BatchIn, user=Depends(get_current_user)
):
    set_item = repo.get_set(user["id"], set_id)
    if not set_item:
        raise HTTPException(status_code=404, detail="没有找到这个用例集")
    if not payload.case_ids:
        raise HTTPException(status_code=400, detail="至少勾选一条用例")

    # 先去重再查库：重复 ID 不应该放大成 N 次查询。
    case_ids = list(dict.fromkeys(payload.case_ids))
    if len(case_ids) > config.MAX_BATCH_CASES:
        raise HTTPException(
            status_code=400, detail=f"一次最多执行 {config.MAX_BATCH_CASES} 条用例"
        )

    cases = []
    for case_id in case_ids:
        case = repo.get_case(user["id"], case_id)
        if not case:
            raise HTTPException(status_code=404, detail="没有找到勾选的用例")
        cases.append(case)

    batch_id, run_ids, final_mode = _create_batch(
        user, set_item, cases, payload.mode or "parallel"
    )
    return JSONResponse(
        status_code=202,
        content={"batch_id": batch_id, "run_ids": run_ids, "mode": final_mode},
    )


@router.get("/batches/{batch_id}")
async def get_batch(batch_id: str, user=Depends(get_current_user)):
    batch = repo.get_batch(batch_id, user["id"])
    if not batch:
        raise HTTPException(status_code=404, detail="没有找到这一批执行")
    return _serialize_batch(batch)


@router.post("/batches/{batch_id}/rerun")
async def rerun_batch(batch_id: str, user=Depends(get_current_user)):
    batch = repo.get_batch(batch_id, user["id"])
    if not batch:
        raise HTTPException(status_code=404, detail="没有找到这一批执行")
    if batch["progress"]["done"] != batch["progress"]["total"]:
        raise HTTPException(status_code=400, detail="这一批还没跑完，等跑完再重跑")

    case_ids = repo.failed_case_ids(batch_id)
    if not case_ids:
        raise HTTPException(status_code=400, detail="这一批没有失败的用例")

    # 依赖失败被阻断的用例也要一起重跑，否则重跑完依赖项它仍然是阻断状态
    failed_run_ids = {
        run["id"] for run in batch["runs"] if run.get("result") == "fail"
    }
    failed_case_set = set(case_ids)
    for run in batch["runs"]:
        if run.get("result") != "blocked":
            continue
        try:
            precondition = json.loads(run.get("precondition_json") or "{}")
        except ValueError:
            precondition = {}
        dependency = precondition.get("dependency") or {}
        if (
            dependency.get("run_id") in failed_run_ids
            or dependency.get("case_id") in failed_case_set
        ):
            case_ids.append(run["case_id"])
    case_ids = list(dict.fromkeys(case_ids))

    set_item = repo.get_set(user["id"], batch["set_id"])
    if not set_item:
        raise HTTPException(status_code=400, detail="用例集已被删除，无法重跑")

    # 重跑失败项时，依赖用例即使上次通过了也要一起带上，
    # 否则不满足“依赖必须在同一批次先成功”的规则。
    cases = []
    seen = set()

    def add_case(case_id):
        if case_id in seen:
            return
        case = repo.get_case(user["id"], case_id)
        if not case:
            raise HTTPException(
                status_code=400, detail="有失败用例或它的依赖已被删除，无法重跑"
            )
        dep_id = case.get("depends_on_case_id")
        if dep_id:
            add_case(dep_id)
        seen.add(case_id)
        cases.append(case)

    for case_id in case_ids:
        add_case(case_id)

    new_batch_id, run_ids, final_mode = _create_batch(
        user, set_item, cases, batch["mode"]
    )
    return JSONResponse(
        status_code=202,
        content={
            "batch_id": new_batch_id,
            "run_ids": run_ids,
            "mode": final_mode,
        },
    )

# ============================ 查询 ============================


@router.get("/runs/{run_id}")
async def get_run(run_id: str, user=Depends(get_current_user)):
    run = repo.get_run(run_id, user["id"])
    if not run:
        raise HTTPException(status_code=404, detail="没有找到这次运行")
    return serialize_run(run)


@router.get("/cases/{case_id}/runs")
async def list_runs(case_id: int, limit: int = 5, user=Depends(get_current_user)):
    case = repo.get_case(user["id"], case_id)
    if not case:
        raise HTTPException(status_code=404, detail="没有找到这条用例")

    limit = max(1, min(limit, 20))
    return repo.list_runs_for_case(user["id"], case_id, limit)
