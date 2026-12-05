"""验证 iframe 内的验证码能被识别，并且整条运行立即停止。"""

import asyncio
import json
import shutil
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from playwright.async_api import async_playwright  # noqa: E402

from app import agent, browser, config, db, repo, runner, security, settings_store  # noqa: E402

DB_PATH = ROOT / ".tmp" / "captcha_e2e.db"
RUN_IDS = []
PORT = 8030
PAGE = """
<!doctype html><html><head><meta charset="utf-8"><title>Shop</title></head>
<body style="font-family:sans-serif">
<h1>测试商城</h1>
<iframe style="width:700px;height:220px;border:1px solid #ddd"
 srcdoc="<html><body style='font-size:24px;text-align:center;padding-top:50px'>
 亲，请拖动下方滑块完成验证
 </body></html>"></iframe>
</body></html>
"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = PAGE.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


async def main():
    db.init_db(DB_PATH)
    user = repo.create_user("captcha", security.hash_password("123456"), "验证码")
    settings_store.save(
        user["id"],
        "http://127.0.0.1:8012/chat/completions",
        "fake-model",
        True,
        api_key="sk-fake",
    )
    set_item = repo.create_set(
        user["id"], "验证码集", "", f"http://127.0.0.1:{PORT}/page"
    )
    case = repo.create_case(user["id"], set_item["id"], "验证码用例")
    steps = [
        {"desc": "点击商品", "expect": "出现商品"},
        {"desc": "加入购物车", "expect": "加入成功"},
        {"desc": "去购物车", "expect": "购物车有商品"},
    ]
    case = repo.save_case(user["id"], case["id"], "验证码用例", "", steps)

    # 直接读页面，确认 iframe 文案和规则识别
    async with async_playwright() as playwright:
        browser_instance, page = await browser.launch(
            playwright,
            True,
            config.VIEWPORT_WIDTH,
            config.VIEWPORT_HEIGHT,
        )
        try:
            await page.goto(
                f"http://127.0.0.1:{PORT}/page",
                wait_until="domcontentloaded",
            )
            summary, _, _ = await browser.read_page(
                page, config.MAX_ELEMENTS, config.MAX_PAGE_TEXT
            )
            print("frame_text:", summary.get("frame_text"))
            print("frame_urls:", summary.get("frame_urls"))
            rule = agent._check_blocked_by_rule(summary)
            print("rule:", rule)
            assert "请拖动下方滑块完成验证" in summary["frame_text"]
            assert "人机验证" in rule
        finally:
            await browser_instance.close()

    # 真实 runner：第一步遇到验证码后，后面两步必须跳过
    run_id = runner.new_run_id()
    RUN_IDS.append(run_id)
    repo.create_run(
        run_id,
        user["id"],
        set_item["id"],
        case["id"],
        set_item["name"],
        case["name"],
        f"http://127.0.0.1:{PORT}/page",
        case["steps"],
    )
    await runner.run_task(run_id)
    run = repo.get_run(run_id)
    run_steps = repo.get_run_steps(run_id)
    print("run:", run["status"], run["result"], run["summary"])
    print("steps:", [(s["position"], s["status"], s["blocked_reason"]) for s in run_steps])
    assert run["status"] == "done" and run["result"] == "blocked"
    assert run["summary"] == {"total": 3, "pass": 0, "fail": 0, "blocked": 1, "skipped": 2}
    assert run_steps[0]["status"] == "blocked"
    assert "人机验证" in run_steps[0]["blocked_reason"]
    assert run_steps[1]["status"] == "skipped"
    assert run_steps[2]["status"] == "skipped"
    result = run_steps[0].get("result") or {}
    assert result["fatal"] is True
    print("captcha e2e ok")


def cleanup():
    for run_id in RUN_IDS:
        shutil.rmtree(Path(config.RUNS_DIR) / run_id, ignore_errors=True)
    for suffix in ("", "-wal", "-shm"):
        path = Path(str(DB_PATH) + suffix)
        try:
            if path.exists():
                path.unlink()
        except OSError:
            pass


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        asyncio.run(main())
    finally:
        server.shutdown()
        cleanup()
