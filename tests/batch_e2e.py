"""批量执行后端冒烟：真实 Chromium + 假模型网关。

需要先启动：
    python tests/run_fake_model.py
    AI_TEST_DB=.tmp/batch-e2e.db python run.py --port 8021
"""

import time

import httpx

BASE = "http://127.0.0.1:8021"
FIXTURE = "http://127.0.0.1:8012/fixture"
STEP = {"desc": "点击页面上的提交按钮", "expect": "页面出现“提交成功”"}


def wait_batch(client, batch_id, timeout=120):
    deadline = time.time() + timeout
    max_running = 0
    last = None
    while time.time() < deadline:
        batch = client.get(f"/api/batches/{batch_id}").json()
        last = batch
        max_running = max(max_running, batch["progress"]["running"])
        if batch["status"] in ("done", "failed"):
            return batch, max_running
        time.sleep(0.3)
    raise TimeoutError(f"batch timeout: {last}")


def build_cases(client, set_id, count):
    cases = []
    for index in range(count):
        case = client.post(
            f"/api/sets/{set_id}/cases", json={"name": f"批量用例 {index + 1}"}
        ).json()
        client.put(
            f"/api/cases/{case['id']}",
            json={"name": case["name"], "url": "", "steps": [STEP]},
        )
        cases.append(case["id"])
    return cases


with httpx.Client(base_url=BASE, timeout=30) as client:
    response = client.post(
        "/api/auth/register",
        json={"username": "batchtest", "password": "123456", "nickname": "批量测试"},
    )
    print("register:", response.status_code)
    client.put(
        "/api/settings",
        json={
            "llm_base_url": "http://127.0.0.1:8012/chat/completions",
            "llm_model": "fake-model",
            "llm_supports_vision": True,
            "api_key": "sk-fake",
        },
    )

    set_id = client.post(
        "/api/sets", json={"name": "批量冒烟集", "url": FIXTURE}
    ).json()["id"]
    case_ids = build_cases(client, set_id, 3)

    response = client.post(
        f"/api/sets/{set_id}/runs",
        json={"case_ids": case_ids, "mode": "parallel"},
    )
    print("parallel create:", response.status_code, response.text)
    batch = response.json()
    final, max_running = wait_batch(client, batch["batch_id"])
    print("parallel final:", final["status"], final["result"], final["progress"])
    print("max running:", max_running)

    response = client.post(
        f"/api/sets/{set_id}/runs",
        json={"case_ids": case_ids, "mode": "serial"},
    )
    serial = response.json()
    final, max_serial = wait_batch(client, serial["batch_id"])
    print("serial final:", final["status"], final["result"], final["progress"])
    print("max serial running:", max_serial)

    assert final["progress"]["pass"] == 3
    assert max_running <= 2
    assert max_serial <= 1
    print("batch e2e ok")
