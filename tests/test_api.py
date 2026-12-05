"""接口层自测：认证、用例、运行快照、设置掩码、跨用户隔离。

不启动浏览器：把 runner.schedule 换成空函数，只验证"创建运行 + 落库"。
运行方式：.venv\\Scripts\\python.exe -m unittest tests.test_api -v
"""

import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app import db, repo, runner

_original_schedule = runner.schedule
_original_dispatch = runner.dispatch
_original_start = runner.start_workers
_original_stop = runner.stop_workers
runner.schedule = lambda run_id: None
runner.dispatch = lambda run_ids, mode="parallel": None


async def _noop_start(count):
    return None


async def _noop_stop():
    return None


runner.start_workers = _noop_start
runner.stop_workers = _noop_stop

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / ".tmp" / "test_api.db"


class ApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        for suffix in ("", "-wal", "-shm"):
            path = Path(str(DB_PATH) + suffix)
            if path.exists():
                path.unlink()
        db.DB_PATH = DB_PATH
        from app.main import app

        cls.app = app
        cls.alice = TestClient(app)
        cls.alice.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.alice.__exit__(None, None, None)
        for suffix in ("", "-wal", "-shm"):
            path = Path(str(DB_PATH) + suffix)
            try:
                if path.exists():
                    path.unlink()
            except OSError:
                pass
        runner.schedule = _original_schedule
        runner.dispatch = _original_dispatch
        runner.start_workers = _original_start
        runner.stop_workers = _original_stop

    def test_1_full_flow(self):
        client = self.alice

        # 注册
        response = client.post(
            "/api/auth/register",
            json={"username": "alice", "nickname": "爱丽丝", "password": "123456"},
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["user"]["display_name"], "爱丽丝")

        # 未登录的其他客户端
        anonymous = TestClient(self.app)
        self.assertEqual(anonymous.get("/api/sets").status_code, 401)

        me = client.get("/api/auth/me").json()
        self.assertFalse(me["settings_configured"])

        # 设置：初始没有 key，保存后只返回掩码
        settings = client.get("/api/settings").json()
        self.assertFalse(settings["api_key_set"])

        response = client.put(
            "/api/settings",
            json={
                "llm_base_url": "https://api.deepseek.com/chat/completions",
                "llm_model": "deepseek-flash",
                "llm_supports_vision": True,
                "api_key": "sk-test-12345678",
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        saved = response.json()
        self.assertTrue(saved["api_key_set"])
        self.assertNotIn("sk-test-12345678", response.text)
        self.assertTrue(saved["api_key_hint"].endswith("5678"))
        self.assertTrue(client.get("/api/auth/me").json()["settings_configured"])

        # 用例集
        response = client.post(
            "/api/sets",
            json={
                "name": "登录与账号",
                "description": "主流程",
                "url": "https://demo.example.com",
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        set_id = response.json()["id"]

        listed = client.get("/api/sets").json()
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["case_count"], 0)

        # 用例 + 步骤
        response = client.post(f"/api/sets/{set_id}/cases", json={"name": "登录成功"})
        self.assertEqual(response.status_code, 200, response.text)
        case_id = response.json()["id"]

        response = client.put(
            f"/api/cases/{case_id}",
            json={
                "name": "登录成功",
                "url": "",
                "steps": [
                    {"desc": "打开登录页", "expect": "出现表单"},
                    {"desc": "输入账号密码", "expect": "登录成功"},
                ],
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(len(response.json()["steps"]), 2)

        # 空步骤用例不能运行
        empty_case = client.post(
            f"/api/sets/{set_id}/cases", json={"name": "空用例"}
        ).json()
        response = client.post(f"/api/cases/{empty_case['id']}/runs")
        self.assertEqual(response.status_code, 400)

        # 创建运行：状态 queued，步骤是快照
        response = client.post(f"/api/cases/{case_id}/runs")
        self.assertEqual(response.status_code, 202, response.text)
        run_id = response.json()["run_id"]

        run = client.get(f"/api/runs/{run_id}").json()
        self.assertEqual(run["status"], "queued")
        self.assertEqual(run["total"], 2)
        self.assertEqual(run["url"], "https://demo.example.com")
        self.assertEqual(run["steps"][0]["status"], "pending")
        self.assertEqual(run["steps"][0]["desc"], "打开登录页")

        # 运行历史
        history = client.get(f"/api/cases/{case_id}/runs?limit=5").json()
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["id"], run_id)

        # 删除用例后查不到
        self.assertEqual(client.delete(f"/api/cases/{case_id}").status_code, 200)
        self.assertEqual(client.get(f"/api/cases/{case_id}").status_code, 404)

        # 保存 alice 的 run id 给下一个客户端做越权检查
        self.__class__.run_id = run_id
        self.__class__.set_id = set_id

    def test_2_cross_user_isolation(self):
        # 新客户端 = 新 Cookie，注册 bob
        bob = TestClient(self.app)
        bob.__enter__()
        try:
            response = bob.post(
                "/api/auth/register",
                json={"username": "bob", "password": "abcdef"},
            )
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(bob.get("/api/sets").json(), [])

            # 看不到 alice 的集和运行
            self.assertEqual(
                bob.get(f"/api/sets/{self.set_id}/cases").status_code, 404
            )
            self.assertEqual(bob.get(f"/api/runs/{self.run_id}").status_code, 404)

            # 设置也是各看各的
            self.assertFalse(bob.get("/api/settings").json()["api_key_set"])
        finally:
            bob.__exit__(None, None, None)


    def test_3_page_cache_headers(self):
        """页面和跳转必须禁止缓存，避免升级后先看到旧页面。"""
        client = TestClient(self.app)
        client.__enter__()
        try:
            response = client.get("/", follow_redirects=False)
            self.assertEqual(response.status_code, 302)
            self.assertIn("/login", response.headers["location"])
            self.assertIn("no-store", response.headers["cache-control"])

            response = client.get("/login")
            self.assertEqual(response.status_code, 200)
            self.assertIn("no-store", response.headers["cache-control"])

            response = client.get("/static/app.css")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["cache-control"], "no-cache")
        finally:
            client.__exit__(None, None, None)


    def test_4_batch_flow(self):
        """批量创建、聚合进度、重跑失败项、跨用户隔离。"""
        client = TestClient(self.app)
        client.__enter__()
        try:
            response = client.post(
                "/api/auth/register",
                json={"username": "batchuser", "password": "123456"},
            )
            self.assertEqual(response.status_code, 200, response.text)
            client.put(
                "/api/settings",
                json={
                    "llm_base_url": "https://example.com/chat/completions",
                    "llm_model": "fake",
                    "llm_supports_vision": True,
                    "api_key": "sk-fake",
                },
            )

            set_id = client.post(
                "/api/sets",
                json={"name": "批量集", "url": "https://demo.example.com"},
            ).json()["id"]

            case_ids = []
            for name in ("用例 A", "用例 B"):
                case = client.post(
                    f"/api/sets/{set_id}/cases", json={"name": name}
                ).json()
                client.put(
                    f"/api/cases/{case['id']}",
                    json={
                        "name": name,
                        "url": "",
                        "steps": [{"desc": "打开页面", "expect": "页面正常"}],
                    },
                )
                case_ids.append(case["id"])

            response = client.post(
                f"/api/sets/{set_id}/runs",
                json={"case_ids": case_ids, "mode": "parallel"},
            )
            self.assertEqual(response.status_code, 202, response.text)
            data = response.json()
            batch_id = data["batch_id"]
            run_ids = data["run_ids"]
            self.assertEqual(len(run_ids), 2)

            batch = client.get(f"/api/batches/{batch_id}").json()
            self.assertEqual(batch["status"], "queued")
            self.assertEqual(batch["progress"]["total"], 2)
            self.assertEqual(batch["progress"]["queued"], 2)
            self.assertEqual(len(batch["cases"]), 2)
            self.assertEqual(batch["cases"][0]["status"], "queued")

            # 没跑完不能重跑
            self.assertEqual(
                client.post(f"/api/batches/{batch_id}/rerun").status_code, 400
            )

            # 模拟一条通过、一条失败
            repo.finish_run(
                run_ids[0],
                "done",
                "pass",
                {"total": 1, "pass": 1, "fail": 0, "blocked": 0, "skipped": 0},
            )
            repo.finish_run(
                run_ids[1],
                "done",
                "fail",
                {"total": 1, "pass": 0, "fail": 1, "blocked": 0, "skipped": 0},
            )

            batch = client.get(f"/api/batches/{batch_id}").json()
            self.assertEqual(batch["status"], "done")
            self.assertEqual(batch["result"], "fail")
            self.assertTrue(batch["can_rerun_failures"])

            response = client.post(f"/api/batches/{batch_id}/rerun")
            self.assertEqual(response.status_code, 202, response.text)
            new_batch_id = response.json()["batch_id"]
            new_batch = client.get(f"/api/batches/{new_batch_id}").json()
            self.assertEqual(len(new_batch["cases"]), 1)
            self.assertEqual(new_batch["cases"][0]["case_name"], "用例 B")
            self.assertEqual(new_batch["mode"], "parallel")

            # 别的用户看不到
            other = TestClient(self.app)
            other.__enter__()
            try:
                other.post(
                    "/api/auth/register",
                    json={"username": "carol", "password": "123456"},
                )
                self.assertEqual(
                    other.get(f"/api/batches/{batch_id}").status_code, 404
                )
            finally:
                other.__exit__(None, None, None)
        finally:
            client.__exit__(None, None, None)


    def test_6_login_state(self):
        """多套登录态、URL 作用域、用例引用和删除保护。"""
        from app import login_state_crypto

        client = self.alice
        client.post(
            "/api/auth/register",
            json={"username": "loginuser", "password": "123456"},
        )
        user = repo.get_user_by_username("loginuser")
        client.put(
            "/api/settings",
            json={
                "llm_base_url": "https://example.com/chat/completions",
                "llm_model": "fake",
                "llm_supports_vision": True,
                "api_key": "sk-fake",
            },
        )

        raw_state = {
            "cookies": [
                {
                    "name": "sid",
                    "value": "do-not-return",
                    "domain": ".example.com",
                    "path": "/",
                    "expires": 9999999999,
                    "httpOnly": True,
                    "secure": True,
                    "sameSite": "Lax",
                }
            ],
            "origins": [
                {
                    "origin": "https://app.example.com",
                    "localStorage": [{"name": "token", "value": "abc"}],
                }
            ],
        }
        encrypted = login_state_crypto.encrypt_state(raw_state)
        profile = repo.create_login_state(
            user["id"],
            "测试-管理员",
            "https://example.com/login",
            encrypted,
            ["example.com"],
            ["https://app.example.com"],
            1,
            1,
        )
        self.assertEqual(profile["status"], "ready")
        self.assertTrue(profile["is_default"])

        response = client.get(
            "/api/login-states?url=https://app.example.com/orders"
        )
        self.assertEqual(response.status_code, 200, response.text)
        data = response.json()
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["max"], 10)
        item = data["items"][0]
        self.assertTrue(item["compatible"])
        self.assertNotIn("state_encrypted", item)
        self.assertNotIn("do-not-return", response.text)

        response = client.get("/api/login-states?url=https://other.example.net")
        self.assertFalse(response.json()["items"][0]["compatible"])

        from app.login_state import match_login_state

        self.assertFalse(
            match_login_state(
                ["example.com"], [], "https://example.com.evil.com"
            )["compatible"]
        )
        self.assertTrue(
            match_login_state(
                ["example.com"], [], "https://app.example.com/orders"
            )["compatible"]
        )

        # 改名 + 设为默认
        response = client.put(
            f"/api/login-states/{profile['id']}",
            json={"name": "测试-管理员2", "is_default": True},
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["name"], "测试-管理员2")

        set_id = client.post(
            "/api/sets",
            json={"name": "登录态集", "url": "https://app.example.com"},
        ).json()["id"]
        case_id = client.post(
            f"/api/sets/{set_id}/cases", json={"name": "登录态用例"}
        ).json()["id"]

        body = {
            "name": "登录态用例",
            "url": "",
            "login_state_id": profile["id"],
            "steps": [{"desc": "打开页面", "expect": "页面正常"}],
        }
        response = client.put(f"/api/cases/{case_id}", json=body)
        self.assertEqual(response.status_code, 200, response.text)
        case = response.json()
        self.assertEqual(case["login_state_id"], profile["id"])
        self.assertEqual(case["login_state"]["name"], "测试-管理员2")
        self.assertTrue(case["login_state"]["compatible"])

        # 用例地址不匹配，保存拦截
        body["url"] = "https://other.example.net/page"
        response = client.put(f"/api/cases/{case_id}", json=body)
        self.assertEqual(response.status_code, 400)
        body["url"] = ""

        # 批次创建时登录态可用
        response = client.post(
            f"/api/sets/{set_id}/runs", json={"case_ids": [case_id]}
        )
        self.assertEqual(response.status_code, 202, response.text)

        # 删除被引用时拦截
        response = client.delete(f"/api/login-states/{profile['id']}")
        self.assertEqual(response.status_code, 400)
        self.assertIn("1 条用例", response.json()["detail"])

        # 清掉引用后可删除
        body["login_state_id"] = None
        response = client.put(f"/api/cases/{case_id}", json=body)
        self.assertEqual(response.status_code, 200, response.text)
        response = client.delete(f"/api/login-states/{profile['id']}")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(client.get("/api/login-states").json()["count"], 0)


    def test_5_precondition_dependencies(self):
        """依赖下拉的保存校验、批次闭包/拓扑、单条运行拦截。"""
        client = TestClient(self.app)
        client.__enter__()
        try:
            client.post(
                "/api/auth/register",
                json={"username": "preuser", "password": "123456"},
            )
            client.put(
                "/api/settings",
                json={
                    "llm_base_url": "https://example.com/chat/completions",
                    "llm_model": "fake",
                    "llm_supports_vision": True,
                    "api_key": "sk-fake",
                },
            )
            set_a = client.post(
                "/api/sets", json={"name": "依赖集A", "url": "https://demo.example.com"}
            ).json()["id"]
            set_b = client.post(
                "/api/sets", json={"name": "依赖集B", "url": "https://demo.example.com"}
            ).json()["id"]

            def make_case(set_id, name):
                case = client.post(
                    f"/api/sets/{set_id}/cases", json={"name": name}
                ).json()
                client.put(
                    f"/api/cases/{case['id']}",
                    json={
                        "name": name,
                        "url": "",
                        "steps": [{"desc": "打开页面", "expect": "页面正常"}],
                    },
                )
                return case["id"]

            case_a = make_case(set_a, "用例A")
            case_b = make_case(set_a, "用例B")
            case_c = make_case(set_a, "用例C")
            case_other = make_case(set_b, "外集用例")

            # 保存前置条件 + 依赖
            response = client.put(
                f"/api/cases/{case_b}",
                json={
                    "name": "用例B",
                    "url": "",
                    "precondition": "页面已经登录",
                    "depends_on_case_id": case_a,
                    "steps": [{"desc": "打开页面", "expect": "页面正常"}],
                },
            )
            self.assertEqual(response.status_code, 200, response.text)
            data = response.json()
            self.assertEqual(data["precondition"], "页面已经登录")
            self.assertEqual(data["depends_on_case_id"], case_a)
            self.assertEqual(data["dependency"]["name"], "用例A")
            self.assertEqual(data["dependency_chain"][0]["case_id"], case_a)

            # 不能依赖自己
            response = client.put(
                f"/api/cases/{case_a}",
                json={
                    "name": "用例A",
                    "steps": [{"desc": "打开页面", "expect": "页面正常"}],
                    "depends_on_case_id": case_a,
                },
            )
            self.assertEqual(response.status_code, 400)

            # 不能形成环
            response = client.put(
                f"/api/cases/{case_a}",
                json={
                    "name": "用例A",
                    "steps": [{"desc": "打开页面", "expect": "页面正常"}],
                    "depends_on_case_id": case_b,
                },
            )
            self.assertEqual(response.status_code, 400)

            # 不能依赖别的集
            response = client.put(
                f"/api/cases/{case_b}",
                json={
                    "name": "用例B",
                    "steps": [{"desc": "打开页面", "expect": "页面正常"}],
                    "depends_on_case_id": case_other,
                },
            )
            self.assertEqual(response.status_code, 400)

            # 只勾 B，缺 A，不能开始
            response = client.post(
                f"/api/sets/{set_a}/runs", json={"case_ids": [case_b]}
            )
            self.assertEqual(response.status_code, 400)
            self.assertIn("缺少前置用例", response.json()["detail"])

            # 勾 A+B，强制 serial，A 在前
            response = client.post(
                f"/api/sets/{set_a}/runs",
                json={"case_ids": [case_b, case_a], "mode": "parallel"},
            )
            self.assertEqual(response.status_code, 202, response.text)
            payload = response.json()
            self.assertEqual(payload["mode"], "serial")
            batch = client.get(f"/api/batches/{payload['batch_id']}").json()
            self.assertEqual(batch["mode"], "serial")
            self.assertEqual(
                [item["case_name"] for item in batch["cases"]], ["用例A", "用例B"]
            )
            self.assertEqual(batch["cases"][1]["depends_on_case_id"], case_a)
            self.assertEqual(batch["cases"][1]["depends_on_case_name"], "用例A")

            # 重跑失败项：B 失败时把依赖 A 一起带进新批次
            run_a = batch["cases"][0]["run_id"]
            run_b = batch["cases"][1]["run_id"]
            repo.finish_run(
                run_a,
                "done",
                "pass",
                {"total": 1, "pass": 1, "fail": 0, "blocked": 0, "skipped": 0},
            )
            repo.finish_run(
                run_b,
                "done",
                "fail",
                {"total": 1, "pass": 0, "fail": 1, "blocked": 0, "skipped": 0},
            )
            response = client.post(f"/api/batches/{payload['batch_id']}/rerun")
            self.assertEqual(response.status_code, 202, response.text)
            rerun_batch = client.get(
                f"/api/batches/{response.json()['batch_id']}"
            ).json()
            self.assertEqual(
                [item["case_name"] for item in rerun_batch["cases"]],
                ["用例A", "用例B"],
            )
            self.assertEqual(rerun_batch["mode"], "serial")

            # 单条运行有依赖的用例直接拒绝
            response = client.post(f"/api/cases/{case_b}/runs")
            self.assertEqual(response.status_code, 400)

            # 链式依赖：C 依赖 B、B 依赖 A，只勾 C 缺两层
            response = client.put(
                f"/api/cases/{case_c}",
                json={
                    "name": "用例C",
                    "steps": [{"desc": "打开页面", "expect": "页面正常"}],
                    "depends_on_case_id": case_b,
                },
            )
            self.assertEqual(response.status_code, 200, response.text)

            response = client.post(
                f"/api/sets/{set_a}/runs", json={"case_ids": [case_c]}
            )
            self.assertEqual(response.status_code, 400)
            detail = response.json()["detail"]
            self.assertIn("用例A", detail)
            self.assertIn("用例B", detail)

            response = client.post(
                f"/api/sets/{set_a}/runs",
                json={"case_ids": [case_c, case_a, case_b]},
            )
            self.assertEqual(response.status_code, 202, response.text)
            batch = client.get(
                f"/api/batches/{response.json()['batch_id']}"
            ).json()
            self.assertEqual(
                [item["case_name"] for item in batch["cases"]],
                ["用例A", "用例B", "用例C"],
            )
        finally:
            client.__exit__(None, None, None)


if __name__ == "__main__":
    unittest.main()
