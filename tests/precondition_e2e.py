"""前置条件/依赖执行端到端冒烟（真实 Chromium + 假模型）。

验证：
- 页面前置条件不满足 → 阻断、步骤全跳过、报告有前置卡片
- 依赖用例失败 → 依赖方直接阻断，不启动浏览器
- 页面前置条件满足 → 正常执行并出报告
"""

import asyncio
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import config, db, repo, runner, security, settings_store  # noqa: E402
from tests.e2e_smoke import start_fake_server  # noqa: E402

DB_PATH = ROOT / ".tmp" / "precondition_e2e.db"
FIXTURE = "http://127.0.0.1:8012/fixture"
STEP = {"desc": "点击页面上的提交按钮", "expect": "页面出现“提交成功”"}


def prepare():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    for suffix in ("", "-wal", "-shm"):
        path = Path(str(DB_PATH) + suffix)
        if path.exists():
            path.unlink()
    db.init_db(DB_PATH)

    user = repo.create_user("pre_smoke", security.hash_password("123456"), "前置冒烟")
    settings_store.save(
        user["id"],
        "http://127.0.0.1:8012/chat/completions",
        "fake-model",
        True,
        api_key="sk-fake",
    )
    set_item = repo.create_set(user["id"], "前置冒烟集", "e2e", FIXTURE)

    def make_case(name, precondition="", depends_on=None):
        case = repo.create_case(user["id"], set_item["id"], name)
        return repo.save_case(
            user["id"],
            case["id"],
            name,
            "",
            [STEP],
            precondition=precondition,
            depends_on_case_id=depends_on,
        )

    case_a = make_case("A-页面条件失败", "不存在的前置条件")
    case_b = make_case("B-依赖A", "", case_a["id"])
    case_c = make_case("C-页面条件通过", "页面已经登录")

    batch_id = runner.new_run_id()
    run_a = runner.new_run_id()
    run_b = runner.new_run_id()
    repo.create_batch(
        batch_id,
        user["id"],
        set_item["id"],
        set_item["name"],
        FIXTURE,
        "serial",
        1,
        [
            {
                "run_id": run_a,
                "case_id": case_a["id"],
                "case_name": case_a["name"],
                "url": FIXTURE,
                "steps": case_a["steps"],
                "position": 1,
                "precondition": case_a["precondition"],
                "depends_on_case_id": None,
            },
            {
                "run_id": run_b,
                "case_id": case_b["id"],
                "case_name": case_b["name"],
                "url": FIXTURE,
                "steps": case_b["steps"],
                "position": 2,
                "precondition": "",
                "depends_on_case_id": case_a["id"],
            },
        ],
    )

    run_c = runner.new_run_id()
    repo.create_run(
        run_c,
        user["id"],
        set_item["id"],
        case_c["id"],
        set_item["name"],
        case_c["name"],
        FIXTURE,
        case_c["steps"],
        precondition=case_c["precondition"],
    )
    return run_a, run_b, run_c


async def execute(run_ids):
    for run_id in run_ids:
        await runner.run_task(run_id)


def main():
    server = start_fake_server()
    run_ids = []
    try:
        run_a, run_b, run_c = prepare()
        run_ids = [run_a, run_b, run_c]
        asyncio.run(execute(run_ids))

        a = repo.get_run(run_a)
        a_pre = json.loads(a["precondition_json"] or "{}")
        a_steps = repo.get_run_steps(run_a)
        print("A:", a["status"], a["result"], a_pre.get("met"), [s["status"] for s in a_steps])
        assert a["status"] == "done" and a["result"] == "blocked"
        assert a_pre.get("met") is False
        assert all(step["status"] == "skipped" for step in a_steps)
        a_report = Path(config.RUNS_DIR) / run_a / "report.html"
        assert a_report.is_file()
        assert "前置条件检查" in a_report.read_text(encoding="utf-8")

        b = repo.get_run(run_b)
        b_pre = json.loads(b["precondition_json"] or "{}")
        print("B:", b["status"], b["result"], b_pre.get("dependency"))
        assert b["status"] == "done" and b["result"] == "blocked"
        assert b_pre["dependency"]["status"] == "failed"
        assert b["started_at"] is None  # 连浏览器都没开

        c = repo.get_run(run_c)
        c_pre = json.loads(c["precondition_json"] or "{}")
        print("C:", c["status"], c["result"], c_pre.get("met"))
        assert c["status"] == "done" and c["result"] == "pass"
        assert c_pre.get("met") is True
        c_report = Path(config.RUNS_DIR) / run_c / "report.html"
        assert c_report.is_file()
        assert "前置条件检查" in c_report.read_text(encoding="utf-8")

        print("precondition e2e ok")
    finally:
        server.shutdown()
        for run_id in run_ids:
            shutil.rmtree(Path(config.RUNS_DIR) / run_id, ignore_errors=True)
        for suffix in ("", "-wal", "-shm"):
            path = Path(str(DB_PATH) + suffix)
            try:
                if path.exists():
                    path.unlink()
            except OSError:
                pass


if __name__ == "__main__":
    main()
