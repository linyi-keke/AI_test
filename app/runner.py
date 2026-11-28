"""整体流程编排。

顺序是：开浏览器 → 打开地址 → 逐步骤执行并断言 → 生成报告 → 关浏览器。
本机自用，同一时间只允许跑一个任务，用一把锁保证串行。
"""

import asyncio
import sys
import traceback
from datetime import datetime

from playwright.async_api import async_playwright

from app import agent, browser, config, human, llm, report

# 所有任务的状态都存在这个字典里，前端靠轮询读它。
# key 是任务号，value 里记录进度、每个步骤的结果、最终汇总。
RUNS = {}

# 同一时间只跑一个任务。第二个任务会等第一个跑完
_LOCK = asyncio.Lock()


def new_run_id():
    """用当前时间当任务号，人能一眼看出是什么时候跑的。"""
    return datetime.now().strftime("%Y%m%d_%H%M%S")


async def run_task(run_id, url, steps):
    """后台执行一次测试。这个函数由接口层创建成异步任务，不阻塞请求。"""
    state = RUNS[run_id]
    run_dir = config.RUNS_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    async with _LOCK:
        try:
            await _execute(state, run_dir, run_id, url, steps)
        except Exception as exc:
            # 任何没预料到的错误都要落到状态里，不能只打日志，否则前端一直转圈。
            # 界面上只显示一句话，完整堆栈打到服务端日志，方便排查
            state["status"] = "failed"
            state["error"] = str(exc)
            traceback.print_exc()


async def _execute(state, run_dir, run_id, url, steps):
    """真正干活的部分。"""
    _check_windows_event_loop()

    # 先确认模型网关配好了，避免开了浏览器才发现调不了模型
    llm.check_config()

    results = []
    # 记录前面有没有失败或阻断的步骤。
    # 有的话，后面的步骤虽然照常执行，但结果可能受页面状态影响，报告里要标出来
    failed_before = False

    async with async_playwright() as playwright:
        # 人工接管必须有可见窗口；普通模式仍按 HEADLESS 配置
        headless = config.HEADLESS and not config.HUMAN_TAKEOVER
        browser_instance, page = await browser.launch(
            playwright,
            headless,
            config.VIEWPORT_WIDTH,
            config.VIEWPORT_HEIGHT,
        )

        async def captcha_solved():
            """人工操作后页面是否已经出现验证成功状态。

            验证码成功提示可能在 iframe 里，所以把各 frame 的可见文字都收一遍。
            """
            texts = []
            for frame in page.frames:
                try:
                    texts.append(
                        await frame.evaluate(
                            "() => (document.body && document.body.innerText || '').slice(0, 5000)"
                        )
                    )
                except Exception:
                    continue

            text = "\n".join(texts)
            lowered = text.lower()
            return any(
                word in text or word.lower() in lowered
                for word in config.HUMAN_SUCCESS_KEYWORDS
            )

        # 同一次运行里人工处理过一次验证码后，后续步骤不再重复暂停；
        # 验证码 Demo 页面即使验证通过，正文里也常保留「滑动拼图」等关键词
        captcha_handled = False

        async def handle_human_wait(reason):
            """暂停当前任务，等人工完成验证码。

            优先自动检测成功文案；检测不到时，等前端点「完成验证，继续」。
            """
            nonlocal captcha_handled
            state["waiting_human"] = True
            state["waiting_reason"] = reason
            try:
                resumed = await human.wait(
                    run_id,
                    config.CAPTCHA_WAIT_SECONDS,
                    check_done=captcha_solved if config.HUMAN_AUTO_RESUME else None,
                    interval=config.HUMAN_POLL_INTERVAL_SECONDS,
                )
            finally:
                state["waiting_human"] = False
                state["waiting_reason"] = ""

            if resumed:
                captcha_handled = True
                # 人工完成验证后，把 cookies / localStorage 存下来给后续运行复用
                try:
                    await browser.save_storage_state(page.context)
                except Exception:
                    pass
            return resumed

        try:
            await browser.open_url(page, url, config.PAGE_OPEN_TIMEOUT)
            # 留一张进入页面时的初始图，排查问题时有参照
            await browser.take_screenshot(page, run_dir / "start.png")

            for index, step in enumerate(steps, start=1):
                state["current"] = index
                state["current_desc"] = step.desc

                # 第一步：让模型把这一步操作完
                result = await agent.run_step(
                    page,
                    step,
                    run_dir / f"step_{index}",
                    human_wait=handle_human_wait if config.HUMAN_TAKEOVER else None,
                    skip_captcha=captcha_handled,
                )
                result["index"] = index
                # 前面的步骤失败过，这一步的结果可能受页面状态影响，先标出来
                result["failed_before"] = failed_before

                # 第二步：拿开始截图、结束截图和页面文字，让模型判断预期有没有达成
                try:
                    result["assert"] = await llm.assert_step(
                        step_desc=step.desc,
                        expect=step.expect,
                        before_shot=result["before"],
                        after_shot=result["after"],
                        after_summary=result["after_summary"],
                        # 这一步如果打开了新标签页，把新页面的截图和地址也交给模型，
                        # 否则模型只看到原页面没变化，会误判成操作失败
                        new_pages=result.get("new_pages", []),
                        # 弹窗同样截图拍不到，把记录的弹窗内容当文字证据交给模型
                        dialogs=result.get("dialogs", []),
                    )
                except Exception as exc:
                    # 断言本身失败不能算通过，按未达成处理，并把原因写进报告
                    result["assert"] = {
                        "pass": False,
                        "reason": f"断言调用失败：{exc}",
                        "requirements": [],
                    }

                # 第三步：定这一步的最终状态。
                # 断言说结果对，就算通过。执行过程有波折（比如等满了轮数）是过程问题，
                # 不该用它否定结果，否则会把本来成功的用例判成失败，还会连累后面的步骤
                if result["assert"].get("pass"):
                    result["status"] = "pass"
                elif result["blocked"]:
                    result["status"] = "blocked"
                else:
                    result["status"] = "fail"

                # 记下失败，后面的步骤会在报告里带上「结果可能受影响」的提示
                if result["status"] in ("fail", "blocked"):
                    failed_before = True

                results.append(result)
                state["results"] = results  # 每跑完一步就更新，前端能看到实时进度

            summary = _summarize(results)
            report.generate(run_dir, url, results, summary)

            state["summary"] = summary
            state["status"] = "done"
        finally:
            if config.HUMAN_TAKEOVER:
                try:
                    await browser.save_storage_state(page.context)
                except Exception:
                    pass
            await browser_instance.close()


def _summarize(results):
    """统计各状态的数量，报告和前端都用它。"""
    counts = {"pass": 0, "fail": 0, "blocked": 0, "skipped": 0}
    for item in results:
        status = item["status"]
        counts[status] = counts.get(status, 0) + 1
    return {"total": len(results), **counts}


def _check_windows_event_loop():
    """Windows 下确认当前事件循环支持启动子进程。

    Uvicorn 带 --reload 或 --workers 时会用 SelectorEventLoop，
    它不支持 create_subprocess_exec，Playwright 会直接抛 NotImplementedError。
    与其让用户看一长串堆栈，不如在这里提前给出可操作的提示。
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
