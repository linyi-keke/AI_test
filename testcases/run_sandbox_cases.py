# -*- coding: utf-8 -*-
"""批量执行 sandbox 用例。

导入功能只负责把用例填进首页表单，40 条用例一条条手点太慢，
这个脚本直接调用 /api/runs，跑完输出通过率，并和用例里的
expect_status 对比（阻断用例预期就是 blocked）。

用法：
    python testcases/run_sandbox_cases.py
    python testcases/run_sandbox_cases.py --ids CLICK-001 TYPE-001
    python testcases/run_sandbox_cases.py --base http://127.0.0.1:8000
"""

import argparse
import datetime
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def request_json(url, payload=None, timeout=30):
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def resolve_url(base, url):
    if url.startswith("http://") or url.startswith("https://"):
        return url
    if not url.startswith("/"):
        url = "/" + url
    return base.rstrip("/") + url


def run_case(base, case, poll_seconds=3, max_wait=300):
    payload = {
        "url": resolve_url(base, case.get("url") or "/sandbox"),
        "steps": [
            {"desc": s.get("desc", ""), "expect": s.get("expect", "")}
            for s in case.get("steps", [])
        ],
    }
    started = time.time()
    run_id = request_json(base + "/api/runs", payload)["run_id"]

    while True:
        state = request_json(base + "/api/runs/" + run_id)
        if state.get("status") != "running":
            break
        if time.time() - started > max_wait:
            raise TimeoutError(f"{case['id']} 超过 {max_wait} 秒还没跑完")
        time.sleep(poll_seconds)

    # 任务级 status 只说明「任务跑完了」，步骤结论要单独看：
    # 全部 pass 才是 pass，有 blocked 就算 blocked（阻断用例的预期结果）
    step_statuses = [item.get("status") for item in state.get("results", [])]
    if state.get("status") != "done":
        verdict = state.get("status")
    elif step_statuses and all(s == "pass" for s in step_statuses):
        verdict = "pass"
    elif "blocked" in step_statuses:
        verdict = "blocked"
    elif "fail" in step_statuses:
        verdict = "fail"
    else:
        verdict = state.get("status")

    return {
        "id": case["id"],
        "title": case.get("title", ""),
        "expected": case.get("expect_status", "pass"),
        "status": verdict,
        "summary": state.get("summary"),
        "error": state.get("error", ""),
        "elapsed": round(time.time() - started, 1),
        "report": f"{base}/runs/{run_id}/report.html",
        "results": [
            {
                "index": item.get("index"),
                "status": item.get("status"),
                "blocked": item.get("blocked"),
                "reason": (item.get("assert") or {}).get("reason", ""),
            }
            for item in state.get("results", [])
        ],
    }


def main():
    parser = argparse.ArgumentParser(description="批量执行 sandbox 用例")
    parser.add_argument("--base", default="http://127.0.0.1:8000", help="服务地址")
    parser.add_argument(
        "--cases",
        default=str(BASE_DIR / "testcases" / "sandbox_cases.json"),
        help="用例 JSON 路径",
    )
    parser.add_argument("--ids", nargs="*", help="只跑指定用例 id")
    parser.add_argument("--out", default="", help="结果 JSON 保存路径")
    parser.add_argument("--poll", type=int, default=3, help="轮询间隔秒数")
    args = parser.parse_args()

    cases = json.loads(Path(args.cases).read_text(encoding="utf-8"))["cases"]
    if args.ids:
        wanted = set(args.ids)
        cases = [c for c in cases if c["id"] in wanted]
    if not cases:
        print("没有匹配到用例")
        return 2

    print(f"共 {len(cases)} 条用例，目标服务 {args.base}")
    results = []
    for index, case in enumerate(cases, start=1):
        print(f"[{index}/{len(cases)}] {case['id']} {case.get('title', '')} …", flush=True)
        try:
            result = run_case(args.base, case, poll_seconds=args.poll)
        except Exception as exc:  # 单条失败不影响后面的
            result = {
                "id": case["id"],
                "title": case.get("title", ""),
                "expected": case.get("expect_status", "pass"),
                "status": "error",
                "error": str(exc),
                "elapsed": 0,
                "report": "",
                "results": [],
            }
        ok = result["status"] == result["expected"]
        result["matched"] = ok
        results.append(result)
        mark = "OK  " if ok else "差异"
        print(
            f"    {mark} 实际={result['status']} 预期={result['expected']} "
            f"{result['elapsed']}s  {result.get('error', '')}".rstrip(),
            flush=True,
        )

    matched = sum(1 for r in results if r["matched"])
    print("\n===== 汇总 =====")
    print(f"总数 {len(results)}，符合预期 {matched}，不符合 {len(results) - matched}")
    for result in results:
        if not result["matched"]:
            print(f"  - {result['id']}: 实际 {result['status']}，预期 {result['expected']}")

    counts = {}
    for result in results:
        counts[result["status"]] = counts.get(result["status"], 0) + 1
    print("状态分布：", "，".join(f"{k} {v}" for k, v in sorted(counts.items())))

    out_path = args.out
    if not out_path:
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = str(BASE_DIR / "runs" / f"sandbox_suite_{stamp}.json")
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    Path(out_path).write_text(
        json.dumps({"base": args.base, "results": results}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("结果已保存：", out_path)
    return 0 if matched == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
