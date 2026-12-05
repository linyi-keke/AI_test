"""登录态捕获、加密、注入和缺失阻断的端到端冒烟。"""

import asyncio
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from playwright.async_api import async_playwright  # noqa: E402

from app import (  # noqa: E402
    browser,
    config,
    db,
    login_capture,
    login_state_crypto,
    repo,
    runner,
    security,
    settings_store,
)
from app.login_state import match_login_state, summarize_storage_state  # noqa: E402
from tests.e2e_smoke import start_fake_server  # noqa: E402

DB_PATH = ROOT / ".tmp" / "login_state_e2e.db"
FIXTURE = "http://127.0.0.1:8012/fixture"
RUN_IDS = []


async def main():
    db.init_db(DB_PATH)
    user = repo.create_user(
        "logine2e", security.hash_password("123456"), "登录态冒烟"
    )
    settings_store.save(
        user["id"],
        "http://127.0.0.1:8012/chat/completions",
        "fake-model",
        True,
        api_key="sk-fake",
    )

    # 1) headed 捕获，模拟用户在窗口里登录后写入 Cookie / localStorage
    view = await login_capture.start_capture(user["id"], "测试-管理员", FIXTURE)
    session = login_capture._SESSIONS[view["id"]]
    await session["page"].evaluate(
        """() => {
            document.cookie = 'sid=e2e-cookie; path=/';
            localStorage.setItem('e2e-token', 'local-value');
        }"""
    )
    state = await login_capture.snapshot_state(user["id"], view["id"])
    summary = summarize_storage_state(state)
    print("summary:", summary)
    assert summary["cookie_count"] == 1
    assert summary["origin_count"] == 1
    assert summary["domains"] == ["127.0.0.1"]

    encrypted = login_state_crypto.encrypt_state(state)
    assert "e2e-cookie" not in encrypted
    assert login_state_crypto.decrypt_state(encrypted)["cookies"][0]["value"] == "e2e-cookie"

    profile = repo.create_login_state(
        user["id"],
        "测试-管理员",
        FIXTURE,
        encrypted,
        summary["domains"],
        summary["origins"],
        summary["cookie_count"],
        summary["origin_count"],
    )
    await login_capture.finish_capture(user["id"], view["id"])
    print("profile:", profile["id"], profile["status"], profile["is_default"])
    assert profile["status"] == "ready"
    assert profile["is_default"] is True
    assert match_login_state(profile["domains"], profile["origins"], FIXTURE)[
        "compatible"
    ]
    assert not match_login_state(
        profile["domains"], profile["origins"], "https://other.example.com"
    )["compatible"]

    # 2) 新 context 注入后，Cookie 和 localStorage 都应存在
    async with async_playwright() as playwright:
        browser_instance, page = await browser.launch(
            playwright,
            True,
            config.VIEWPORT_WIDTH,
            config.VIEWPORT_HEIGHT,
            storage_state=state,
        )
        try:
            await page.goto(FIXTURE, wait_until="domcontentloaded")
            cookie = await page.evaluate("() => document.cookie")
            local = await page.evaluate("() => localStorage.getItem('e2e-token')")
            print("injected:", cookie, local)
            assert "sid=e2e-cookie" in cookie
            assert local == "local-value"
        finally:
            await browser_instance.close()

    # 3) 用例引用了已删除的登录态：run 应该直接阻断，不启动浏览器
    set_item = repo.create_set(user["id"], "登录态集", "", FIXTURE)
    case = repo.create_case(user["id"], set_item["id"], "登录态用例")
    case = repo.save_case(
        user["id"],
        case["id"],
        "登录态用例",
        "",
        [{"desc": "点击提交", "expect": "成功"}],
        login_state_id=999,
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
        FIXTURE,
        case["steps"],
        login_state_id=999,
        login_state_name="已删除的登录态",
    )
    await runner.run_task(run_id)
    run = repo.get_run(run_id)
    precondition = json.loads(run["precondition_json"] or "{}")
    print("blocked run:", run["status"], run["result"], precondition.get("login_state"))
    assert run["status"] == "done" and run["result"] == "blocked"
    assert run["started_at"] is None
    assert precondition["login_state"]["status"] == "missing"
    assert "不存在" in precondition["blocked_reason"]
    report_text = (Path(config.RUNS_DIR) / run_id / "report.html").read_text(
        encoding="utf-8"
    )
    assert "登录态" in report_text

    print("login state e2e ok")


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
    server = start_fake_server()
    try:
        asyncio.run(main())
    finally:
        server.shutdown()
        cleanup()
