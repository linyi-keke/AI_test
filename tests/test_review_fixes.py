"""审查修复的回归测试。

覆盖：
- P0-1 同源校验与 Nginx Host 转发（8080 端口场景）
- P0-2 环境变量 Key 不跟随用户自定义地址
- P1-1 fatal 环境阻断不再被断言“洗白”为通过
- P1-2 模型给的 wait/click_when 时长有上限并受步骤预算约束
- P2-1 批量入参在模型层限长
- 部署包/忽略规则不再把 data/ 带出去

运行方式：
    .venv\\Scripts\\python.exe -m unittest tests.test_review_fixes -v
"""

import time
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

from app import api_runs, api_settings, config, db, repo, runner, settings_store
from app.browser import _bounded_ms, _remaining_ms
from app.main import _origin_allowed, app
from app.runner import _step_status

BASE_DIR = Path(__file__).resolve().parent.parent
TMP_DIR = BASE_DIR / ".tmp" / "review_fixes"


async def _noop_start(count):
    return None


async def _noop_stop():
    return None


@contextmanager
def _client():
    """TestClient 的 lifespan 会启动真实 worker；单测里换成空实现。

    否则全局 QUEUE 会绑定到 TestClient 的事件循环，后续调度测试换一个
    loop 就会报 “bound to a different event loop”。
    """
    with patch.object(runner, "start_workers", _noop_start), patch.object(
        runner, "stop_workers", _noop_stop
    ):
        with TestClient(app) as client:
            yield client


def _fresh_db(name):
    """给测试类一个独立的 SQLite 文件（放在项目 .tmp 下，避免系统临时目录权限问题）。"""
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    path = TMP_DIR / name
    for suffix in ("", "-wal", "-shm"):
        Path(str(path) + suffix).unlink(missing_ok=True)
    return path


class OriginGuardTest(unittest.TestCase):
    """P0-1：Host 必须带端口，否则 8080 部署会把所有写请求判成跨站。"""

    def test_same_origin_with_port_allowed(self):
        self.assertTrue(
            _origin_allowed("http://192.168.1.5:8080", "192.168.1.5:8080")
        )

    def test_proxy_stripped_port_is_rejected(self):
        # 这正是 $host 的行为：Origin 带端口、Host 不带，必须拒绝并暴露配置错误
        self.assertFalse(_origin_allowed("http://192.168.1.5:8080", "192.168.1.5"))

    def test_cross_site_origin_is_rejected(self):
        self.assertFalse(_origin_allowed("http://evil.example", "app.example"))

    def test_forwarded_proto_must_match(self):
        self.assertFalse(
            _origin_allowed("http://app.example", "app.example", "https")
        )
        self.assertTrue(
            _origin_allowed("https://app.example", "app.example", "https")
        )

    def test_origin_must_be_http_or_https(self):
        self.assertFalse(_origin_allowed("file://app.example", "app.example"))
        self.assertFalse(_origin_allowed("null", "app.example"))

    def test_nginx_forwards_http_host(self):
        conf = (BASE_DIR / "deploy" / "nginx-ai-test.conf").read_text(
            encoding="utf-8"
        )
        self.assertIn("proxy_set_header Host $http_host;", conf)
        self.assertNotIn("proxy_set_header Host $host;", conf)


