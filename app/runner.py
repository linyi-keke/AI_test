"""整体流程编排。

顺序：读运行快照 → 开浏览器 → 打开地址 → 逐步骤执行并断言 →
写库 → 生成报告 → 关浏览器。

状态全部落 SQLite，进程重启不会留下"永远在跑"的任务。
本机自用，同一时间只允许跑一个任务，用一把锁保证串行。
"""

import asyncio
import json
import random
import string
import sys
import traceback
from datetime import datetime
from pathlib import Path

from playwright.async_api import async_playwright

from app import (
    agent,
    browser,
    config,
    llm,
    login_state_crypto,
    report,
    repo,
    settings_store,
)
from app.login_state import match_login_state
from app.models import StepIn

class QueueFull(RuntimeError):
    """等待队列满了，接口层转成 429。"""


# FIFO 队列 + 固定数量 worker。批量/单条都走这里，不再用全局锁
QUEUE = asyncio.Queue(maxsize=config.MAX_QUEUE_SIZE)
_WORKERS = []
_STOPPING = False


def queue_size():
    return QUEUE.qsize()


def ensure_capacity(count=1):
    if QUEUE.qsize() + count > QUEUE.maxsize:
        raise QueueFull("前面排队的任务太多了，稍后再试")


def new_run_id():
    """时间戳 + 4 位随机后缀：人能看出什么时候跑的，又不会撞名。"""
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    suffix = "".join(random.choices(string.ascii_lowercase + string.digits, k=4))
    return f"{stamp}_{suffix}"


def schedule(run_id):
    """把一次运行放进 FIFO 队列，接口层立刻返回。"""
    try:
        QUEUE.put_nowait(run_id)
    except asyncio.QueueFull as exc:
        raise QueueFull("前面排队的任务太多了，稍后再试") from exc


def dispatch(run_ids, mode="parallel"):
    """批次入队：并行全排；逐条只排第一条，跑完由 worker 推下一条。"""
    if mode == "serial":
        if run_ids:
            schedule(run_ids[0])
        return
    for run_id in run_ids:
        schedule(run_id)


async def start_workers(count):
    global _STOPPING
    if _WORKERS:
        return
    _STOPPING = False
    for index in range(max(1, count)):
        _WORKERS.append(
            asyncio.create_task(_worker(index), name=f"run-worker-{index}")
        )


async def stop_workers():
    global _STOPPING
    _STOPPING = True
    workers = list(_WORKERS)
    _WORKERS.clear()
    for task in workers:
        task.cancel()
    if workers:
        await asyncio.gather(*workers, return_exceptions=True)


async def _worker(index):
    while True:
        run_id = await QUEUE.get()
        try:
            await run_task(run_id)
        except asyncio.CancelledError:
            raise
        except Exception:
            traceback.print_exc()
        finally:
            QUEUE.task_done()
            if not _STOPPING:
                try:
                    await _advance_batch(run_id)
                except asyncio.CancelledError:
                    raise
                except Exception:
                    # 推下一条失败不应该把 worker 弄死，其余任务还要继续
                    traceback.print_exc()


async def _advance_batch(run_id):
    """逐条执行：一条跑完后，把同批次的下一条放进队列。"""
    run = repo.get_run(run_id)
    if not run or not run.get("batch_id"):
        return
    batch = repo.get_batch(run["batch_id"])
    if not batch or batch.get("mode") != "serial":
        return
    next_run_id = repo.next_queued_run(batch["id"])
    if next_run_id:
        await QUEUE.put(next_run_id)


async def run_task(run_id):
    """执行一个运行。任何异常都要落到状态里，不能让前端一直转圈。"""
    try:
        await _execute(run_id)
    except Exception as exc:
        traceback.print_exc()
        run = repo.get_run(run_id)
        # 收尾时如果已经正常完成，不要被 finally 里的关闭异常改回失败
        if not run or run["status"] in ("queued", "running"):
            repo.abort_run_steps(run_id, f"运行中断：{exc}")
            repo.finish_run(
                run_id,
                status="failed",
                result="fail",
                summary=None,
                error=str(exc),
            )


