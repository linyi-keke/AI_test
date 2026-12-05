"""Cookie 导入登录态的回归测试。

运行：
    .venv\\Scripts\\python.exe -m unittest tests.test_login_state_import -v
"""

import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import db, login_state_crypto, repo, runner
from app.main import app

BASE_DIR = Path(__file__).resolve().parent.parent
TMP_DIR = BASE_DIR / ".tmp" / "review_fixes"


async def _noop_start(count):
    return None


async def _noop_stop():
    return None


@contextmanager
def _client():
    """不要让 TestClient 的 lifespan 启动真实 worker。

    全局 QUEUE 会绑定到 TestClient 的事件循环，后续调度测试换 loop 会失败。
    """
    with patch.object(runner, "start_workers", _noop_start), patch.object(
        runner, "stop_workers", _noop_stop
    ):
        with TestClient(app) as client:
            yield client


class LoginStateImportTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        TMP_DIR.mkdir(parents=True, exist_ok=True)
        cls.old_db_path = db.DB_PATH
        cls.db_path = TMP_DIR / "login_state_import.db"
        for suffix in ("", "-wal", "-shm"):
            Path(str(cls.db_path) + suffix).unlink(missing_ok=True)
        db.DB_PATH = cls.db_path
        db.init_db()

        cls.client_context = _client()
        cls.client = cls.client_context.__enter__()
        response = cls.client.post(
            "/api/auth/register",
            json={
                "username": "import_user",
                "password": "123456",
                "nickname": "导入测试",
            },
        )
        assert response.status_code == 200, response.text
        cls.user_id = cls.client.get("/api/auth/me").json()["user"]["id"]

    @classmethod
    def tearDownClass(cls):
        cls.client_context.__exit__(None, None, None)
        db.DB_PATH = cls.old_db_path

    def _import(self, *, name, url, cookie, **extra):
        body = {
            "name": name,
            "login_url": url,
            "cookie_header": cookie,
        }
        body.update(extra)
        return self.client.post("/api/login-states/import", json=body)

    def test_1_import_cookie_header(self):
        response = self._import(
            name="导入-管理员",
            url="https://demo.example.com/login",
            cookie="Cookie: session_id=abc123; theme=dark; token=a=b; __Host-pref=xyz",
        )
        self.assertEqual(response.status_code, 200, response.text)
        item = response.json()
        self.assertEqual(item["cookie_count"], 4)
        self.assertEqual(item["domains"], ["demo.example.com"])
        self.assertTrue(item["is_default"])
        self.assertEqual(item["status"], "ready")
        self.assertNotIn("abc123", response.text)
        self.assertNotIn("state_encrypted", response.text)

        secret = repo.get_login_state_secret(self.user_id, item["id"])
        state = login_state_crypto.decrypt_state(secret["state_encrypted"])
        by_name = {cookie["name"]: cookie for cookie in state["cookies"]}
        self.assertEqual(by_name["session_id"]["value"], "abc123")
        self.assertEqual(by_name["session_id"]["domain"], "demo.example.com")
        self.assertEqual(by_name["session_id"]["path"], "/")
        self.assertTrue(by_name["session_id"]["secure"])
        self.assertFalse(by_name["session_id"]["httpOnly"])
        self.assertEqual(by_name["session_id"]["sameSite"], "Lax")
        self.assertEqual(by_name["session_id"]["expires"], -1)
        # 前缀 Cookie 按 HttpOnly 处理
        self.assertTrue(by_name["__Host-pref"]["httpOnly"])
        # 值里的 = 不能被截断
        self.assertEqual(by_name["token"]["value"], "a=b")

        listed = self.client.get(
            "/api/login-states", params={"url": "https://demo.example.com/app"}
        ).json()
        imported = next(x for x in listed["items"] if x["id"] == item["id"])
        self.assertTrue(imported["compatible"])

        # 列表/详情接口不能出现密文或 Cookie 值
        self.assertNotIn("abc123", self.client.get("/api/login-states").text)

    def test_2_secure_prefix_requires_https(self):
        response = self._import(
            name="导入-http",
            url="http://demo.example.com/login",
            cookie="__Secure-authjs.session-token=abc; normal=1",
        )
        self.assertEqual(response.status_code, 400, response.text)
        self.assertIn("https", response.json()["detail"])

    def test_3_set_cookie_header_is_rejected(self):
        response = self._import(
            name="导入-set-cookie",
            url="https://demo.example.com/login",
            cookie="session_id=abc; Path=/; HttpOnly; Secure; SameSite=Lax",
        )
        self.assertEqual(response.status_code, 400, response.text)
        self.assertIn("Set-Cookie", response.json()["detail"])

    def test_4_empty_or_bad_cookie_is_rejected(self):
        for raw in ("", "  ", "=", "no-equals-sign"):
            with self.subTest(raw=raw):
                response = self._import(
                    name="空 Cookie " + raw,
                    url="https://demo.example.com/login",
                    cookie=raw,
                )
                self.assertEqual(response.status_code, 400, response.text)

    def test_5_duplicate_name_and_bad_url(self):
        first = self._import(
            name="重复名称",
            url="https://demo.example.com/login",
            cookie="a=1",
        )
        self.assertEqual(first.status_code, 200, first.text)

        duplicate = self._import(
            name="重复名称",
            url="https://demo.example.com/login",
            cookie="b=2",
        )
        self.assertEqual(duplicate.status_code, 400, duplicate.text)

        bad_url = self._import(
            name="坏地址",
            url="ftp://demo.example.com/login",
            cookie="a=1",
        )
        self.assertEqual(bad_url.status_code, 400, bad_url.text)

    def test_6_too_long_cookie_is_rejected_without_echo(self):
        marker = "x" * 200
        response = self._import(
            name="太长",
            url="https://demo.example.com/login",
            cookie="session=" + marker * 100,  # > 16KB
        )
        self.assertEqual(response.status_code, 400, response.text)
        self.assertNotIn(marker, response.text)


if __name__ == "__main__":
    unittest.main()
