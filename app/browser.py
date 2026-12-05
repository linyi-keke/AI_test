"""浏览器操作。

这里只做四件事：启动浏览器、打开地址、截图、读页面内容、执行模型给的动作。
判断该做什么动作是模型的事，这里不掺业务判断。
"""

import asyncio
import random
import re
import time
from pathlib import Path

from playwright.async_api import Error as PlaywrightError
from playwright.async_api import async_playwright

from app import config

# 我认为「用户能操作」的元素就这几种。范围故意收窄，宁可漏也不要把整页 div 都抓进来
INTERACTIVE_SELECTOR = (
    'a, button, input, textarea, select, '
    '[role="button"], [role="link"], [role="slider"], [contenteditable="true"]'
)

# 需要盯数值的元素：进度条、倒计时、计数器。
# 这些元素通常不可点击，但模型需要看到它们的当前值
VALUE_SELECTOR = '[role="progressbar"], progress, [aria-valuenow]'


async def launch(playwright, headless, width, height, storage_state=None):
    """启动浏览器并新建一个页面，返回 (浏览器对象, 页面对象)。

    storage_state 用于给这次运行注入测试登录态；None 表示全新未登录上下文。
    """
    launch_options = {"headless": headless}
    # 指定了本机浏览器就直接用，省掉 playwright install 那一步。
    # 适合内网机器、或者已经有 Chrome/Edge 不想再下一份 Chromium 的场景
    if config.BROWSER_EXECUTABLE:
        launch_options["executable_path"] = config.BROWSER_EXECUTABLE

    browser = await playwright.chromium.launch(**launch_options)
    context_options = {
        "viewport": {"width": width, "height": height},
        "locale": "zh-CN",
    }
    if storage_state:
        context_options["storage_state"] = storage_state
    context = await browser.new_context(**context_options)
    page = await context.new_page()

    # 浏览器原生弹窗（alert/confirm/prompt）有两个麻烦：
    # 一是截图拍不到，它属于浏览器界面不属于网页内容；
    # 二是 Playwright 不监听的话会自动把它关掉。
    # 结果是弹窗弹了模型却完全不知道。所以这里挂一个列表记录弹窗，
    # 断言阶段再当文字证据交给模型。
    # current_step_desc 是给弹窗监听器用的，靠它判断该点确定还是取消
    page.dialog_log = []
    page.current_step_desc = ""
    # 记录「首屏已经画好」，避免每次截图都重新判断
    track_visual_state(page)
    page.on(
        "dialog",
        lambda dialog: asyncio.create_task(_collect_dialog(dialog, page)),
    )

    return browser, page


def _decide_dialog_action(dialog, step_desc):
    """决定这个弹窗该点确定还是取消。

    alert 只有确定按钮，没得选，一律确定。
    confirm 和 prompt 有取消，先看步骤描述里有没有取消的意图，
    有就点取消，没有就用配置里的默认动作。

    注意：这里是关键词匹配，比较粗糙。步骤描述写得含糊时会走默认动作。
    """
    if dialog.type == "alert":
        return "accept"

    for word in config.DIALOG_CANCEL_KEYWORDS:
        if word in step_desc:
            return "dismiss"

    return config.DIALOG_DEFAULT_ACTION


async def _collect_dialog(dialog, page):
    """记录弹窗内容，并按规则点确定或取消。

    必须立刻处理，否则页面会一直卡在弹窗上，后面的动作全做不了。
    """
    action = _decide_dialog_action(dialog, page.current_step_desc)

    page.dialog_log.append(
        {
            "type": dialog.type,  # alert / confirm / prompt / beforeunload
            "message": dialog.message,
            # 记下系统做了什么，报告里要写清楚，免得看的人误以为是页面自己关的
            "handled": "点确定" if action == "accept" else "点取消",
        }
    )

    try:
        if action == "dismiss":
            await dialog.dismiss()
        else:
            await dialog.accept()
    except Exception:
        # 弹窗可能已经被关掉了，忽略即可
        pass


async def open_url(page, url, timeout):
    """打开被测地址。

    用 domcontentloaded 而不是 load，是因为有些页面有一直加载不完的资源，
    等 load 会白白卡住。打开后再多等一秒，让前端渲染稳定下来。
    """
    await page.goto(url, wait_until="domcontentloaded", timeout=timeout)
    await page.wait_for_timeout(1000)


