"""原型截图脚本：只用于设计自检，不属于正式应用。"""

import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import BROWSER_EXECUTABLE  # noqa: E402

TMP = ROOT / ".runtime-tmp"
TMP.mkdir(exist_ok=True)
# Windows 上系统 %TEMP% 常被限制，Playwright 会在那里 mkdtemp 失败
os.environ["TMP"] = str(TMP)
os.environ["TEMP"] = str(TMP)

BASE = "http://127.0.0.1:8011/"
OUT = Path(__file__).parent / "shots"
OUT.mkdir(exist_ok=True)


def fill_login(page, password):
    page.fill("#loginUser", "zhangsan")
    page.fill("#loginPass", password)
    page.click("#authSubmit")


def register(page):
    page.click("#tabRegister")
    page.wait_for_timeout(250)
    page.fill("#loginUser", "zhangsan")
    page.fill("#regName", "张同学")
    page.fill("#loginPass", "123456")
    page.fill("#regConfirm", "123456")
    page.click("#authSubmit")


with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path=BROWSER_EXECUTABLE or None,
        args=["--no-sandbox", "--disable-dev-shm-usage"],
    )

    page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
    page.goto(BASE)
    page.wait_for_timeout(1500)
    page.screenshot(path=OUT / "01-login.png")

    page.click("#tabRegister")
    page.wait_for_timeout(400)
    page.screenshot(path=OUT / "02-register.png")
    page.click("#tabLogin")
    page.wait_for_timeout(200)

    fill_login(page, "wrong123")
    page.wait_for_timeout(1400)
    page.screenshot(path=OUT / "03-login-error.png")

    page.click("#tabRegister")
    page.wait_for_timeout(250)
    page.fill("#loginUser", "zhangsan")
    page.fill("#regName", "张同学")
    page.fill("#loginPass", "123456")
    page.fill("#regConfirm", "123456")
    page.click("#authSubmit")
    page.wait_for_timeout(5200)
    page.screenshot(path=OUT / "04-home.png")

    page.click('.module-card[data-nav="sets"]')
    page.wait_for_timeout(700)
    page.screenshot(path=OUT / "05-sets.png")

    page.click("#newSetBtn")
    page.wait_for_timeout(450)
    page.screenshot(path=OUT / "05b-new-set.png")
    page.keyboard.press("Escape")
    page.wait_for_timeout(300)

    page.click(".set-card")
    page.wait_for_timeout(600)
    page.screenshot(path=OUT / "06-cases.png")

    page.click('.breadcrumb a[data-nav="sets"]')
    page.wait_for_timeout(500)
    page.click(".set-card:nth-child(3)")
    page.wait_for_timeout(600)
    page.screenshot(path=OUT / "06b-empty-cases.png")

    page.click('.breadcrumb a[data-nav="sets"]')
    page.wait_for_timeout(400)
    page.click(".set-card")
    page.wait_for_timeout(400)
    page.click(".case-row")
    page.wait_for_timeout(700)
    page.screenshot(path=OUT / "07-editor.png", full_page=True)

    mobile = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
    mobile.goto(BASE)
    mobile.wait_for_timeout(1200)
    mobile.screenshot(path=OUT / "08-login-mobile.png")

    register(mobile)
    mobile.wait_for_timeout(5200)
    mobile.screenshot(path=OUT / "09-home-mobile.png")

    mobile.click('.module-card[data-nav="sets"]')
    mobile.wait_for_timeout(600)
    mobile.click(".set-card")
    mobile.wait_for_timeout(500)
    mobile.click(".case-row")
    mobile.wait_for_timeout(700)
    mobile.screenshot(path=OUT / "10-editor-mobile.png", full_page=True)

    browser.close()

print("done", sorted(item.name for item in OUT.glob("*.png")))
