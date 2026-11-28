"""跑一个步骤。

流程是：截开始图 → 循环（读页面 → 模型出动作 → 执行动作）→ 截结束图。
循环过程中用三道闸门防止卡死，命中任意一道就判定这一步被阻断了。
"""

import time

from app import browser, config, llm


def _check_blocked_by_rule(summary, skip_captcha=False):
    """用固定规则检查页面是不是出了异常。

    规则判断比让模型判断更稳，也更省钱，所以放在每轮开头先跑一遍。
    返回阻断原因，没异常就返回空字符串。
    """
    # 人机验证/滑块验证页面：继续点、等、猜都没有意义，
    # 直接标成环境阻断，省掉 8 轮动作和 120 秒超时。
    # 这个检查和 ENABLE_KEYWORD_CHECK 独立，避免关掉普通错误词检查时
    # 把验证码识别也一起关掉
    if config.ENABLE_CAPTCHA_CHECK and not skip_captcha:
        title = summary.get("title") or ""
        for word in config.CAPTCHA_TITLE_KEYWORDS:
            if word.lower() in title.lower():
                return (
                    f"目标站点要求人机验证（标题命中「{word}」），"
                    "当前执行器不自动破解验证码，请人工完成或改用测试环境"
                )

        captcha_text = summary.get("text") or ""
        for word in config.CAPTCHA_KEYWORDS:
            if word in captcha_text:
                return (
                    f"目标站点要求人机验证（页面命中「{word}」），"
                    "当前执行器不自动破解验证码，请人工完成或改用测试环境"
                )

    if not config.ENABLE_KEYWORD_CHECK:
        return ""

    url = summary["url"].lower()
    for word in config.LOGIN_URL_KEYWORDS:
        if word in url:
            return f"页面跳转到了登录地址：{summary['url']}"

    page_text = summary.get("text") or ""
    for word in config.ERROR_KEYWORDS:
        if word in page_text:
            return f"页面上出现异常提示文字：{word}"

    return ""


