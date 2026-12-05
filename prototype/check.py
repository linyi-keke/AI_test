"""原型交互冒烟测试：确认可点原型的关键路径没有断。"""

import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import BROWSER_EXECUTABLE  # noqa: E402

TMP = ROOT / ".runtime-tmp"
TMP.mkdir(exist_ok=True)
os.environ["TMP"] = str(TMP)
os.environ["TEMP"] = str(TMP)

BASE = "http://127.0.0.1:8011/"


def expect(condition, message):
    if not condition:
        raise AssertionError(message)


with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path=BROWSER_EXECUTABLE or None,
        args=["--no-sandbox", "--disable-dev-shm-usage"],
    )
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.goto(BASE)
    page.wait_for_timeout(800)

    # 注册进入
    page.click("#tabRegister")
    page.fill("#loginUser", "zhangsan")
    page.fill("#regName", "张同学")
    page.fill("#loginPass", "123456")
    page.fill("#regConfirm", "123456")
    page.click("#authSubmit")
    page.wait_for_timeout(1900)
    expect(page.locator("#screen-home.active").count() == 1, "注册后没有进入首页")

    # 用例集：新建
    page.click('.module-card[data-nav="sets"]')
    page.wait_for_timeout(400)
    expect(page.locator(".set-card").count() == 3, "初始用例集数量不对")
    page.click("#newSetBtn")
    page.fill("#setName", "冒烟测试集")
    page.fill("#setDesc", "自动化检查用")
    page.fill("#setUrl", "https://smoke.example.com")
    page.click("#setForm button[type=submit]")
    page.wait_for_timeout(400)
    expect(page.locator(".set-card").count() == 4, "新建用例集后数量不对")
    expect(page.locator(".set-card").first.inner_text().find("冒烟测试集") >= 0, "新用例集没出现在第一个")

    # 重命名
    page.locator(".set-card").first.locator("[data-menu]").click()
    page.locator(".set-card").first.locator('[data-act="rename"]').click()
    page.fill("#setName", "冒烟集-改")
    page.click("#setForm button[type=submit]")
    page.wait_for_timeout(300)
    expect("冒烟集-改" in page.locator(".set-card").first.inner_text(), "重命名没生效")

    # 删除 + 撤销
    page.locator(".set-card").first.locator("[data-menu]").click()
    page.locator(".set-card").first.locator('[data-act="delete"]').click()
    page.wait_for_timeout(200)
    page.click("#confirmOk")
    page.wait_for_timeout(300)
    expect(page.locator(".set-card").count() == 3, "删除后数量不对")
    page.click("#toastAction")
    page.wait_for_timeout(300)
    expect(page.locator(".set-card").count() == 4, "撤销删除失败")

    # 进入用例集，新建用例
    page.locator(".set-card").first.click()
    page.wait_for_timeout(300)
    page.click("#newCaseBtn")
    page.fill("#caseName", "冒烟用例")
    page.click("#caseForm button[type=submit]")
    page.wait_for_timeout(500)
    expect(page.locator("#screen-editor.active").count() == 1, "新建用例后没进入编辑页")
    expect(page.input_value("#caseTitle") == "冒烟用例", "编辑页标题不对")

    # 加步骤、填写、保存
    page.click("#addStep")
    page.wait_for_timeout(200)
    page.fill('[data-step-index="0"] [data-step-field="desc"]', "打开页面")
    page.fill('[data-step-index="0"] [data-step-field="expect"]', "页面正常显示")
    page.click("#saveBtn")
    page.wait_for_timeout(300)
    expect("已保存" in page.locator("#saveState").inner_text(), "保存后状态不对")

    # 未保存拦截
    page.fill("#caseTitle", "冒烟用例-改")
    page.click(".brand")
    page.wait_for_timeout(300)
    expect(page.locator("#modalConfirm.open").count() == 1, "未保存离开没有拦截")
    page.locator("#modalConfirm .modal-actions [data-close]").click()
    page.wait_for_timeout(200)
    expect(page.locator("#screen-editor.active").count() == 1, "取消后不应该离开编辑页")

    # 保存后离开
    page.click("#saveBtn")
    page.wait_for_timeout(200)
    page.click(".brand")
    page.wait_for_timeout(300)
    expect(page.locator("#screen-home.active").count() == 1, "保存后返回首页失败")

    # 退出登录
    page.click("#userTrigger")
    page.click("#menuLogout")
    page.wait_for_timeout(400)
    expect(page.locator("#screen-login.active").count() == 1, "退出登录后没回登录页")

    browser.close()

print("smoke ok")
