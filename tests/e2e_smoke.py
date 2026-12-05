"""端到端冒烟：假模型网关 + 本地测试页 + 真实 Playwright 执行。

验证链路：建用户 → 配模型 → 建用例 → 创建运行 → 开浏览器执行 →
断言 → 写库 → 生成报告。

运行方式（需要浏览器权限）：
    .venv\\Scripts\\python.exe tests\\e2e_smoke.py

它不是单元测试，不会在 CI 里自动跑。
"""

import asyncio
import json
import shutil
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from app import config, db, repo, runner, security, settings_store  # noqa: E402

DB_PATH = BASE_DIR / ".tmp" / "e2e_smoke.db"
RUN_ID_HOLDER = {}


FIXTURE = """<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="utf-8"><title>冒烟测试页</title></head>
<body style="font-family: sans-serif; padding: 40px">
  <h1>冒烟测试页</h1>
  <button id="go" style="font-size: 20px; padding: 12px 24px">提交</button>
  <div id="msg" style="margin-top: 20px; font-size: 18px; color: #0a7d32"></div>
  <script>
    document.getElementById('go').addEventListener('click', function () {
      document.getElementById('msg').textContent = '提交成功';
    });
  </script>
</body>
</html>
"""


class FakeModelHandler(BaseHTTPRequestHandler):
    call_count = 0

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path.startswith("/reset"):
            FakeModelHandler.call_count = 0
            body = b'{"ok": true}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if not self.path.startswith("/fixture"):
            self.send_response(404)
            self.end_headers()
            return
        body = FIXTURE.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = int(self.headers.get("content-length", 0))
        payload = json.loads(self.rfile.read(length) or b"{}")
        system = payload.get("messages", [{}])[0].get("content", "")
        user_content = payload.get("messages", [{}, {}])[1].get("content", "")
        if isinstance(user_content, list):
            user_content = " ".join(
                str(item.get("text", "")) for item in user_content if isinstance(item, dict)
            )
        user_text = str(user_content)

        if "前置条件检查员" in system:
            if "不存在的前置条件" in user_text:
                content = {
                    "met": False,
                    "reason": "页面没有出现登录后的用户信息",
                    "evidence": "截图中只有登录表单，没有用户名和退出按钮",
                }
            else:
                content = {
                    "met": True,
                    "reason": "页面右上角显示当前用户名",
                    "evidence": "截图右上角出现用户名和退出按钮",
                }
        elif "严格的结果校验员" in system:
            content = {
                "requirements": [
                    {
                        "item": "页面出现“提交成功”",
                        "met": True,
                        "evidence": "结束截图的页面中间出现了“提交成功”",
                    }
                ],
                "pass": True,
                "reason": "页面出现了预期文字",
            }
        elif "网页操作助手" in system:
            FakeModelHandler.call_count += 1
            if FakeModelHandler.call_count == 1:
                content = {
                    "thought": "页面上有一个提交按钮",
                    "action": "click_text",
                    "text": "提交",
                    "reason": "点击提交按钮",
                }
            else:
                content = {
                    "thought": "页面已经出现提交成功",
                    "action": "done",
                    "reason": "预期已经达成",
                }
        else:
            content = {}

        body = json.dumps(
            {"choices": [{"message": {"content": json.dumps(content, ensure_ascii=False)}}]},
            ensure_ascii=False,
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def start_fake_server():
    server = ThreadingHTTPServer(("127.0.0.1", 8012), FakeModelHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


def prepare_data():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    for suffix in ("", "-wal", "-shm"):
        path = Path(str(DB_PATH) + suffix)
        if path.exists():
            path.unlink()

    db.init_db(DB_PATH)
    user = repo.create_user(
        "smoke_user", security.hash_password("123456"), "冒烟用户"
    )
    settings_store.save(
        user["id"],
        "http://127.0.0.1:8012/chat/completions",
        "fake-model",
        True,
        api_key="sk-fake",
    )
    case_set = repo.create_set(
        user["id"], "冒烟集", "端到端验证", "http://127.0.0.1:8012/fixture"
    )
    case = repo.create_case(user["id"], case_set["id"], "点击提交")
    repo.save_case(
        user["id"],
        case["id"],
        "点击提交",
        "",
        [{"desc": "点击页面上的提交按钮", "expect": "页面出现“提交成功”"}],
    )

    run_id = runner.new_run_id()
    repo.create_run(
        run_id,
        user["id"],
        case_set["id"],
        case["id"],
        case_set["name"],
        "点击提交",
        "http://127.0.0.1:8012/fixture",
        [{"desc": "点击页面上的提交按钮", "expect": "页面出现“提交成功”"}],
    )
    RUN_ID_HOLDER["run_id"] = run_id
    return run_id


def main():
    server = start_fake_server()
    try:
        run_id = prepare_data()
        asyncio.run(runner.run_task(run_id))

        run = repo.get_run(run_id)
        steps = repo.get_run_steps(run_id)
        report_file = Path(config.RUNS_DIR) / run_id / "report.html"

        print("run status:", run["status"], "/", run["result"])
        print("error:", run["error"] or "(none)")
        for step in steps:
            print(" step", step["position"], step["status"], step["blocked_reason"] or "")
        print("report:", report_file, report_file.is_file())

        assert run["status"] == "done", run["error"]
        assert run["result"] == "pass"
        assert steps[0]["status"] == "pass"
        assert report_file.is_file()
        print("e2e smoke ok")
    finally:
        server.shutdown()
        if RUN_ID_HOLDER.get("run_id"):
            shutil.rmtree(
                Path(config.RUNS_DIR) / RUN_ID_HOLDER["run_id"], ignore_errors=True
            )
        for suffix in ("", "-wal", "-shm"):
            path = Path(str(DB_PATH) + suffix)
            try:
                if path.exists():
                    path.unlink()
            except OSError:
                pass


if __name__ == "__main__":
    main()
