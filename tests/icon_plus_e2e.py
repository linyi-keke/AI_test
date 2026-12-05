"""真实页面回归：纯图标加号能被 click_text 兜底点到。"""

import asyncio
import os
import sys
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import browser, config  # noqa: E402

os.environ["TMP"] = str(ROOT / ".runtime-tmp")
os.environ["TEMP"] = str(ROOT / ".runtime-tmp")


async def main():
    async with async_playwright() as p:
        instance, page = await browser.launch(
            p, True, config.VIEWPORT_WIDTH, config.VIEWPORT_HEIGHT
        )
        try:
            await page.goto(
                "https://amg.kiapmd.dev/product/digital-pressure-gauge",
                wait_until="domcontentloaded",
                timeout=30000,
            )
            await page.wait_for_timeout(1000)
            await page.get_by_role("button", name="Add to Cart").click()
            await page.wait_for_timeout(1200)

            quantity = page.locator("span.font-bold.tabular-nums").first
            print("before:", await quantity.inner_text())

            ok, note = await browser.do_action(
                page, {"action": "click_text", "text": "+"}, handles=[]
            )
            print("action:", ok, note)
            await page.wait_for_timeout(800)
            print("after:", await quantity.inner_text())
            assert ok
            assert (await quantity.inner_text()).strip() == "2"
            print("icon plus e2e ok")
        finally:
            await instance.close()


if __name__ == "__main__":
    asyncio.run(main())
