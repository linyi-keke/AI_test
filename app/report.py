"""生成 HTML 报告。

报告是单个 html 文件，截图用相对路径引用，
所以整个 runs/<任务号>/ 目录可以直接打包发给别人看。
"""

import html
import os
from datetime import datetime

# 每种状态的显示文字和配色
STATUS_STYLE = {
    "pass": ("通过", "#e8f8ee", "#0a7d32"),
    "fail": ("失败", "#fdecec", "#c62828"),
    "blocked": ("阻断", "#fff5e6", "#b26a00"),
    "skipped": ("跳过", "#f0f0f0", "#666666"),
}

# 样式单独放一个常量，避免拼 f-string 时满屏的转义大括号
CSS = """
<style>
  * { box-sizing: border-box; }
  body {
    margin: 0; padding: 24px 32px 60px;
    font-family: -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif;
    background: #f7f8fa; color: #222; line-height: 1.6;
  }
  h1 { font-size: 22px; margin: 0 0 12px; }
  .meta { color: #666; font-size: 13px; }
  .stats {
    margin: 16px 0 28px; padding: 14px 18px; background: #fff;
    border-radius: 8px; font-size: 14px; box-shadow: 0 1px 3px rgba(0,0,0,.06);
  }
  .stats b { font-size: 16px; }
  .card {
    background: #fff; border-radius: 10px; padding: 20px 22px; margin-bottom: 18px;
    box-shadow: 0 1px 3px rgba(0,0,0,.06);
  }
  .card-head { display: flex; align-items: center; gap: 10px; margin-bottom: 14px; }
  .card-head .title { font-size: 16px; font-weight: 600; flex: 1; }
  .badge { padding: 2px 10px; border-radius: 12px; font-size: 12px; font-weight: 600; }
  .label { font-size: 12px; color: #888; margin-bottom: 4px; }
  .block { margin-bottom: 16px; }
  .block:last-child { margin-bottom: 0; }
  .value { font-size: 14px; white-space: pre-wrap; word-break: break-word; }
  .reason { color: #444; font-size: 13px; background: #fafafa; padding: 10px 12px;
            border-left: 3px solid #ddd; border-radius: 4px; margin-top: 6px; }
  .reqs { margin: 8px 0 0; padding-left: 20px; font-size: 13px; }
  .reqs li { margin-bottom: 8px; }
  .evidence { color: #777; }
  .shots { display: flex; gap: 16px; flex-wrap: wrap; }
  .shots > div { flex: 1; min-width: 320px; }
  .shots img { width: 100%; border: 1px solid #e3e3e3; border-radius: 6px; display: block; }
  details { margin-top: 10px; }
  summary { cursor: pointer; font-size: 13px; color: #4a6fa5; }
  .action-row { font-size: 13px; padding: 6px 0; border-bottom: 1px dashed #eee; }
  .action-row:last-child { border-bottom: none; }
  .action-row .think { color: #888; }
  .err { color: #c62828; font-size: 13px; }
  .precondition-card {
    background: #fff; border-radius: 10px; padding: 18px 20px; margin-bottom: 18px;
    box-shadow: 0 1px 3px rgba(0,0,0,.06); border-left: 4px solid #b26a00;
  }
  .precondition-card.ok { border-left-color: #0a7d32; }
  .precondition-card.fail { border-left-color: #c62828; }
  .precondition-head { display: flex; align-items: center; gap: 10px; margin-bottom: 12px; }
  .precondition-head b { font-size: 15px; }
  .precondition-row { margin: 8px 0; font-size: 13.5px; }
  .precondition-row .k { color: #888; margin-right: 8px; }
  .precondition-evidence {
    color: #555; background: #fafafa; border-left: 3px solid #ddd;
    padding: 8px 12px; border-radius: 4px; margin-top: 6px; font-size: 13px;
  }
</style>
"""


def generate(run_dir, url, results, summary, precondition=None):
    """把这次运行的结果写成 report.html，放在 run_dir 下。"""
    cards = []
    for item in results:
        cards.append(_render_card(item, run_dir))

    precondition_html = _render_precondition(precondition)

    head = f"""
    <h1>AI 测试报告</h1>
    <div class="meta">被测地址：{html.escape(url)}</div>
    <div class="meta">执行时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</div>
    <div class="stats">
      共 <b>{summary['total']}</b> 步　
      通过 <b style="color:#0a7d32">{summary['pass']}</b>　
      失败 <b style="color:#c62828">{summary['fail']}</b>　
      阻断 <b style="color:#b26a00">{summary['blocked']}</b>　
      跳过 <b style="color:#666">{summary['skipped']}</b>
    </div>
    {precondition_html}
    """

    document = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="utf-8"><title>AI 测试报告</title>{CSS}</head>