async def scroll_to_keyword(page, text):
    """把页面滚到跟这段文字相关的位置。

    步骤描述里通常会提到要操作的东西的名字，比如「在 Fruits 下拉框里选 Grape」。
    按这些词在页面上找到对应的文字，滚过去，截图就能拍到相关区域。
    不这么做的话，页面长的时候截图只能拍到顶部，看不到真正要操作的地方。

    找不到匹配就保持当前位置不动，返回空字符串。
    """
    if not text:
        return ""

    try:
        matched = await page.evaluate(
            r"""(desc) => {
                // 把描述拆成候选词。太短的词容易误匹配，跳过
                const words = desc
                    .split(/[\s,，。、;；()（）\[\]【】"']+/)
                    .filter(w => w.length >= 3);
                if (words.length === 0) return '';

                // 关键：不能看到第一个命中的就滚过去。
                // 页面顶部的说明文字里也常有 multi-select 这类词，
                // 按第一个命中会滚回顶部，等于没滚。
                // 改成找「命中关键词最多」的那个元素，它才是这一步真正的目标
                let best = null;
                let bestScore = 0;
                let bestText = '';

                const nodes = document.querySelectorAll('body *');
                for (const el of nodes) {
                    const content = (el.innerText || '').trim();
                    // 空的跳过；文字太长的多半是整块容器，也跳过
                    if (!content || content.length > 100) continue;

                    let score = 0;
                    for (const word of words) {
                        if (content.includes(word)) score += 1;
                    }
                    // 命中越多越优先；打平时取文字更短的，更精确
                    if (
                        score > bestScore ||
                        (score === bestScore && best && content.length < bestText.length)
                    ) {
                        bestScore = score;
                        best = el;
                        bestText = content;
                    }
                }

                if (!best || bestScore === 0) return '';
                best.scrollIntoView({ block: 'center' });
                return bestText.slice(0, 60);
            }""",
            text,
        )
    except Exception:
        return ""

    # 滚动后等一下，让页面稳定下来再截图
    if matched:
        await page.wait_for_timeout(300)
    return matched or ""


# 跳转后新文档有一段纯白期，样式和首屏内容都还没画出来。
# 百度安全验证页从点击到画出滑块约 6 秒，等得太短只会截到白图
VISUAL_READY_TIMEOUT_MS = 6000

# 判断首屏到底画出来没有。
# 光看文字不够：验证码滑块是 canvas 画的，DOM 里文字早就有了画面还是白的
VISUAL_READY_JS = """() => {
    const body = document.body;
    if (!body) return false;

    const text = (body.innerText || '').trim();
    const canvases = Array.from(document.querySelectorAll('canvas'))
        .filter(c => c.width > 100 && c.height > 100);

    // 文字很少又有大 canvas，说明主要内容靠绘制呈现，
    // 得等到 canvas 上确实有像素了才算画好
    if (canvases.length && text.length < 200) {
        let drawn = 0;
        for (const c of canvases) {
            try {
                const ctx = c.getContext('2d');
                const data = ctx.getImageData(0, 0, c.width, c.height).data;
                for (let i = 3; i < data.length; i += 4 * 37) {
                    if (data[i] !== 0) { drawn += 1; break; }
                }
            } catch (e) {
                // 跨域污染读不了像素，只能当作已经画过
                return true;
            }
        }
        // 有一个画布出内容就够截图了，剩下的可能是隐藏的草稿层
        return drawn > 0;
    }

    if (text) return true;
    const img = Array.from(document.images).some(i => i.complete && i.naturalWidth > 0);
    return img || !!body.querySelector('canvas, svg, video');
}"""


async def wait_until_painted(page, timeout_ms=VISUAL_READY_TIMEOUT_MS):
    """等首屏画出来，返回是否等到了内容。

    纯白页面既可能是「正在跳转」，也可能是「验证码图还没画」。
    这两种截下来都是白图，对报告没有任何证明力，所以要等到有内容为止。

    同一份文档只检查一次：innerText 在百度这种大页面上要 1.5 秒，
    每次截图都算一遍会明显拖慢步骤。页面一跳转就重新检查。
    """
    state = getattr(page, "_visual_state", None)
    deadline = time.monotonic() + timeout_ms / 1000

    # 刚点完链接时导航可能还没提交，此时旧页面还挂着，直接判断会误以为画好了。
    # 先等这次导航落地，再去看新文档
    while state is not None and state["nav_request"] is not None:
        if time.monotonic() >= deadline:
            break
        await asyncio.sleep(0.1)

    if state is not None and state["ready"]:
        return True

    try:
        await page.wait_for_load_state("domcontentloaded", timeout=timeout_ms)
    except Exception:
        pass

    while True:
        try:
            painted = await page.evaluate(VISUAL_READY_JS)
        except Exception:
            # 跳转瞬间上下文可能已经没了，等下一轮再看
            painted = False

        if painted:
            # 内容进 DOM 不等于已经绘制到屏幕上，等两帧再截
            try:
                await page.evaluate(
                    "() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => r(true))))"
                )
            except Exception:
                pass
            if state is not None:
                state["ready"] = True
            return True
        if time.monotonic() >= deadline:
            return False
        await asyncio.sleep(0.2)


