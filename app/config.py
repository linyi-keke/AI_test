"""全局配置。

模型网关那几项必须填对，否则跑不起来。
其余阈值都是经验值，跑几次觉得不合适再调。
"""

import os
from pathlib import Path

# ---------- 模型网关（必须填） ----------
# 接口地址，要写到 /chat/completions 这一层，例如 https://xxx/compatible-mode/v1/chat/completions
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.deepseek.com/chat/completions")
# 鉴权用的 key，会放在请求头 Authorization: Bearer 后面。
# 优先读 LLM_API_KEY，同时兼容 DEEPSEEK_API_KEY。
# 不要写死在代码里；启动前用环境变量传入
LLM_API_KEY = os.getenv("LLM_API_KEY") or os.getenv("DEEPSEEK_API_KEY", "")
# 模型名称，要和网关上注册的名字一致
LLM_MODEL = os.getenv("LLM_MODEL", "deepseek-flash")
# 网关是否支持图片输入。如果只支持纯文字，改成 False，那样断言就只能看页面文字
LLM_SUPPORTS_VISION = os.getenv("LLM_SUPPORTS_VISION", "true").lower() == "true"

# ---------- 目录 ----------
# 项目根目录（app 的上一层）
BASE_DIR = Path(__file__).resolve().parent.parent
# 每次运行产生的截图和报告都放这里
RUNS_DIR = BASE_DIR / "runs"
STATIC_DIR = BASE_DIR / "static"

# Playwright 和 Chromium 的临时文件目录。
# Windows 上系统 %TEMP% 有时会被安全软件/沙箱限制，导致
# “EPERM: operation not permitted, mkdtemp ...playwright-artifacts-...” 。
# 固定放到项目内，目录一定可写，也不污染系统临时目录。
if os.name == "nt":
    RUNTIME_TMP_DIR = BASE_DIR / ".runtime-tmp"
    RUNTIME_TMP_DIR.mkdir(parents=True, exist_ok=True)
    os.environ["TMP"] = str(RUNTIME_TMP_DIR)
    os.environ["TEMP"] = str(RUNTIME_TMP_DIR)

# ---------- 浏览器 ----------
VIEWPORT_WIDTH = 1440
VIEWPORT_HEIGHT = 900
# 无头模式。想亲眼看它怎么操作，改成 False
HEADLESS = os.getenv("HEADLESS", "true").lower() == "true"
# 可选：指定本机 Chrome/Chromium 的 exe 路径。
# 留空则自动探测本机已有浏览器；都找不到才用 playwright install 装好的浏览器
BROWSER_EXECUTABLE = os.getenv("BROWSER_EXECUTABLE", "")


def _guess_browser_executable():
    """自动找一个本机可用的 Chromium/Chrome。

    Playwright 升级后经常出现「要 Chromium 1255，但机器上只有 1234」。
    直接指定 executable_path 可以复用已有浏览器，省掉一次大下载。
    优先用 Playwright 自己目录下版本最高的，其次用系统 Chrome。
    """
    if BROWSER_EXECUTABLE:
        return BROWSER_EXECUTABLE

    if os.name != "nt":
        return ""

    candidates = []

    # Playwright 已下载的 Chromium，版本号从高到低
    local_app_data = Path(os.getenv("LOCALAPPDATA", ""))
    playwright_root = local_app_data / "ms-playwright"
    for pattern in ("chromium-*/chrome-win64/chrome.exe", "chromium-*/chrome-win/chrome.exe"):
        candidates.extend(sorted(playwright_root.glob(pattern), reverse=True))

    # 系统安装的 Chrome
    for root in (
        os.getenv("PROGRAMFILES", r"C:\Program Files"),
        os.getenv("PROGRAMFILES(X86)", r"C:\Program Files (x86)"),
        str(local_app_data),
    ):
        candidates.append(Path(root) / "Google" / "Chrome" / "Application" / "chrome.exe")

    for candidate in candidates:
        try:
            if candidate.is_file():
                return str(candidate)
        except OSError:
            continue

    return ""


BROWSER_EXECUTABLE = _guess_browser_executable()
# 打开被测地址的超时时间，单位毫秒
PAGE_OPEN_TIMEOUT = 30_000