def _precondition_base(run):
    text = (run.get("precondition") or "").strip()
    dep_id = run.get("depends_on_case_id")
    login_state_id = run.get("login_state_id")
    if not text and not dep_id and not login_state_id:
        return None
    return {
        "text": text,
        "dependency": None,
        "login_state": None,
        "check": None,
        "met": True,
        "blocked_reason": "",
    }


def _resolve_login_state(run):
    """解密并校验这次运行要用的登录态。返回 (storage_state, info, reason)。"""
    state_id = run.get("login_state_id")
    info = {
        "id": state_id,
        "name": run.get("login_state_name") or "",
        "status": "missing",
        "reason": "",
    }
    if not state_id:
        return None, info, ""

    saved = repo.get_login_state_secret(run["owner_id"], state_id)
    if not saved:
        info["reason"] = "登录态已被删除"
        return None, info, f"登录态「{info['name'] or '已删除'}」不存在，请重新配置"
    info["name"] = saved["name"]
    if not saved.get("state_encrypted"):
        info["reason"] = "登录态还没有保存"
        return None, info, f"登录态「{saved['name']}」还没有保存"

    try:
        state = login_state_crypto.decrypt_state(saved["state_encrypted"])
    except login_state_crypto.LoginStateCryptoError as exc:
        info["reason"] = str(exc)
        return None, info, f"登录态「{saved['name']}」不可用：{exc}"

    match = match_login_state(
        saved.get("domains", []), saved.get("origins", []), run["url"]
    )
    if not match["compatible"]:
        info["reason"] = match["reason"]
        return (
            None,
            info,
            f"登录态「{saved['name']}」和用例地址不匹配：{match['reason']}",
        )

    info["status"] = "used"
    return state, info, ""


def _dependency_result(run):
    """检查本批次里的前置用例是否已通过。依赖是强约束，不读历史。"""
    dep_case_id = run.get("depends_on_case_id")
    dep_run_id = run.get("depends_on_run_id")
    info = {
        "case_id": dep_case_id,
        "case_name": "",
        "run_id": dep_run_id or "",
        "status": "missing",
        "reason": "",
    }

    dep_run = repo.get_run(dep_run_id) if dep_run_id else None
    if dep_run:
        info["case_name"] = dep_run.get("case_name") or ""
        if dep_run["status"] == "done" and dep_run["result"] == "pass":
            info["status"] = "passed"
            return info, ""
        if dep_run["status"] in ("queued", "running"):
            info["status"] = "running"
            info["reason"] = f"前置用例「{info['case_name']}」还没有执行完成"
            return info, info["reason"]
        info["status"] = "failed"
        info["reason"] = f"前置用例「{info['case_name']}」未通过"
        return info, info["reason"]

    if dep_case_id:
        dep_case = repo.get_case(run["owner_id"], dep_case_id)
        if dep_case:
            info["case_name"] = dep_case["name"]

    info["reason"] = f"前置用例「{info['case_name'] or '未知用例'}」没有可用的运行记录"
    return info, info["reason"]


def _finish_blocked_by_precondition(run, steps, run_dir, info, reason):
    """前置条件不满足：步骤全部跳过，生成阻断报告，任务本身算正常收尾。"""
    info["met"] = False
    info["blocked_reason"] = reason

    repo.skip_run_steps(run["id"], reason)
    summary = {
        "total": len(steps),
        "pass": 0,
        "fail": 0,
        "blocked": 0,
        "skipped": len(steps),
    }
    repo.update_run(
        run["id"],
        precondition_json=json.dumps(info, ensure_ascii=False, default=str),
    )
    report.generate(run_dir, run["url"], [], summary, precondition=info)
    repo.finish_run(
        run["id"],
        status="done",
        result="blocked",
        summary=summary,
        report_path="report.html",
    )


