"""人工接管等待器。

一次运行遇到验证码时，在这里登记一个 Event。
前端调用 /resume 后 set 这个 Event，agent 继续执行。
"""

import asyncio

# run_id -> asyncio.Event
_WAITERS = {}


async def wait(run_id, timeout_seconds):
    """等待前端发来继续信号，超时返回 False。"""
    event = asyncio.Event()
    _WAITERS[run_id] = event
    try:
        await asyncio.wait_for(event.wait(), timeout=timeout_seconds)
        return True
    except asyncio.TimeoutError:
        return False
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
