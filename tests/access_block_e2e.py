"""目标站点风控页（访问暂时受限）应整条运行停止。"""

import asyncio
import shutil
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import config, db, repo, runner, security, settings_store  # noqa: E402

DB_PATH = ROOT / ".tmp" / "access_block_e2e.db"
RUN_IDS = []
PORT = 8031
PAGE = """
<!doctype html><html><head><meta charset="utf-8">
<title>访问暂时受限 - 搜款网</title></head>
<body>
  <h1>访问暂时受限</h1>
  <p>本次请求触发了安全防护，请稍后再试。</p>
  <p>如需帮助，请联系客服并提供事件编号。</p>
  <p>事件编号：30-21-16-20261205164206-7b71b0c2</p>
</body></html>
"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = PAGE.encode("utf-8")
        self.send_response(403)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


async def main():
    db.init_db(DB_PATH)
    user = repo.create_user("accessblock", security.hash_password("123456"), "风控")
    settings_store.save(
        user["id"],
        "http://127.0.0.1:8012/chat/completions",
        "fake-model",
        True,
        api_key="sk-fake",
    )
    set_item = repo.create_set(
        user["id"], "风控集", "", f"http://127.0.0.1:{PORT}/blocked"
    )
    case = repo.create_case(user["id"], set_item["id"], "风控用例")
    case = repo.save_case(
        user["id"],
        case["id"],
        "风控用例",
        "",
        [
            {"desc": "输入商品", "expect": "出现商品"},
            {"desc": "点击搜索", "expect": "出现结果"},
            {"desc": "加入购物车", "expect": "加入成功"},
        ],
    )
    run_id = runner.new_run_id()
    RUN_IDS.append(run_id)
    repo.create_run(
        run_id,
        user["id"],
        set_item["id"],
        case["id"],
        set_item["name"],
        case["name"],
        f"http://127.0.0.1:{PORT}/blocked",
        case["steps"],
    )
    await runner.run_task(run_id)
    run = repo.get_run(run_id)
    steps = repo.get_run_steps(run_id)
    print("run:", run["status"], run["result"], run["summary"])
    print("steps:", [(s["position"], s["status"]) for s in steps])
    assert run["status"] == "done" and run["result"] == "blocked"
    assert run["summary"] == {
        "total": 3,
        "pass": 0,
        "fail": 0,
        "blocked": 1,
        "skipped": 2,
    }
    assert steps[0]["status"] == "blocked"
    assert "限制了访问" in steps[0]["blocked_reason"]
    assert steps[1]["status"] == "skipped"
    assert steps[2]["status"] == "skipped"

    # 非环境阻断（模型调用失败）也必须停止后续步骤
    config.ENABLE_KEYWORD_CHECK = False
    try:
        settings_store.save(
            user["id"],
            "http://127.0.0.1:1/chat/completions",
            "unreachable",
            True,
            api_key="sk-fake",
        )
        run_id2 = runner.new_run_id()
        RUN_IDS.append(run_id2)
        repo.create_run(
            run_id2,
            user["id"],
            set_item["id"],
            case["id"],
            set_item["name"],
            case["name"],
            f"http://127.0.0.1:{PORT}/blocked",
            case["steps"],
        )
        await runner.run_task(run_id2)
        run2 = repo.get_run(run_id2)
        steps2 = repo.get_run_steps(run_id2)
        print("generic block:", run2["status"], run2["result"], run2["summary"])
        assert run2["status"] == "done" and run2["result"] == "blocked"
        assert run2["summary"] == {
            "total": 3,
            "pass": 0,
            "fail": 0,
            "blocked": 1,
            "skipped": 2,
        }
        assert steps2[0]["status"] == "blocked"
        assert "模型" in steps2[0]["blocked_reason"]
        assert steps2[1]["status"] == "skipped"
        assert steps2[2]["status"] == "skipped"
    finally:
        config.ENABLE_KEYWORD_CHECK = True

    print("access block e2e ok")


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
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        asyncio.run(main())
    finally:
        server.shutdown()
        cleanup()