def track_visual_state(page):
    """跟踪主框架导航和「首屏已画好」状态。

    导航请求一发出就把「已画好」清掉，这样点击后不会再拿旧页面的状态
    去截图；导航提交后再重新判断新页面画没画出来。
    """
    state = {"ready": False, "nav_request": None}
    page._visual_state = state

    def _on_request(request):
        try:
            if request.is_navigation_request() and request.frame == page.main_frame:
                state["nav_request"] = request
                state["ready"] = False
        except Exception:
            pass

    def _on_request_done(request):
        # 导航请求结束却没提交（下载、被取消），不能一直等下去
        if request is state["nav_request"]:
            state["nav_request"] = None

    def _on_navigated(frame):
        if frame == page.main_frame:
            state["nav_request"] = None
            state["ready"] = False

    page.on("request", _on_request)
    page.on("requestfinished", _on_request_done)
    page.on("requestfailed", _on_request_done)
    page.on("framenavigated", _on_navigated)


# 白屏截图的 PNG 通常只有几 KB，正常页面会大得多。
# 按像素面积算一个下限，低于它就认为还没画出来，等一会儿重拍
BLANK_BYTES_PER_PIXEL = 0.015


def _blank_size_limit(page):
    size = page.viewport_size or {"width": 1440, "height": 900}
    return max(3000, int(size["width"] * size["height"] * BLANK_BYTES_PER_PIXEL))


async def _capture(page):
    """截一张图，返回 PNG 字节。跳转中截图会卡住，所以明确给超时。"""
    try:
        return await page.screenshot(full_page=False, timeout=10000)
    except PlaywrightError:
        # 截图中途页面又跳了（Playwright 会卡在等导航完成）。
        # 等新页面画好后补拍一张，总比留个空白或者让整步报错强
        await wait_until_painted(page, 3000)
        return await page.screenshot(full_page=False, timeout=10000)


async def take_screenshot(page, path, ready_timeout_ms=VISUAL_READY_TIMEOUT_MS):
    """截当前可见区域，存到 path。

    只截可见区域不截整页，因为模型要判断的是「用户此刻看到什么」，
    整页长图缩放后字会小到看不清。
    """
    await wait_until_painted(page, ready_timeout_ms)
    data = await _capture(page)

    # 有些页面 DOM 里文字已经齐了，画布/图片却还在后面加载。
    # 这种截出来是一张几乎空白的图，拿去当证据没有意义，补拍几次
    limit = _blank_size_limit(page)
    for _ in range(2):
        if len(data) >= limit:
            break
        await asyncio.sleep(0.6)
        try:
            data = await _capture(page)
        except PlaywrightError:
            break

    Path(path).write_bytes(data)


def find_new_pages(context, pages_before):
    """找出动作执行后新冒出来的页面。

    pages_before 是动作执行前记下的页面集合。
    用页面对象本身对比，不用数量对比，因为之前可能关过页面，光看数量会数错。
    """
    new_pages = []
    for opened_page in context.pages:
        if opened_page not in pages_before:
            new_pages.append(opened_page)
    return new_pages


async def prepare_new_page(new_page, shot_path, timeout=5000):
    """等新页面加载稳定，截一张图，返回它的地址、标题和截图路径。

    新标签页刚打开时也是白屏，不等就直接截会得到一张白图，
    断言拿到白图等于没有证据，所以这里要等到它的文字不再变化为止。
    """
    track_visual_state(new_page)

    # 第一步：等页面结构出来。等不到也继续往下走，能截多少截多少
    try:
        await new_page.wait_for_load_state("domcontentloaded", timeout=timeout)
    except Exception:
        pass

    # 第二步：等文字稳定。连续两次读到的文字一样，就认为渲染完了
    last_text = None
    for _ in range(10):  # 最多等 10 次，每次 300 毫秒，合计约 3 秒
        try:
            current_text = await new_page.evaluate(
                "() => (document.body.innerText || '').slice(0, 500)"
            )
        except Exception:
            # 页面可能已经关掉了，读不到就当空
            current_text = ""
        if current_text and current_text == last_text:
            break
        last_text = current_text
        await new_page.wait_for_timeout(300)

    # 第三步：记地址和标题，能记到多少算多少
    url = new_page.url
    try:
        title = await new_page.title()
    except Exception:
        title = ""

    # 第四步：截图。截不到就把路径留空，报告里会跳过这张图
    shot_ok = True
    try:
        await take_screenshot(new_page, shot_path, ready_timeout_ms=3000)
    except Exception:
        shot_ok = False

    return {
        "url": url,
        "title": title,
        "shot": str(shot_path) if shot_ok else "",
    }


