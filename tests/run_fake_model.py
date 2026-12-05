"""单独启动假模型网关（8012），供前端联调/演示用。

    .venv\\Scripts\\python.exe tests\\run_fake_model.py

它同时提供：
- POST /chat/completions：第一次点击“提交”，之后返回 done；断言直接通过
- GET /fixture：一个带“提交”按钮的测试页
- GET /reset：把动作轮次重置
"""

import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.e2e_smoke import start_fake_server  # noqa: E402

if __name__ == "__main__":
    server = start_fake_server()
    print("fake model ready at http://127.0.0.1:8012/")
    print("fixture: http://127.0.0.1:8012/fixture")
    threading.Event().wait()