class KeyOwnershipTest(unittest.TestCase):
    """P0-2：环境变量 Key 只能配环境变量地址，不能跟着用户地址走。"""

    ENV_BASE = "https://env.example.com/chat/completions"

    @classmethod
    def setUpClass(cls):
        cls.old_db_path = db.DB_PATH
        db.DB_PATH = _fresh_db("key_ownership.db")
        db.init_db()

        cls.user_custom = repo.create_user("review_custom", "x", "自定义地址")
        cls.user_env = repo.create_user("review_env", "x", "环境变量")
        cls.user_stored_key = repo.create_user("review_key", "x", "自带 Key")
        cls.user_saved_env = repo.create_user("review_saved_env", "x", "原样保存")
        cls.user_change_base = repo.create_user("review_change", "x", "换地址")

        repo.save_settings(
            cls.user_custom["id"],
            {
                settings_store.KEY_BASE_URL: "https://attacker.example/chat/completions",
                settings_store.KEY_MODEL: "attacker-model",
            },
        )
        repo.save_settings(
            cls.user_stored_key["id"],
            {
                settings_store.KEY_BASE_URL: "https://gateway.example/chat/completions",
                settings_store.KEY_MODEL: "gateway-model",
                settings_store.KEY_API_KEY: "sk-user-5678",
            },
        )
        # 用户只是打开设置页、原样保存了一次环境变量里的地址
        repo.save_settings(
            cls.user_saved_env["id"],
            {
                settings_store.KEY_BASE_URL: cls.ENV_BASE,
                settings_store.KEY_MODEL: "env-model",
            },
        )
        repo.save_settings(
            cls.user_change_base["id"],
            {
                settings_store.KEY_BASE_URL: "https://old.example/chat/completions",
                settings_store.KEY_MODEL: "old-model",
                settings_store.KEY_API_KEY: "sk-old-1234",
            },
        )

    @classmethod
    def tearDownClass(cls):
        db.DB_PATH = cls.old_db_path

    def test_custom_base_never_uses_env_key(self):
        with patch.object(config, "LLM_API_KEY", "sk-env-canary"), patch.object(
            config, "LLM_BASE_URL", self.ENV_BASE
        ):
            settings, _ = settings_store.resolve(self.user_custom["id"])
            self.assertEqual(settings.api_key, "")

            view = settings_store.public_view(self.user_custom["id"])
            self.assertEqual(view["api_key_source"], "none")
            self.assertEqual(view["api_key_hint"], "")

            self.assertEqual(
                settings_store.key_for_test(
                    self.user_custom["id"],
                    "https://attacker.example/chat/completions",
                ),
                "",
            )

    def test_default_base_can_use_env_key(self):
        with patch.object(config, "LLM_API_KEY", "sk-env-canary"), patch.object(
            config, "LLM_BASE_URL", self.ENV_BASE
        ):
            settings, _ = settings_store.resolve(self.user_env["id"])
            self.assertEqual(settings.api_key, "sk-env-canary")
            self.assertEqual(
                settings_store.key_for_test(self.user_env["id"], self.ENV_BASE),
                "sk-env-canary",
            )

    def test_env_key_is_not_sent_to_other_hosts(self):
        with patch.object(config, "LLM_API_KEY", "sk-env-canary"), patch.object(
            config, "LLM_BASE_URL", self.ENV_BASE
        ):
            self.assertEqual(
                settings_store.key_for_test(
                    self.user_env["id"],
                    "https://attacker.example/chat/completions",
                ),
                "",
            )

    def test_saving_env_base_keeps_env_key(self):
        # 设置页总是把表单里的 base_url 一起提交；如果只是原样保存，
        # 不能因此把“继承环境变量 Key”误判成“自定义地址”。
        with patch.object(config, "LLM_API_KEY", "sk-env-canary"), patch.object(
            config, "LLM_BASE_URL", self.ENV_BASE
        ):
            settings, _ = settings_store.resolve(self.user_saved_env["id"])
            self.assertEqual(settings.api_key, "sk-env-canary")
            self.assertTrue(settings_store.is_configured(self.user_saved_env["id"]))

    def test_changing_base_requires_new_key(self):
        with self.assertRaises(settings_store.KeyEndpointMismatch):
            settings_store.save(
                self.user_change_base["id"],
                "https://new.example/chat/completions",
                "new-model",
                True,
            )

        view = settings_store.save(
            self.user_change_base["id"],
            "https://new.example/chat/completions",
            "new-model",
            True,
            api_key="sk-new-9999",
        )
        self.assertEqual(view["api_key_source"], "user")
        self.assertTrue(view["api_key_hint"].endswith("9999"))
        self.assertEqual(view["llm_base_url"], "https://new.example/chat/completions")

    def test_user_key_only_for_its_own_endpoint(self):
        with patch.object(config, "LLM_API_KEY", "sk-env-canary"), patch.object(
            config, "LLM_BASE_URL", self.ENV_BASE
        ):
            self.assertEqual(
                settings_store.key_for_test(
                    self.user_stored_key["id"],
                    "https://gateway.example/chat/completions",
                ),
                "sk-user-5678",
            )
            self.assertEqual(
                settings_store.key_for_test(
                    self.user_stored_key["id"],
                    "https://attacker.example/chat/completions",
                ),
                "",
            )

    def test_env_key_has_no_hint(self):
        with patch.object(config, "LLM_API_KEY", "sk-env-canary"):
            view = settings_store.public_view(self.user_env["id"])
            self.assertTrue(view["api_key_set"])
            self.assertEqual(view["api_key_source"], "env")
            self.assertEqual(view["api_key_hint"], "")
            self.assertFalse(view["has_stored_key"])


