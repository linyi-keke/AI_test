"""本地启动入口。

比直接敲 `uvicorn ... --reload` 更稳：Windows 上 Uvicorn 的 reload
会用 SelectorEventLoop，而 Playwright 启动浏览器需要 ProactorEventLoop。
这里默认不开 reload，绕开这个坑。
"""

import argparse
import sys

import uvicorn


def main():
    parser = argparse.ArgumentParser(description="启动 AI 测试服务")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument(
        "--reload",
        action="store_true",
        help="代码改动后自动重启。Windows 上不可用，会与 Playwright 冲突",
    )
    args = parser.parse_args()

    if args.reload and sys.platform == "win32":
        raise SystemExit(
            "Windows 下不能同时使用 --reload 和 Playwright：\n"
            "Uvicorn 的 reload 会切换到不支持子进程的 SelectorEventLoop。\n"
            "请去掉 --reload，改完代码后手动重启服务。"
        )

    uvicorn.run(
        "app.main:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
    )


if __name__ == "__main__":
    main()