# 点击链接、提交表单会触发跳转，跳转过程中旧的执行上下文会被销毁。
# 这时去读页面就会撞上这些错误，等新文档起来后重读即可
NAVIGATION_ERRORS = (
    "Execution context was destroyed",
    "Cannot find context with specified id",
    "Frame was detached",
)


async def read_page(page, max_elements, max_text):
    """读当前页面，返回 (页面摘要, 可操作句柄, 可监控数值句柄)。

    跳转/刷新时旧上下文可能刚好被销毁，抓到这类错误就等页面稳定后重读，
    不要把「点了链接正在跳转」当成任务失败。
    """
    last_error = None
    for attempt in range(3):
        try:
            return await _read_page_once(page, max_elements, max_text)
        except PlaywrightError as exc:
            if not any(marker in str(exc) for marker in NAVIGATION_ERRORS):
                raise
            last_error = exc
            await _wait_for_dom(page)
            await asyncio.sleep(0.2 * (attempt + 1))
    raise last_error


async def _wait_for_dom(page):
    """跳转后等新文档可用。超时也没关系，重读时还会再看一次。"""
    try:
        await page.wait_for_load_state("domcontentloaded", timeout=5000)
    except Exception:
        pass


async def _read_page_once(page, max_elements, max_text):
    """读一次页面。跳转期间的异常由外层 read_page 负责重试。

    摘要里的元素编号从 1 开始，编号减 1 就是句柄列表的下标。
    模型只需要回答「点几号」，代码再用句柄去点真实元素，
    这样就不需要模型算坐标，也不会受屏幕分辨率影响。
    """
    # 先按选择器把所有候选元素抓出来，再逐个过滤掉看不见的
    candidates = await page.query_selector_all(INTERACTIVE_SELECTOR)

    # 页面上常有几十个导航/页脚链接，如果按 DOM 顺序取前 60 个，
    # 真正要操作的表单控件会被挤掉。排序规则：
    #   1. 视口内的优先
    #   2. 同一区域内，按钮/输入框/下拉框优先于普通链接
    #   3. 同优先级保持 DOM 顺序
    # 链接仍然保留在后面，需要点击导航时也能找到。
    #
    # 排序直接对上面拿到的句柄做，不在页面里重新 querySelectorAll：
    # 百度首页这类动态页面会一边读一边加元素，两次查询的数量对不上，
    # 排序结果里的下标就会越界（IndexError: list index out of range）
    try:
        order = await page.evaluate(
            """els => {
                const vw = window.innerWidth;
                const vh = window.innerHeight;
                const ranked = [];
                els.forEach((el, index) => {
                    if (!el) return;
                    const rect = el.getBoundingClientRect();
                    const inView =
                        rect.width > 0 &&
                        rect.height > 0 &&
                        rect.bottom > 0 &&
                        rect.right > 0 &&
                        rect.top < vh &&
                        rect.left < vw;
                    const tag = el.tagName.toLowerCase();
                    const isFormControl =
                        tag === 'button' ||
                        tag === 'input' ||
                        tag === 'select' ||
                        tag === 'textarea' ||
                        el.getAttribute('role') === 'button' ||
                        el.isContentEditable;
                    const priority =
                        (inView ? 0 : 2) + (isFormControl ? 0 : 1);
                    ranked.push({index, priority});
                });
                ranked.sort((a, b) => a.priority - b.priority || a.index - b.index);
                return ranked.map(item => item.index);
            }""",
            candidates,
        )
    except Exception:
        order = list(range(len(candidates)))

    handles = []  # 真正可用的元素句柄，顺序和 elements 一一对应
    elements = []  # 给模型看的元素清单

    for candidate_index in order:
        if len(handles) >= max_elements:
            break
        # 兜底：句柄数量在读取期间可能变少（元素被删或者页面重渲染）
        if not 0 <= candidate_index < len(candidates):
            continue
        handle = candidates[candidate_index]
        try:
            if not await handle.is_visible():
                continue
            # 一次把需要的属性都取回来，比一个属性一次调用快很多
            info = await handle.evaluate(
                """el => {
                    const tag = el.tagName.toLowerCase();
                    const isSelect = tag === 'select';
                    return {
                        tag: tag,
                        // 下拉框的 innerText 会把所有选项连成一长串，
                        // 所以只显示当前选中的那一项
                        text: isSelect
                            ? (el.selectedOptions[0] ? el.selectedOptions[0].text.trim() : '')
                            : (el.innerText || el.value || '').trim().slice(0, 40),
                        placeholder: el.getAttribute('placeholder')
                            || el.getAttribute('data-placeholder')
                            || el.getAttribute('aria-placeholder')
                            || '',
                        aria: el.getAttribute('aria-label') || el.title || '',
                        icon: (() => {
                            const svg = el.querySelector('svg');
                            if (!svg) return '';
                            const classes = Array.from(svg.classList || []);
                            const lucide = classes.find((item) =>
                                item.startsWith('lucide-') && item !== 'lucide'
                            );
                            if (lucide) return lucide.slice(7);
                            const dataIcon = svg.getAttribute('data-lucide');
                            if (dataIcon) return dataIcon;
                            // 没有 lucide class 时，用常见的 path 形状兜底
                            const paths = Array.from(svg.querySelectorAll('path'))
                                .map((node) => node.getAttribute('d') || '')
                                .join(' ');
                            if (paths.includes('M12 5v14') && paths.includes('M5 12h14')) {
                                return 'plus';
                            }
                            if (paths.trim() === 'M5 12h14') return 'minus';
                            if (paths.includes('M3 6h18')) return 'trash2';
                            return '';
                        })(),
                        type: el.getAttribute('type') || '',
                        role: el.getAttribute('role') || '',
                        editable: el.getAttribute('contenteditable') || '',
                        // 下拉框要把所有选项列出来，否则模型不知道该选哪个
                        options: isSelect
                            ? Array.from(el.options).slice(0, 30).map(o => ({
                                text: (o.text || '').trim(),
                                value: o.value || ''
                            }))
                            : []
                    };
                }"""
            )
        except Exception:
            # 读取过程中元素被页面移除了，跳过它继续看下一个
            continue

        handles.append(handle)
        elements.append(
            {
                "id": len(handles),  # 编号从 1 开始
                "tag": info["tag"],
                "text": info["text"],
                "placeholder": info["placeholder"],
                "aria": info["aria"],
                "icon": info["icon"],
                "type": info["type"],
                # role 和 editable 用来识别输入框。
                # 现在很多网站的输入框是 contenteditable 的 div，身上没有任何文字，
                # 不标注出来的话模型根本认不出这是能输入的地方
                "role": info["role"],
                "editable": info["editable"],
                # 下拉框的选项清单，普通元素这里是空列表
                "options": info["options"],
            }
        )

    # 进度条、倒计时这类元素通常不可点击，但模型要看到当前值。
    # 单独收集一份，给 click_when 做代码级轮询
    value_handles = []
    values = []
    for handle in await page.query_selector_all(VALUE_SELECTOR):
        if len(values) >= 10:
            break
        try:
            if not await handle.is_visible():
                continue
            info = await handle.evaluate(
                """el => ({
                    tag: el.tagName.toLowerCase(),
                    text: (el.innerText || '').trim().slice(0, 30),
                    now: el.getAttribute('aria-valuenow') || el.value || '',
                    role: el.getAttribute('role') || ''
                })"""
            )
        except Exception:
            continue

        value_handles.append(handle)
        values.append(
            {
                "id": len(values) + 1,
                "tag": info["tag"],
                "text": info["text"],
                "now": str(info["now"]),
                "role": info["role"],
            }
        )

    # 页面可见文字，只取前 max_text 个字，避免把长页面整段塞给模型。
    # 跳转刚开始时 body 可能还不存在，这里要防一手
    body_text = await page.evaluate(
        "limit => ((document.body && document.body.innerText) || '').slice(0, limit)",
        max_text,
    )

    # 验证码经常在 iframe 里，body.innerText 读不到。
    # 额外收集跨域 iframe 的可见文字和 URL，供环境阻断规则判断。
    frame_texts = []
    frame_urls = []
    try:
        frames = page.frames[1:11]
    except Exception:
        frames = []
    for frame in frames:
        try:
            frame_url = frame.url
        except Exception:
            frame_url = ""
        if frame_url:
            frame_urls.append(frame_url)
        try:
            frame_text = await asyncio.wait_for(
                frame.evaluate(
                    "() => document.body ? (document.body.innerText || '') : ''"
                ),
                timeout=1.0,
            )
        except Exception:
            frame_text = ""
        if frame_text and frame_text.strip():
            frame_texts.append(frame_text[:800])

    summary = {
        "url": page.url,
        "title": await page.title(),
        "text": body_text,
        "frame_text": "\n".join(frame_texts),
        "frame_urls": frame_urls,
        "elements": elements,
        "values": values,
    }
    return summary, handles, value_handles