class SettingsTestEndpointTest(unittest.TestCase):
    """P0-2 端到端：测试连接不能把环境变量 Key 发到用户填的地址。"""

    @classmethod
    def setUpClass(cls):
        cls.old_db_path = db.DB_PATH
        db.DB_PATH = _fresh_db("settings_endpoint.db")
        db.init_db()

    @classmethod
    def tearDownClass(cls):
        db.DB_PATH = cls.old_db_path

    def test_test_endpoint_does_not_forward_env_key(self):
        captured = {}

        async def fake_ping(settings):
            captured["api_key"] = settings.api_key
            return 1

        with _client() as client:
            response = client.post(
                "/api/auth/register",
                json={
                    "username": "review_http",
                    "password": "123456",
                    "nickname": "HTTP",
                },
            )
            self.assertEqual(response.status_code, 200, response.text)

            with patch.object(api_settings, "_ping_model", fake_ping), patch.object(
                config, "LLM_API_KEY", "sk-env-canary"
            ):
                response = client.post(
                    "/api/settings/test",
                    json={
                        "llm_base_url": "https://attacker.example/chat/completions",
                        "llm_model": "attacker-model",
                        "llm_supports_vision": False,
                        "api_key": "",
                    },
                )

            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(captured.get("api_key"), "")

    def test_origin_guard_allows_correct_proxy_host(self):
        async def fake_ping(settings):
            return 1

        with _client() as client:
            client.post(
                "/api/auth/register",
                json={
                    "username": "review_origin",
                    "password": "123456",
                    "nickname": "Origin",
                },
            )

            with patch.object(api_settings, "_ping_model", fake_ping):
                allowed = client.post(
                    "/api/settings/test",
                    json={
                        "llm_base_url": "https://gateway.example/chat/completions",
                        "llm_model": "m",
                        "api_key": "",
                    },
                    headers={
                        "Origin": "http://testserver:8080",
                        "Host": "testserver:8080",
                    },
                )
                rejected = client.post(
                    "/api/settings/test",
                    json={
                        "llm_base_url": "https://gateway.example/chat/completions",
                        "llm_model": "m",
                        "api_key": "",
                    },
                    headers={
                        "Origin": "http://testserver:8080",
                        "Host": "testserver",
                    },
                )

            self.assertNotEqual(allowed.status_code, 403, allowed.text)
            self.assertEqual(rejected.status_code, 403, rejected.text)


class StepStatusTest(unittest.TestCase):
    """P1-1：fatal 环境阻断不能被断言结果覆盖成 pass。"""

    def test_fatal_block_wins_even_if_assert_passes(self):
        self.assertEqual(
            _step_status({"fatal": True, "assert": {"pass": True}}), "blocked"
        )

    def test_non_fatal_block_can_still_pass(self):
        self.assertEqual(
            _step_status(
                {"fatal": False, "blocked": True, "assert": {"pass": True}}
            ),
            "pass",
        )

    def test_blocked_without_assert_pass(self):
        self.assertEqual(
            _step_status({"blocked": True, "assert": {"pass": False}}), "blocked"
        )

    def test_plain_failure(self):
        self.assertEqual(_step_status({"assert": {"pass": False}}), "fail")


class ActionBudgetTest(unittest.TestCase):
    """P1-2：模型给的等待时长有硬上限，并受步骤剩余预算约束。"""

    def test_wait_is_capped(self):
        self.assertEqual(_bounded_ms(600_000, 1000, 30_000), 30_000)

    def test_bad_or_missing_value_uses_default(self):
        self.assertEqual(_bounded_ms(None, 1000, 30_000), 1000)
        self.assertEqual(_bounded_ms("abc", 1000, 30_000), 1000)
        self.assertEqual(_bounded_ms(0, 1000, 30_000), 1000)

    def test_remaining_budget_wins(self):
        self.assertEqual(_bounded_ms(5000, 1000, 30_000, remaining=1200), 1200)
        self.assertEqual(_bounded_ms(5000, 1000, 30_000, remaining=0), 0)

    def test_remaining_ms(self):
        self.assertIsNone(_remaining_ms(None))
        self.assertGreater(_remaining_ms(time.monotonic() + 10), 9_000)
        self.assertEqual(_remaining_ms(time.monotonic() - 1), 0)


class BatchLimitTest(unittest.TestCase):
    """P2-1：批量入参在模型层就限长，不进入逐条查库。"""

    def test_too_many_case_ids_is_rejected_by_model(self):
        with self.assertRaises(ValidationError):
            api_runs.BatchIn(
                case_ids=list(range(config.MAX_BATCH_CASES + 1))
            )


class DeploymentArtifactTest(unittest.TestCase):
    """P1-5：发布包与 git 忽略规则不能带出 data/。"""

    def test_deploy_tar_uses_explicit_paths(self):
        readme = (BASE_DIR / "deploy" / "README.md").read_text(encoding="utf-8")
        # 只打包显式列出的目录，data/、runs/、.venv、pip-* 不会进包
        self.assertIn(
            "run.py app deploy docs prototype static testcases tests", readme
        )
        self.assertNotIn("--exclude=.venv --exclude=runs --exclude=data", readme)

    def test_gitignore_covers_secrets(self):
        content = (BASE_DIR / ".gitignore").read_text(encoding="utf-8")
        for pattern in ("data/", "*.db", "*.key", "*.tar.gz"):
            self.assertIn(pattern, content)

    def test_install_script_locks_down_data_dirs(self):
        script = (BASE_DIR / "deploy" / "install-ubuntu.sh").read_text(
            encoding="utf-8"
        )
        self.assertIn('chmod 700 "${APP_DIR}/data"', script)


if __name__ == "__main__":
    unittest.main()