async def _check_page_precondition(page, run, info, run_dir, settings):
    """打开页面后检查自然语言前置条件。返回阻断原因，空字符串表示通过。"""
    if not info or not info.get("text"):
        return ""

    try:
        summary, _handles, _values = await browser.read_page(
            page, config.MAX_ELEMENTS, config.MAX_PAGE_TEXT
        )
        check = await llm.check_precondition(
            info["text"],
            summary,
            run_dir / "start.png",
            settings=settings,
        )
    except Exception as exc:
        check = {
            "met": False,
            "reason": f"前置条件检查失败：{exc}",
            "evidence": "",
            "corrected": False,
        }

    info["check"] = check
    if check.get("met"):
        return ""

    reason = str(check.get("reason") or "").strip() or "页面状态不满足前置条件"
    return f"前置条件不满足：{reason}"


async def _execute(run_id):
    """真正干活的部分。所有内容都来自运行快照，不读实时用例。"""
    _check_windows_event_loop()

    run = repo.get_run(run_id)
    if not run:
        return
    if run["status"] not in ("queued", "running"):
        # 已被标成失败/完成（比如服务重启恢复），不再执行
        return

    steps = repo.get_run_steps(run_id)
    settings, _ = settings_store.resolve(run["owner_id"])

    if not settings.ready():
        raise RuntimeError(
            "模型网关没配置好，请到「系统设置」里补上接口地址和模型名称"
        )
    if not run["url"]:
        raise RuntimeError("这条用例没有填被测地址")

    run_dir = config.RUNS_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    precondition_info = _precondition_base(run)
    if precondition_info and run.get("depends_on_case_id"):
        dependency, reason = _dependency_result(run)
        precondition_info["dependency"] = dependency
        if reason:
            _finish_blocked_by_precondition(
                run, steps, run_dir, precondition_info, reason
            )
            return

    storage_state = None
    if precondition_info and run.get("login_state_id"):
        storage_state, login_info, reason = _resolve_login_state(run)
        precondition_info["login_state"] = login_info
        if reason:
            _finish_blocked_by_precondition(
                run, steps, run_dir, precondition_info, reason
            )
            return
        repo.touch_login_state_used(run["owner_id"], run["login_state_id"])

    repo.start_run(run_id)

    results = []
    failed_before = False
    fatal_break = False

    async with async_playwright() as playwright:
        browser_instance, page = await browser.launch(
            playwright,
            config.HEADLESS,
            config.VIEWPORT_WIDTH,
            config.VIEWPORT_HEIGHT,
            storage_state=storage_state,
        )

        try:
            await browser.open_url(page, run["url"], config.PAGE_OPEN_TIMEOUT)
            await browser.take_screenshot(page, run_dir / "start.png")

            if precondition_info:
                blocked_reason = await _check_page_precondition(
                    page, run, precondition_info, run_dir, settings
                )
                if blocked_reason:
                    _finish_blocked_by_precondition(
                        run, steps, run_dir, precondition_info, blocked_reason
                    )
                    return
                repo.update_run(
                    run_id,
                    precondition_json=json.dumps(
                        precondition_info, ensure_ascii=False, default=str
                    ),
                )

            for index, step_row in enumerate(steps, start=1):
                position = step_row["position"]
                repo.update_run(
                    run_id,
                    current=index,
                    current_desc=step_row["desc_text"],
                )
                repo.update_run_step(run_id, position, status="running")

                step = StepIn(
                    desc=step_row["desc_text"],
                    expect=step_row["expect_text"],
                )

                # 第一步：让模型把这一步操作完
                result = await agent.run_step(
                    page,
                    step,
                    run_dir / f"step_{position}",
                    settings=settings,
                )
                result["index"] = position
                result["failed_before"] = failed_before

                # 第二步：拿首尾截图和页面文字，让模型判断预期有没有达成
                try:
                    result["assert"] = await llm.assert_step(
                        step_desc=step.desc,
                        expect=step.expect,
                        before_shot=result["before"],
                        after_shot=result["after"],
                        after_summary=result["after_summary"],
                        new_pages=result.get("new_pages", []),
                        dialogs=result.get("dialogs", []),
                        settings=settings,
                    )
                except Exception as exc:
                    result["assert"] = {
                        "pass": False,
                        "reason": f"断言调用失败：{exc}",
                        "requirements": [],
                    }

                # 第三步：定这一步的最终状态。
                # 环境阻断（验证码/风控）即使断言碰巧通过也不能算 pass，
                # 否则整条运行会以“通过”收尾，产生假绿。
                result["status"] = _step_status(result)

                if result["status"] in ("fail", "blocked"):
                    failed_before = True

                repo.update_run_step(
                    run_id,
                    position,
                    status=result["status"],
                    duration=result.get("duration"),
                    blocked_reason=result.get("blocked_reason", ""),
                    assert_json=json.dumps(
                        result["assert"], ensure_ascii=False, default=str
                    ),
                    result_json=json.dumps(result, ensure_ascii=False, default=str),
                    before_rel=_relative(result.get("before"), run_dir),
                    after_rel=_relative(result.get("after"), run_dir),
                )
                results.append(result)

                # 任何一步被阻断（验证码/风控/超时/连续无效动作/模型异常），
                # 后面的步骤都建立在不确定的页面状态上，继续跑只会产生误导结果。
                # 立即收尾，把剩余步骤标记为跳过。
                if result.get("fatal") or result.get("status") == "blocked":
                    fatal_break = True
                    repo.skip_run_steps(
                        run_id,
                        "前面的步骤被阻断，后续步骤未执行："
                        + str(result.get("blocked_reason") or "未知原因"),
                    )
                    break

            summary = _summarize(results)
            if fatal_break:
                summary["total"] = len(steps)
                summary["skipped"] = max(0, len(steps) - len(results))
            if precondition_info:
                repo.update_run(
                    run_id,
                    precondition_json=json.dumps(
                        precondition_info, ensure_ascii=False, default=str
                    ),
                )
            report.generate(
                run_dir,
                run["url"],
                results,
                summary,
                precondition=precondition_info,
            )

            result_status = "pass"
            if summary["fail"]:
                result_status = "fail"
            elif summary["blocked"]:
                result_status = "blocked"

            repo.finish_run(
                run_id,
                status="done",
                result=result_status,
                summary=summary,
                report_path="report.html",
            )
        finally:
            await browser_instance.close()