async def do_action(page, action, handles, value_handles=None, deadline=None):
    """执行模型给的一个动作，返回 (是否执行成功, 给报告看的一句话说明)。

    deadline 是本步骤的 monotonic 截止时间；动作内部的等待会被扣到剩余预算里，
    防止模型给出一个超长的 wait/click_when 把 worker 占死。
    这里用提前返回，每种动作独立处理，不做抽象。
    """
    value_handles = value_handles or []
    kind = str(action.get("action") or "").strip()

    if kind == "click":
        index = _to_int(action.get("target"))
        if index < 1 or index > len(handles):
            return False, f"要点击的元素编号 {index} 不存在"
        try:
            await handles[index - 1].click(timeout=5000)
            return True, f"点击 [{index}]"
        except Exception as exc:
            # 自定义组件常见：子元素看起来是按钮，但实际点击处理器在父层，
            # Playwright 的常规点击会一直等「不被遮挡」并超时。
            # 只在明确是 pointer interception 时强制点一次，并在报告里注明
            if "intercepts pointer events" in str(exc):
                try:
                    await handles[index - 1].click(timeout=3000, force=True)
                    return True, f"点击 [{index}]（元素被父层遮挡，已强制点击）"
                except Exception as force_exc:
                    return False, f"点击 [{index}] 失败（强制点击也失败）：{force_exc}"
            # 点击已经发出去了，只是 Playwright 在等跳转完成时超时。
            # 页面其实已经跳走，这种不能算点击失败，否则报告和模型都会被误导
            message = str(exc)
            if "click action done" in message and "navigations to finish" in message:
                return True, f"点击 [{index}]（已触发，页面正在跳转）"
            return False, f"点击 [{index}] 失败：{exc}"

    if kind == "click_text":
        text = str(action.get("text") or "").strip()
        if not text:
            return False, "click_text 需要提供 text"

        # 纯图标按钮没有文字，模型可能仍按“+”去点。这里对常见符号做图标兜底，
        # 避免 click_text 在 SVG 按钮上永远找不到文字。
        symbol_icons = {
            "+": "plus",
            "＋": "plus",
            "-": "minus",
            "−": "minus",
            "×": "x",
            "✕": "x",
        }
        icon = symbol_icons.get(text)
        if icon:
            icon_button = page.locator(
                f'button:has(svg.lucide-{icon}), [role="button"]:has(svg.lucide-{icon})'
            )
            try:
                if await icon_button.count() > 0:
                    await icon_button.first.click(timeout=5000)
                    return True, f"点击图标「{text}」"
                icon_svg = page.locator(f"svg.lucide-{icon}")
                if await icon_svg.count() > 0:
                    await icon_svg.first.click(timeout=5000)
                    return True, f"点击图标「{text}」"
            except Exception as exc:
                return False, f"点击图标「{text}」失败：{exc}"

        try:
            locator = page.get_by_text(text, exact=True)
            if await locator.count() == 0:
                return False, f"页面上没有找到文字「{text}」"
            await locator.first.click(timeout=5000)
            return True, f"点击文字「{text}」"
        except Exception as exc:
            return False, f"点击文字「{text}」失败：{exc}"

    if kind == "click_when":
        target = _to_int(action.get("target"))
        watch = _to_int(action.get("watch"))
        if target < 1 or target > len(handles):
            return False, f"要点击的元素编号 {target} 不存在"
        if watch < 1 or watch > len(value_handles):
            return False, f"要监控的数值元素编号 {watch} 不存在"

        operator = str(action.get("operator") or ">=").strip()
        threshold = _first_number(action.get("value"))
        if threshold is None:
            return False, f"click_when 的阈值不是数字：{action.get('value')!r}"

        timeout_ms = _bounded_ms(
            action.get("timeout_ms"),
            15000,
            config.MAX_CLICK_WHEN_MS,
            _remaining_ms(deadline),
        )
        if not timeout_ms:
            return False, "这一步的时间预算已经用完，未执行 click_when"
        end_at = time.monotonic() + timeout_ms / 1000
        last_value = None

        # 关键：轮询在代码里做，不截图、不问模型。
        # 每 30ms 读一次 DOM，到阈值立刻点，避开截图和模型往返的几秒延迟
        while time.monotonic() < end_at:
            try:
                raw = await value_handles[watch - 1].evaluate(
                    "el => el.getAttribute('aria-valuenow') || el.value || el.innerText || ''"
                )
            except Exception:
                raw = ""

            current = _first_number(raw)
            if current is not None:
                last_value = current
                if _compare(current, operator, threshold):
                    try:
                        await handles[target - 1].click(timeout=5000)
                    except Exception as exc:
                        return False, f"数值到 {current} 但点击 [{target}] 失败：{exc}"
                    return True, f"监控到数值 {current}，立即点击 [{target}]"

            await asyncio.sleep(0.03)

        return False, (
            f"等待数值 {operator} {threshold} 超时"
            f"（最后看到 {last_value}），未点击 [{target}]"
        )

    if kind == "type":
        index = _to_int(action.get("target"))
        if index < 1 or index > len(handles):
            return False, f"要输入的元素编号 {index} 不存在"

        # 先确认这个元素真的能输入。下拉框用 fill 会抛出一串看不懂的原始错误，
        # 直接告诉模型该改用 select，它能少走好几轮弯路
        try:
            tag = await handles[index - 1].evaluate("el => el.tagName.toLowerCase()")
        except Exception:
            tag = ""
        if tag == "select":
            return False, f"[{index}] 是下拉框，不能用输入的方式操作，请改用 select 动作"

        content = str(action.get("text") or "")
        try:
            # 用 fill 而不是逐字敲，先清空再填，速度快也不会漏字
            await handles[index - 1].fill(content, timeout=5000)
            return True, f"在 [{index}] 输入「{content}」"
        except Exception as exc:
            return False, f"在 [{index}] 输入失败：{exc}"

    if kind == "select":
        index = _to_int(action.get("target"))
        if index < 1 or index > len(handles):
            return False, f"要选择的下拉框编号 {index} 不存在"

        label = str(action.get("text") or "").strip()
        value = str(action.get("value") or "").strip()

        if not label and not value:
            return False, "select 动作需要提供 text（选项文字）或 value（选项值）"

        try:
            if label:
                chosen = await _select_by_label(handles[index - 1], label)
                if chosen:
                    return True, f"在下拉框 [{index}] 选择了「{label}」"
                return False, f"下拉框 [{index}] 里没有找到文字为「{label}」的选项"

            await handles[index - 1].select_option(value=value, timeout=5000)
            return True, f"在下拉框 [{index}] 选择了 value 为「{value}」的选项"
        except Exception as exc:
            return False, f"在下拉框 [{index}] 选择失败：{exc}"

    if kind == "drag":
        index = _to_int(action.get("target"))
        if index < 1 or index > len(handles):
            return False, f"要拖动的元素编号 {index} 不存在"

        offset_x = _first_number(action.get("offset_x")) or 0.0
        offset_y = _first_number(action.get("offset_y")) or 0.0
        if offset_x == 0 and offset_y == 0:
            return False, "drag 动作需要提供非零的 offset_x 或 offset_y"

        duration_ms = _to_int(action.get("duration_ms")) or 900
        try:
            await _human_drag(
                page, handles[index - 1], offset_x, offset_y, duration_ms
            )
            return True, (
                f"拖动 [{index}] 位移 ({offset_x:g}, {offset_y:g})，"
                "模拟人工按下、移动、松开"
            )
        except Exception as exc:
            return False, f"拖动 [{index}] 失败：{exc}"

    if kind == "scroll_to":
        index = _to_int(action.get("target"))
        if index < 1 or index > len(handles):
            return False, f"要滚动到的元素编号 {index} 不存在"
        try:
            # 只滚动，不点击。用于「找到/显示某个元素」的步骤，
            # 避免像 click 那样把定位和触发点击合成一步
            await handles[index - 1].scroll_into_view_if_needed(timeout=5000)
            return True, f"把 [{index}] 滚动到可视区域（未点击）"
        except Exception as exc:
            return False, f"把 [{index}] 滚动到可视区域失败：{exc}"

    if kind == "hover":
        index = _to_int(action.get("target"))
        if index < 1 or index > len(handles):
            return False, f"要悬停的元素编号 {index} 不存在"
        try:
            # 先滚到元素可见，再拿它的中心坐标，最后把鼠标移过去。
            # 这里不用 element.hover()，因为有些页面在鼠标移上去的瞬间
            # 就把元素整个替换掉，元素引用会失效，直接报「not attached to the DOM」。
            # 用坐标移动就没这个问题：鼠标位置没变，替换后的新元素照样收到悬停事件
            await handles[index - 1].scroll_into_view_if_needed(timeout=5000)
            box = await handles[index - 1].bounding_box()
            if not box:
                return False, f"元素 [{index}] 没有可悬停的区域"
            center_x = box["x"] + box["width"] / 2
            center_y = box["y"] + box["height"] / 2
            await page.mouse.move(center_x, center_y)
            return True, f"把鼠标移到 [{index}] 上"
        except Exception as exc:
            return False, f"在 [{index}] 上悬停失败：{exc}"

    if kind == "press":
        key = str(action.get("key") or "Enter")
        try:
            await page.keyboard.press(key)
            return True, f"按键 {key}"
        except Exception as exc:
            return False, f"按键 {key} 失败：{exc}"

    if kind == "scroll":
        amount = _to_int(action.get("amount")) or 500
        direction = str(action.get("direction") or "down")
        if direction == "up":
            amount = -amount
        try:
            await page.mouse.wheel(0, amount)
            return True, f"向{direction}滚动 {abs(amount)} 像素"
        except Exception as exc:
            return False, f"滚动失败：{exc}"

    if kind == "wait":
        milliseconds = _bounded_ms(
            action.get("ms"),
            1000,
            config.MAX_ACTION_WAIT_MS,
            _remaining_ms(deadline),
        )
        if not milliseconds:
            return False, "这一步的时间预算已经用完，未执行 wait"
        await page.wait_for_timeout(milliseconds)
        return True, f"等待 {milliseconds} 毫秒"

    return False, f"不认识的动作：{kind}"


