"""人工接管等待器。

一次运行遇到验证码时，在这里登记一个 Event。
前端调用 /resume 后 set 这个 Event，agent 继续执行。
"""

import asyncio

# run_id -> asyncio.Event
_WAITERS = {}


async def wait(run_id, timeout_seconds, check_done=None, interval=2.0):
    """等待前端继续信号，或人工完成后页面出现成功状态。

    check_done 是可选异步回调，返回 True 表示验证已完成。
    这样人工拖完滑块后不需要再切回控制页点按钮。
    """
    event = asyncio.Event()
    _WAITERS[run_id] = event
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout_seconds

    try:
        while True:
            if event.is_set():
                return True

            if check_done:
                try:
                    if await check_done():
                        return True
                except Exception:
                    # 页面跳转/刷新导致读取失败时，下一轮再试
                    pass

            remaining = deadline - loop.time()
            if remaining <= 0:
                return False

            try:
                await asyncio.wait_for(event.wait(), timeout=min(interval, remaining))
                return True
            except asyncio.TimeoutError:
                continue
    finally:
        if _WAITERS.get(run_id) is event:
            _WAITERS.pop(run_id, None)


def resume(run_id):
    """通知等待中的运行继续。"""
    event = _WAITERS.get(run_id)
    if not event:
        return False
    event.set()
    return True