<body>
{head}
{"".join(cards)}
</body>
</html>"""

    (run_dir / "report.html").write_text(document, encoding="utf-8")


def _render_precondition(precondition):
    """渲染前置条件检查卡片。"""
    if not precondition:
        return ""

    met = bool(precondition.get("met"))
    state_class = "ok" if met else "fail"
    label = "满足" if met else "不满足"
    color = "#0a7d32" if met else "#c62828"

    rows = []
    text = str(precondition.get("text") or "").strip()
    if text:
        rows.append(
            '<div class="precondition-row"><span class="k">前置条件</span>'
            f"{html.escape(text)}</div>"
        )

    dependency = precondition.get("dependency") or None
    if dependency:
        status_map = {
            "passed": ("通过", "#0a7d32"),
            "failed": ("未通过", "#c62828"),
            "running": ("未完成", "#b26a00"),
            "missing": ("缺失", "#c62828"),
        }
        status_label, status_color = status_map.get(
            dependency.get("status"), ("未知", "#666")
        )
        rows.append(
            '<div class="precondition-row"><span class="k">依赖用例</span>'
            f"{html.escape(str(dependency.get('case_name') or '未知用例'))}"
            f'　<b style="color:{status_color}">{status_label}</b></div>'
        )

    login_state = precondition.get("login_state") or None
    if login_state:
        login_status_map = {
            "used": ("已注入", "#0a7d32"),
            "missing": ("不可用", "#c62828"),
            "pending": ("未保存", "#b26a00"),
        }
        login_label, login_color = login_status_map.get(
            login_state.get("status"), ("不可用", "#c62828")
        )
        rows.append(
            '<div class="precondition-row"><span class="k">登录态</span>'
            f"{html.escape(str(login_state.get('name') or '未命名'))}"
            f'　<b style="color:{login_color}">{login_label}</b></div>'
        )
        if login_state.get("reason"):
            rows.append(
                '<div class="precondition-row"><span class="k">登录态原因</span>'
                f"{html.escape(str(login_state.get('reason')))}</div>"
            )

    check = precondition.get("check") or None
    if check:
        check_label = "满足" if check.get("met") else "不满足"
        check_color = "#0a7d32" if check.get("met") else "#c62828"
        rows.append(
            '<div class="precondition-row"><span class="k">页面检查</span>'
            f'<b style="color:{check_color}">{check_label}</b>'
            f"　{html.escape(str(check.get('reason') or ''))}</div>"
        )
        evidence = str(check.get("evidence") or "").strip()
        if evidence:
            rows.append(
                '<div class="precondition-evidence">证据：'
                f"{html.escape(evidence)}</div>"
            )

    blocked_reason = str(precondition.get("blocked_reason") or "").strip()
    if blocked_reason:
        rows.append(
            '<div class="precondition-row"><span class="k">处理结果</span>'
            f'<span style="color:#b26a00">{html.escape(blocked_reason)}</span></div>'
        )

    return f"""
    <div class="precondition-card {state_class}">
      <div class="precondition-head">
        <b>前置条件检查</b>
        <span style="color:{color};font-weight:600">{label}</span>
      </div>
      {"".join(rows)}
    </div>
    """


def _render_card(item, run_dir):
    """渲染一个步骤的卡片。"""
    label, background, color = STATUS_STYLE.get(item["status"], ("未知", "#eee", "#333"))
    # 结果是达成，但执行过程有异常。徽章上直接写清楚，避免「通过」和
    # 下面的「执行过程提示」看起来互相矛盾
    if item["status"] == "pass" and item.get("blocked_reason"):
        label = "通过（有提示）"

    parts = [f'<div class="card">']

    # 标题行：第几步、状态、耗时
    parts.append(
        f"""<div class="card-head">
          <span class="title">第 {item['index']} 步　{html.escape(item['desc'])}</span>
          <span class="badge" style="background:{background};color:{color}">{label}</span>
          <span class="label" style="margin:0">{item.get('duration', 0)} 秒</span>
        </div>"""
    )

    # 步骤和预期
    parts.append(
        f"""<div class="block">
          <div class="label">预期结果</div>
          <div class="value">{html.escape(item['expect'])}</div>
        </div>"""
    )

    # 实际动作。之前只放在折叠的「动作轨迹」里，输入失败/预期写错时
    # 看报告的人容易误以为动作没执行，这里直接给一行概览
    action_summary = _render_action_summary(item.get("actions") or [])
    if action_summary:
        parts.append(
            f"""<div class="block">
              <div class="label">实际动作</div>
              <div class="value">{action_summary}</div>
            </div>"""
        )

    # 前面的步骤失败过，提示这一步的结果可能受页面状态影响
    if item.get("failed_before"):
        parts.append(
            """<div class="block">
              <div class="value" style="color:#b26a00;font-size:13px">
                注意：前面的步骤有失败或阻断，这一步的页面状态可能已经被带偏，结果仅供参考
              </div>
            </div>"""
        )

    # 阻断/执行异常。
    # 注意：断言通过时 status 仍然是 pass，但 blocked_reason 可能还留着，
    # 这时不能再叫「阻断原因」，否则同一张卡片会同时出现「通过」和「阻断」。
    if item.get("blocked_reason"):
        is_pass_with_warning = item["status"] == "pass"
        if is_pass_with_warning:
            note_label = "执行过程提示"
            note = (
                '<div class="value" style="color:#8a6d3b;font-size:13px;margin-bottom:4px">'
                "结果断言已达成，但执行过程中出现过异常，建议结合动作轨迹人工复核。"
                "</div>"
            )
        else:
            note_label = "阻断原因"
            note = ""

        # 附上当时的页面地址和标题。截图可能因为跳转中途而失真，
        # 地址和标题能独立证明「人机验证/错误页」不是模型编的
        current = item.get("after_summary") or {}
        page_bits = []
        if current.get("url"):
            full_url = str(current["url"])
            shown_url = full_url if len(full_url) <= 120 else full_url[:117] + "…"
            page_bits.append(
                f'页面地址：<span title="{html.escape(full_url, quote=True)}">'
                f"{html.escape(shown_url)}</span>"
            )
        if current.get("title"):
            page_bits.append(f"页面标题：{html.escape(str(current['title']))}")
        page_line = (
            '<div class="value" style="color:#888;font-size:12px;margin-top:4px">'
            + "　".join(page_bits)
            + "</div>"
            if page_bits
            else ""
        )

        parts.append(
            f"""<div class="block">
              <div class="label">{note_label}</div>
              {note}
              <div class="value" style="color:#b26a00">{html.escape(item['blocked_reason'])}</div>
              {page_line}
            </div>"""
        )

    # 这一步触发的浏览器弹窗。弹窗属于浏览器界面，截图拍不到，单独列出来让人能看见
    if item.get("dialogs"):
        dialog_lines = []
        for dialog_info in item["dialogs"]:
            handled = html.escape(str(dialog_info.get("handled", "点确定")))
            dialog_lines.append(
                f'<div class="value">{html.escape(str(dialog_info.get("type", "")))} 类型：'
                f'{html.escape(str(dialog_info.get("message", "")))}'
                f'<span style="color:#888">（系统已自动{handled}关闭）</span></div>'
            )
        parts.append(
            f"""<div class="block">
              <div class="label">触发的浏览器弹窗</div>
              {"".join(dialog_lines)}
            </div>"""
        )

    # 断言结果
    parts.append(_render_assert(item, color))

    # 截图：默认展示首尾两张
    parts.append(_render_shots(item, run_dir))

    # 动作轨迹：默认折叠，想看过程再展开
    parts.append(_render_actions(item))

    parts.append("</div>")
    return "".join(parts)


def _render_action_summary(actions):
    """把这一步骤的动作压成一行，放在报告显眼位置。"""
    if not actions:
        return ""

    lines = []
    for action in actions[:4]:
        text = str(action.get("result") or action.get("action") or "").strip()
        if len(text) > 140:
            text = text[:140] + "…"
        lines.append(html.escape(text))

    summary = " → ".join(lines)
    if len(actions) > 4:
        summary += f" → …（共 {len(actions)} 轮）"
    return summary


def _render_assert(item, color):
    """渲染断言部分，逐条列出要求是否满足以及证据。"""
    verdict = item.get("assert")
    if not verdict:
        return """<div class="block">
            <div class="label">断言结果</div>
            <div class="value" style="color:#888">没有做断言</div>
          </div>"""

    passed = verdict.get("pass")
    conclusion = "预期达成" if passed else "预期未达成"
    conclusion_color = "#0a7d32" if passed else "#c62828"

    rows = []
    for requirement in verdict.get("requirements", []):
        met = requirement.get("met")
        mark = "满足" if met else "未满足"
        mark_color = "#0a7d32" if met else "#c62828"

        # 模型原本的判定和证据矛盾，被程序纠正过，标出来让人知道
        corrected_note = ""
        if requirement.get("corrected"):
            corrected_note = (
                '<span style="color:#b26a00;font-size:12px">'
                "（模型原判定有矛盾，已自动纠正）</span>"
            )

        rows.append(
            f"""<li>
              <b style="color:{mark_color}">{mark}</b>
              {html.escape(str(requirement.get('item', '')))}{corrected_note}
              <br><span class="evidence">证据：{html.escape(str(requirement.get('evidence', '')))}</span>
            </li>"""
        )

    requirements_html = ""
    if rows:
        requirements_html = f'<ul class="reqs">{"".join(rows)}</ul>'

    # 整体结论也被纠正过时，在结论旁边提醒一句
    overall_note = ""
    if verdict.get("corrected"):
        overall_note = (
            '<div class="value" style="color:#b26a00;font-size:13px;margin-top:4px">'
            "注意：模型这次输出的判定和证据有矛盾，结论已由程序自动纠正，建议人工复核</div>"
        )

    return f"""<div class="block">
        <div class="label">断言结果</div>
        <div class="value">结论：<b style="color:{conclusion_color}">{conclusion}</b></div>
        {overall_note}
        <div class="reason">{html.escape(str(verdict.get('reason', '')))}</div>
        {requirements_html}
      </div>"""


def _render_shots(item, run_dir):
    """渲染截图：开始、结束，如果有新打开的标签页再补一张。"""
    before = _relative(item.get("before"), run_dir)
    after = _relative(item.get("after"), run_dir)
    new_pages = item.get("new_pages") or []

    if not before and not after and not new_pages:
        return ""

    blocks = []
    if before:
        blocks.append(
            f'<div><div class="label">开始截图</div><img src="{before}" alt="开始截图"></div>'
        )
    if after:
        blocks.append(
            f'<div><div class="label">结束截图</div><img src="{after}" alt="结束截图"></div>'
        )

    # 这一步如果打开了新标签页，把新页面的样子也放上来，
    # 不然看报告的人会困惑「原页面根本没变，为什么算通过」
    for page_info in new_pages[:1]:
        page_shot = _relative(page_info.get("shot"), run_dir)
        if not page_shot:
            continue
        address = html.escape(str(page_info.get("url", "")))
        blocks.append(
            f'<div><div class="label">新打开的页面：{address}</div>'
            f'<img src="{page_shot}" alt="新打开的页面"></div>'
        )

    return f'<div class="block"><div class="shots">{"".join(blocks)}</div></div>'


def _render_actions(item):
    """渲染动作轨迹，默认折叠。

    每一轮动作的截图也列出来，想看中间过程可以点开。
    """
    actions = item.get("actions") or []
    if not actions:
        return ""

    rows = []
    for action in actions:
        thought = action.get("thought") or ""
        reason = action.get("reason") or ""
        line = f'<div class="action-row">第 {action["round"]} 轮：{html.escape(str(action.get("result", "")))}'
        # 标出这一轮打开了新标签页，否则看轨迹的人会以为页面根本没变
        for page_info in action.get("new_pages") or []:
            line += f'<br><span class="think">打开了新页面：{html.escape(str(page_info.get("url", "")))}</span>'
        # 弹窗截图拍不到，只能在轨迹里用文字标出来
        for dialog_info in action.get("dialogs") or []:
            handled = html.escape(str(dialog_info.get("handled", "点确定")))
            line += (
                f'<br><span class="think">触发了 {html.escape(str(dialog_info.get("type", "")))} '
                f'弹窗：{html.escape(str(dialog_info.get("message", "")))}（自动{handled}）</span>'
            )
        if reason:
            line += f'<br><span class="think">模型理由：{html.escape(reason)}</span>'
        if thought:
            line += f'<br><span class="think">模型思考：{html.escape(thought)}</span>'
        line += "</div>"
        rows.append(line)

    return f"""<details>
        <summary>看动作轨迹（共 {len(actions)} 轮）</summary>
        {"".join(rows)}
      </details>"""


def _relative(path, run_dir):
    """把绝对路径转成相对 run_dir 的路径，报告里才能用相对路径引用图片。"""
    if not path:
        return ""
    # Windows 的 relpath 会给反斜杠，直接塞进 img src 在部分浏览器里会失效，
    # 统一换成正斜杠
    return os.path.relpath(path, run_dir).replace("\\", "/")