async def _human_drag(page, handle, offset_x, offset_y, duration_ms):
    """按住元素拖动一段距离，按人工操作的节奏分步移动。

    不追求机械式的匀速：按下后停顿、前段快后段慢（ease-out）、
    每步之间随机等待、松手前再停一下。这样滑块/拖放组件收到的
    是一串带时间间隔的 mousemove，而不是瞬间跳变。
    """
    await handle.scroll_into_view_if_needed(timeout=5000)
    box = await handle.bounding_box()
    if not box:
        raise RuntimeError("元素没有可拖动区域")

    start_x = box["x"] + box["width"] / 2
    start_y = box["y"] + box["height"] / 2

    duration = max(0.25, min(duration_ms / 1000.0, 5.0))
    distance = max(abs(offset_x), abs(offset_y), 1)
    steps = max(10, min(50, int(distance / 6) + 8))
    step_delay = duration / steps

    await page.mouse.move(start_x, start_y)
    await asyncio.sleep(random.uniform(0.08, 0.16))

    pressed = False
    try:
        await page.mouse.down()
        pressed = True
        # 按下后短暂停顿，模拟人手稳定一下再移动
        await asyncio.sleep(random.uniform(0.10, 0.22))

        for step in range(1, steps + 1):
            t = step / steps
            eased = 1 - (1 - t) ** 3  # 起手快、接近目标时变慢
            remaining = 1 - t
            x = start_x + offset_x * eased + random.uniform(-0.7, 0.7) * remaining
            y = start_y + offset_y * eased + random.uniform(-1.0, 1.0) * remaining
            await page.mouse.move(x, y)
            await asyncio.sleep(max(0.008, step_delay * random.uniform(0.65, 1.35)))

        # 松手前对齐到精确落点并停顿，避免最后一帧抖动导致落点偏移
        await page.mouse.move(start_x + offset_x, start_y + offset_y)
        await asyncio.sleep(random.uniform(0.10, 0.20))
    finally:
        if pressed:
            try:
                await page.mouse.up()
            except Exception:
                pass