# ---------- 单个步骤的执行阈值 ----------
# 一个步骤最多让模型出几次动作。轮数越多越能应对复杂步骤，但也越慢越贵
MAX_ACTION_ROUNDS = 8
# 一个步骤最多跑多少秒，超过就判定阻断
MAX_STEP_SECONDS = 120
# 连续几轮做完全一样的动作、且页面文字没变化，就判定卡住
STUCK_SAME_ROUNDS = 3
# 每个动作执行后等多久让页面反应，单位毫秒
ACTION_WAIT_MS = 800
# 每轮最多给模型看多少个可交互元素。太多会干扰判断，也会烧 token
MAX_ELEMENTS = 60
# 页面文字最多截取多少字
MAX_PAGE_TEXT = 3000

# ---------- 阻断判断规则 ----------
# 页面文字里出现这些词，就认为页面出了异常。
# 注意别放太通用的词（比如裸的 500、404），否则正常页面也会误判
ERROR_KEYWORDS = [
    "系统繁忙",
    "服务器错误",
    "服务异常",
    "请求失败",
    "网络异常",
    "页面不存在",
]
# 网址里出现这些词，就认为跳到了登录页
LOGIN_URL_KEYWORDS = ["login", "signin", "sso"]
# 是否启用上面的关键词检查。如果被测页面本身就会展示这些词，就关掉
ENABLE_KEYWORD_CHECK = True

# ---------- 人机验证/验证码识别 ----------
# 命中这些强特征词，说明目标站点弹出了验证码或滑块验证。
# 不要放裸的「验证码」三个字，否则普通的验证码输入表单也会被误判。
CAPTCHA_KEYWORDS = [
    "滑动拼图验证",
    "向右拖动滑块填充拼图",
    "拖动滑块匹配曲线",
    "拖动滑块完成拼图",
    "请完成安全验证",
    "请完成人机验证",
    "安全验证",
    "人机验证",
    "滑块验证",
    "Slide CAPTCHA",
    "Verify you are human",
    "Checking your browser",
    "Just a moment...",
]
# 页面标题命中这些词也认为是验证码挑战页
CAPTCHA_TITLE_KEYWORDS = [
    "安全验证",
    "人机验证",
    "验证码校验",
    "Just a moment",
    "Attention Required",
]
# 关闭后就不再自动识别验证码页面
ENABLE_CAPTCHA_CHECK = True

# ---------- 人工接管 ----------
# 开启后浏览器以有头模式启动；遇到验证码会暂停，等前端点「完成验证，继续」
HUMAN_TAKEOVER = os.getenv("HUMAN_TAKEOVER", "false").lower() == "true"
# 人工处理验证码的最长等待时间，单位秒
CAPTCHA_WAIT_SECONDS = int(os.getenv("CAPTCHA_WAIT_SECONDS", "300"))
# 人工完成后是否自动检测成功并继续；检测不到时仍可用前端按钮
HUMAN_AUTO_RESUME = os.getenv("HUMAN_AUTO_RESUME", "true").lower() == "true"
# 自动检测「验证成功」的页面文字
HUMAN_SUCCESS_KEYWORDS = [
    "验证成功",
    "验证通过",
    "校验通过",
    "滑动验证成功",
    "verification successful",
    "verified successfully",
]
# 人工等待期间轮询页面的间隔，单位秒
HUMAN_POLL_INTERVAL_SECONDS = 2
# 人工完成验证后保存的浏览器会话，用来复用 cookies / localStorage
STORAGE_STATE_PATH = BASE_DIR / ".session" / "storage_state.json"

# ---------- 浏览器弹窗处理 ----------
# 弹窗必须立刻处理掉，否则页面会被阻塞，后面的操作全做不了。
# 但无脑点确定会出问题：比如测「点取消后数据保留」，自动点确定就把数据删了。
#
# 处理规则：
#   alert 只有确定按钮，一律点确定
#   confirm 和 prompt 有取消，先看步骤描述里有没有下面这些词
#   命中就点取消，没命中就用 DIALOG_DEFAULT_ACTION
DIALOG_DEFAULT_ACTION = "accept"  # accept 点确定，dismiss 点取消
# 步骤描述里出现这些词，说明你想点取消
DIALOG_CANCEL_KEYWORDS = ["取消", "拒绝", "放弃", "不确认"]
# confirm 点确定后，页面可能延迟约 1 秒再弹下一个 alert。
# 动作执行完多等一会儿，把链式弹窗收全
DIALOG_CHAIN_WAIT_MS = 1200

# ---------- 模型调用 ----------
# 单次模型调用的超时时间，单位秒。带截图的调用比较慢，别设太小
LLM_TIMEOUT = 120
LLM_TEMPERATURE = 0