def _step_status(result):
    """决定一步的最终状态。

    fatal 表示页面已经进入验证码/风控等环境阻断，这时断言再“通过”
    也不能算 pass，否则 run 会以通过收尾、后续步骤却被跳过。
    非 fatal 的阻断仍允许断言通过（报告里标“通过（有提示）”）。
    """
    if result.get("fatal"):
        return "blocked"
    assertion = result.get("assert") or {}
    if assertion.get("pass"):
        return "pass"
    if result.get("blocked"):
        return "blocked"
    return "fail"


def _summarize(results):
    """统计各状态的数量，报告和前端都用它。"""
    counts = {"pass": 0, "fail": 0, "blocked": 0, "skipped": 0}
    for item in results:
        status = item["status"]
        counts[status] = counts.get(status, 0) + 1
    return {"total": len(results), **counts}


def _relative(path, run_dir):
    """把绝对路径转成相对运行目录的路径，存库时不绑死机器路径。"""
    if not path:
        return ""
    try:
        return Path(path).resolve().relative_to(Path(run_dir).resolve()).as_posix()
    except (OSError, ValueError):
        return ""


def _check_windows_event_loop():
    """Windows 下确认当前事件循环支持启动子进程。

    Uvicorn 带 --reload 或 --workers 时会用 SelectorEventLoop，
    它不支持 create_subprocess_exec，Playwright 会直接抛 NotImplementedError。
    """
    if sys.platform != "win32":
        return

    loop = asyncio.get_running_loop()
    if not isinstance(loop, asyncio.ProactorEventLoop):
        raise RuntimeError(
            "Windows 下当前事件循环不支持启动浏览器子进程。"
            "请去掉 uvicorn 的 --reload/--workers 参数，"
            "或改用 `python run.py` 启动服务。"
        )