async def _select_by_label(handle, label):
    """按下拉项的文字选择，选不中时容忍空格差异再试一次。

    有些页面的选项文字里用的是不间断空格（\\u00a0），
    模型给的是普通空格，直接按 label 匹配会失败。
    所以精确匹配失败后，把两种空格都当普通空格再比一遍。
    """
    try:
        await handle.select_option(label=label, timeout=5000)
        return True
    except Exception:
        # 精确匹配失败，往下走宽松匹配
        pass

    try:
        options = await handle.evaluate(
            """el => Array.from(el.options).map((o, i) => ({
                index: i,
                text: o.text || ''
            }))"""
        )
    except Exception:
        return False

    target = label.replace("\u00a0", " ").strip()
    for option in options:
        if option["text"].replace("\u00a0", " ").strip() == target:
            try:
                await handle.select_option(index=option["index"], timeout=5000)
                return True
            except Exception:
                return False

    return False


def _first_number(value):
    """从 "75%"、"75 / 100" 这类文本里取第一个数字。"""
    match = re.search(r"-?\d+(?:\.\d+)?", str(value or ""))
    return float(match.group()) if match else None


def _compare(actual, operator, threshold):
    """按模型给的操作符比较数值。"""
    if operator == ">=":
        return actual >= threshold
    if operator == "<=":
        return actual <= threshold
    if operator == "==":
        return actual == threshold
    if operator == ">":
        return actual > threshold
    if operator == "<":
        return actual < threshold
    return False


def _remaining_ms(deadline):
    """距离步骤截止时间还剩多少毫秒；没有 deadline 时返回 None。"""
    if deadline is None:
        return None
    return max(0, int((deadline - time.monotonic()) * 1000))


def _bounded_ms(value, default, cap, remaining=None):
    """把模型给的毫秒数收进 [0, cap]，再按步骤剩余预算截断。

    模型偶尔会返回 0、负数、字符串或特别大的值，统一在这里兜住。
    """
    try:
        milliseconds = int(value)
    except (TypeError, ValueError):
        milliseconds = default
    if milliseconds <= 0:
        milliseconds = default
    milliseconds = min(milliseconds, cap)
    if remaining is not None:
        milliseconds = min(milliseconds, max(0, int(remaining)))
    return milliseconds


def _to_int(value):
    """把模型给的数字转成整数，转不了就当 0。

    模型有时候会把数字写成字符串，所以这里统一兜一下。
    """
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0