async def run_step(page, step, step_dir, human_wait=None, skip_captcha=False):
    """执行一个步骤，返回这一步的完整结果。

    结果里既有截图路径，也有每一步动作的记录，还有阻断原因，
    报告直接拿这个结果渲染，不需要再回头查别的东西。

    human_wait 是可选异步回调：遇到验证码时调用它，等待人工处理。
    返回 True 表示继续，False 表示超时/放弃。
    skip_captcha 用于同一次运行里已经人工处理过验证码后，后续步骤不再重复暂停。
    """
    step_dir.mkdir(parents=True, exist_ok=True)

    # 告诉弹窗监听器这一步在做什么。
    # 它靠步骤描述里的关键词判断弹窗该点确定还是取消，
    # 比如描述里写了「取消」，弹窗就点取消而不是无脑点确定
    page.current_step_desc = step.desc

    # 先把页面滚到跟这一步相关的位置再截图。
    # 页面长的时候不滚动的话，截图只能拍到顶部，
    # 要操作的东西在下面根本看不见，断言也就没有视觉证据
    await browser.scroll_to_keyword(page, step.desc)

    # 步骤开始前先留一张图，后面断言要拿它和结束图对比
    before_path = step_dir / "before.png"
    await browser.take_screenshot(page, before_path)

    started_at = time.time()
    actions = []  # 给报告看的动作记录
    history_lines = []  # 给模型看的动作历史
    blocked_reason = ""
    finished = False
    # 人工完成验证码后，本步骤后续轮次不再重复触发验证码阻断，
    # 让模型继续完成真正要做的操作。skip_captcha 表示同一次运行里
    # 前面的步骤已经人工处理过验证码，后续步骤也不应再次暂停
    captcha_waived = skip_captcha

    # 弹窗日志在整个步骤里累计，不再每轮清空。
    # confirm 点确定后可能隔 1 秒才弹 alert，清空会把它吞掉
    dialog_start = len(page.dialog_log)

    # 用来判断是不是卡住了：连续几轮动作一样、页面也没变，就是在原地打转
    last_action_key = None
    last_page_text = None
    same_rounds = 0

    for round_no in range(1, config.MAX_ACTION_ROUNDS + 1):
        # 第一道闸门：单步骤总时长
        if time.time() - started_at > config.MAX_STEP_SECONDS:
            blocked_reason = f"这一步超过 {config.MAX_STEP_SECONDS} 秒还没做完"
            break

        summary, handles, value_handles = await browser.read_page(
            page, config.MAX_ELEMENTS, config.MAX_PAGE_TEXT
        )

        # 页面自己报了错或者跳去登录页，不用再让模型试了。
        # 验证码被人工处理过之后，本步骤跳过验证码检测
        rule_block = _check_blocked_by_rule(
            summary, skip_captcha=captcha_waived
        )
        if rule_block:
            if human_wait and rule_block.startswith("目标站点要求人机验证"):
                wait_started = time.time()
                try:
                    resumed = await human_wait(rule_block)
                except Exception as exc:
                    blocked_reason = f"等待人工处理验证码失败：{exc}"
                    break
                finally:
                    # 人工等待时间不应计入单步骤 120 秒上限
                    started_at += time.time() - wait_started

                if resumed:
                    captcha_waived = True
                    continue

                blocked_reason = "等待人工完成验证码超时，已放弃这一步"
                break

            blocked_reason = rule_block
            break

        # 每轮动作前的截图，全存下来，报告里默认只展示首尾，中间可以展开看
        round_shot = step_dir / f"round_{round_no}.png"
        await browser.take_screenshot(page, round_shot)

        try:
            action = await llm.decide_action(
                step_desc=step.desc,
                expect=step.expect,
                summary=summary,
                shot_path=round_shot,
                history="\n".join(history_lines),
                round_no=round_no,
                max_rounds=config.MAX_ACTION_ROUNDS,
            )
        except Exception as exc:
            # 模型调不通（网络断了之类），只结束这一步，不让整个任务挂掉。
            # 后面的步骤还能接着跑，不至于一轮测试全废
            blocked_reason = f"调用模型失败：{exc}"
            break

        kind = str(action.get("action") or "").strip()

        # 模型说这步做完了，正常结束
        if kind == "done":
            actions.append(
                {
                    "round": round_no,
                    "action": "done",
                    "result": "模型判断这一步已完成",
                    "thought": action.get("thought", ""),
                    "ok": True,
                }
            )
            finished = True
            break

        # 执行动作前先记下当前有哪些页面。
        # 弹窗日志不再清空，用下标区分「这次动作新产生的」
        pages_before = set(page.context.pages)
        action_dialog_start = len(page.dialog_log)

        # 真正去执行这个动作
        ok, note = await browser.do_action(page, action, handles, value_handles)

        # 等页面反应一下再进入下一轮，不然截到的还是动作前的画面
        await page.wait_for_timeout(config.ACTION_WAIT_MS)

        # 收集这次动作触发的原生弹窗。
        # 弹窗截图拍不到，不主动记下来模型就会以为点击没生效
        dialogs = page.dialog_log[action_dialog_start:]

        # 链式弹窗：confirm 点确定后可能延迟约 1 秒才弹 alert。
        # 发现这次动作有弹窗，就多等一会儿再收一次
        if dialogs:
            await page.wait_for_timeout(config.DIALOG_CHAIN_WAIT_MS)
            dialogs = page.dialog_log[action_dialog_start:]

        # 检查这次动作有没有打开新标签页。
        # 有些链接是在新标签页里打开的，原页面一点变化都没有。
        # 不把新页面记下来的话，模型会误以为点击没生效，然后反复点同一个元素
        opened_pages = []
        for fresh_page in browser.find_new_pages(page.context, pages_before)[:1]:
            page_shot = step_dir / f"newpage_{round_no}.png"
            page_info = await browser.prepare_new_page(fresh_page, page_shot)
            opened_pages.append(page_info)
            # 信息已经记下来了，把页面关掉，免得跑十几个步骤堆积一堆标签页
            try:
                await fresh_page.close()
            except Exception:
                pass

        actions.append(
            {
                "round": round_no,
                "action": kind,
                "target": action.get("target"),
                "text": action.get("text"),
                # click_when 的监控条件，报告里要能看出来它在等什么
                "watch": action.get("watch"),
                "operator": action.get("operator"),
                "value": action.get("value"),
                "timeout_ms": action.get("timeout_ms"),
                # drag 的位移参数，报告里要能看出拖了多远
                "offset_x": action.get("offset_x"),
                "offset_y": action.get("offset_y"),
                "duration_ms": action.get("duration_ms"),
                "result": note,
                "thought": action.get("thought", ""),
                "reason": action.get("reason", ""),
                "ok": ok,
                "new_pages": opened_pages,
                "dialogs": dialogs,
            }
        )

        # 把这一轮产生的额外效果写进历史，模型下一轮就知道事情已经成了，
        # 不会因为截图没变化而反复点同一个元素
        extras = []
        if opened_pages:
            extras.append(f"新标签页打开了 {opened_pages[0]['url']}")
        for dialog_info in dialogs:
            handled = dialog_info.get("handled", "点确定")
            extras.append(
                f"触发了 {dialog_info['type']} 弹窗，内容：{dialog_info['message']}"
                f"（系统已自动{handled}关闭）"
            )

        if extras:
            history_lines.append(f"第{round_no}轮：{note}，" + "，".join(extras))
        else:
            history_lines.append(f"第{round_no}轮：{note}")

        # 第二道闸门：连续做同样的动作且页面文字没变化。
        # 但如果这次打开了新页面或弹出了弹窗，说明动作确实有效，不算卡住
        action_key = (
            f"{kind}|{action.get('target')}|{action.get('text')}|{action.get('key')}"
        )
        if opened_pages or dialogs:
            same_rounds = 0
        elif action_key == last_action_key and summary["text"] == last_page_text:
            same_rounds += 1
        else:
            same_rounds = 0
        last_action_key = action_key
        last_page_text = summary["text"]

        if same_rounds >= config.STUCK_SAME_ROUNDS:
            blocked_reason = "连续多次做同样的动作，页面没有任何变化，判断卡住了"
            break

    # 第三道闸门：轮数用完了还没做完
    if not finished and not blocked_reason:
        blocked_reason = f"做了 {config.MAX_ACTION_ROUNDS} 轮动作还没完成这一步"

    # 最后再给延迟弹窗一点时间，确保链式 alert 不被截断
    if len(page.dialog_log) > dialog_start:
        await page.wait_for_timeout(config.DIALOG_CHAIN_WAIT_MS)

    # 结束图。不管正常结束还是阻断，都要留一张，断言阶段要用
    after_path = step_dir / "after.png"
    await browser.take_screenshot(page, after_path)

    # 被阻断时额外留一张，方便一眼看出这是出问题时的画面
    if blocked_reason:
        await browser.take_screenshot(page, step_dir / "blocked.png")

    after_summary, _, _ = await browser.read_page(
        page, config.MAX_ELEMENTS, config.MAX_PAGE_TEXT
    )

    # 把这一步里打开过的新页面、弹出过的弹窗汇总起来，断言和报告都要用。
    # 弹窗直接从步骤累计日志里取，能包含延迟出现的链式 alert
    all_new_pages = []
    for action_record in actions:
        for page_info in action_record.get("new_pages", []):
            all_new_pages.append(page_info)
    all_dialogs = page.dialog_log[dialog_start:]

    return {
        "desc": step.desc,
        "expect": step.expect,
        "before": str(before_path),
        "after": str(after_path),
        "blocked": bool(blocked_reason),
        "blocked_reason": blocked_reason,
        "actions": actions,
        "new_pages": all_new_pages,
        "dialogs": all_dialogs,
        "after_summary": after_summary,
        "duration": round(time.time() - started_at, 1),
    }
