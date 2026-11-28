# -*- coding: utf-8 -*-
"""生成 UITAP 测试用例交付物：JSON 用例库 / 可执行清单 / Excel / Markdown。"""
import json
import sys
from collections import Counter, OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from testcases.case_defs import CASES, PAGE_SLUG, SCENARIO_MAP, to_runs  # noqa: E402

OUT = ROOT / "testcases"
BASE = "http://www.uitestingplayground.com"

SUPPORT_LABEL = {"yes": "可执行", "weak": "弱断言", "no": "需补能力"}
PRI_ORDER = {"P0": 0, "P1": 1, "P2": 2}
PAGES = list(OrderedDict.fromkeys(c["page"] for c in CASES))
CASE_IDS = {c["id"] for c in CASES}


def page_url(page):
    return f"{BASE}/{PAGE_SLUG[page]}"


def export_json():
    payload = {
        "suite": "UITAP Web UI 测试用例集",
        "base_url": BASE,
        "version": "1.0",
        "case_count": len(CASES),
        "legend": {
            "support": {
                "yes": "当前执行器可直接运行",
                "weak": "可运行，但断言只能依赖截图/页面文字",
                "no": "执行器缺少能力（iframe / Shadow DOM / 文件上传），需补能力或人工执行",
            },
            "priority": {"P0": "冒烟/核心链路", "P1": "主要功能", "P2": "边界与健壮性"},
            "category": "功能 / 等待 / 滚动 / 负向 / 边界 / 稳定性 / 交互 / 容错 / 导航 / 一致性",
        },
        "cases": [
            {
                "id": c["id"],
                "title": c["title"],
                "page": c["page"],
                "url": page_url(c["page"]),
                "priority": c["pri"],
                "category": c["cat"],
                "support": c["support"],
                "steps": c["steps"],
            }
            for c in CASES
        ],
    }
    path = OUT / "uitap_cases.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def export_runs():
    runs = to_runs()
    payload = {"base_url": BASE, "count": len(runs), "runs": runs}
    path = OUT / "uitap_runs.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _fit_rows(ws, widths, min_h=20, line_h=15, max_h=140, skip=(1,)):
    """按单元格字数粗估行高，避免自动换行后文字被压扁。"""
    from math import ceil

    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
        lines = 1
        for cell in row:
            if cell.column in skip or cell.value is None:
                continue
            text = str(cell.value)
            chars_per_line = max(8, int(widths[cell.column - 1] * 0.9))
            est = sum(max(1, ceil(len(part) / chars_per_line)) for part in text.split("\n"))
            lines = max(lines, est)
        ws.row_dimensions[row[0].row].height = min(max_h, max(min_h, lines * line_h + 10))


def export_xlsx():
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    head_fill = PatternFill("solid", fgColor="1F4E78")
    head_font = Font(color="FFFFFF", bold=True, size=11)
    thin = Side(style="thin", color="BFBFBF")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    wrap = Alignment(wrap_text=True, vertical="top")

    def style_header(ws, ncols):
        for col in range(1, ncols + 1):
            cell = ws.cell(row=1, column=col)
            cell.fill = head_fill
            cell.font = head_font
            cell.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
            cell.border = border
        ws.row_dimensions[1].height = 28
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = f"A1:{get_column_letter(ncols)}{ws.max_row}"

    # ---------- Sheet 1: 用例总览 ----------
    ws = wb.active
    ws.title = "用例总览"
    headers = ["用例编号", "用例标题", "被测页面", "地址", "优先级", "类型", "可执行性", "步骤数", "关联缺陷"]
    ws.append(headers)
    for c in CASES:
        ws.append([c["id"], c["title"], c["page"], page_url(c["page"]), c["pri"],
                   c["cat"], SUPPORT_LABEL[c["support"]], len(c["steps"]), ""])
    widths = [12, 46, 18, 50, 8, 10, 10, 7, 12]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, max_col=len(headers)):
        for cell in row:
            cell.alignment = wrap
            cell.border = border
    style_header(ws, len(headers))
    _fit_rows(ws, widths)

    # ---------- Sheet 2: 用例明细 ----------
    ws2 = wb.create_sheet("用例明细")
    headers2 = ["用例编号", "用例标题", "优先级", "被测页面", "前置条件", "步骤序号",
                "操作步骤", "预期结果", "可执行性"]
    ws2.append(headers2)
    for c in CASES:
        pre = f"浏览器可访问 {page_url(c['page'])}；页面处于初始状态"
        for idx, step in enumerate(c["steps"], 1):
            ws2.append([c["id"], c["title"], c["pri"], c["page"], pre if idx == 1 else "",
                        idx, step["desc"], step["expect"], SUPPORT_LABEL[c["support"]]])
    widths2 = [12, 38, 8, 17, 44, 8, 58, 58, 10]
    for i, w in enumerate(widths2, 1):
        ws2.column_dimensions[get_column_letter(i)].width = w
    for row in ws2.iter_rows(min_row=2, max_row=ws2.max_row, max_col=len(headers2)):
        for cell in row:
            cell.alignment = wrap
            cell.border = border
    style_header(ws2, len(headers2))
    _fit_rows(ws2, widths2)

    # ---------- Sheet 3: 覆盖矩阵 ----------
    ws3 = wb.create_sheet("覆盖矩阵")
    ws3.append(["被测页面", "地址", "用例数", "P0", "P1", "P2", "可执行性", "自动化提示"])
    tips = {
        "Home": "入口卡片较多，建议按模块拆分成独立冒烟用例",
        "Dynamic ID": "每次刷新 ID 都会变，只能按文字定位",
        "Class Attribute": "只能通过 class 中含 btn-primary 判定蓝色按钮",
        "Hidden Layers": "第二次点击会被覆盖层挡住，需断言未生效",
        "Load Delay": "打开页面到按钮出现约 3 秒，注意等待",
        "AJAX Data": "接口 /ajaxdata 返回文案，最长等 15 秒",
        "Client Side Delay": "纯前端 setTimeout 15 秒，不要提前断言",
        "Click": "按钮只认真实鼠标坐标，DOM 事件点击无效",
        "Text Input": "需触发 change 事件后按钮文字才更新",
        "Scrollbars": "按钮在双向滚动容器内，先滚到可见再点",
        "Dynamic Table": "列顺序每次刷新随机，按列名取值",
        "Verify Text": "DOM 文本含多余空白与嵌套 span，需归一化",
        "Progress Bar": "进度随机步长，需轮询到 75% 立刻停",
        "Visibility": "七种隐藏方式，需逐类断言可见性",
        "Sample App": "输入框 ID 随机，只能按 placeholder 定位",
        "Mouse Over": "悬停会替换 DOM，坐标悬停更稳",
        "Non-Breaking Space": "按钮文字含 \\u00a0，不要用普通空格匹配",
        "Overlapped Element": "必须先滚动，否则输入被清空",
        "Shadow DOM": "当前执行器不穿透 Shadow DOM（known limit）",
        "Alerts": "confirm/prompt 用关键词决定确定或取消；prompt 只能提交默认值",
        "File Upload": "当前执行器不支持文件上传（known limit）",
        "Animated Button": "动画 5 秒，等待 animationend 后再点",
        "Disabled Input": "禁用 5 秒后恢复，需等待 enabled",
        "Auto Wait": "Apply 3s/5s/10s 三种时长，需分别验证恢复",
        "Frames": "当前执行器不切换 iframe（known limit）",
        "Geo Location": "需在 context 中授予 geolocation 权限并注入坐标",
        "Clear Input": "9 个控件含 contenteditable，需逐个清空",
        "Scroll to Click": "页面滚动 / 容器滚动 / 嵌套滚动 / hover 四类",
        "CSS Selectors": "含三层 Shadow DOM 与 5 类隐藏元素",
        "Select": "单选、按 value、NBSP 选项、多选增删、预选项",
    }
    by_page = OrderedDict((p, [c for c in CASES if c["page"] == p]) for p in PAGES)
    for page, items in by_page.items():
        pri = Counter(c["pri"] for c in items)
        sup = Counter(c["support"] for c in items)
        support_txt = "/".join(f"{SUPPORT_LABEL[k]}×{v}" for k, v in sup.items())
        ws3.append([page, page_url(page), len(items), pri["P0"], pri["P1"], pri["P2"],
                    support_txt, tips.get(page, "")])
    widths3 = [22, 52, 8, 6, 6, 6, 18, 62]
    for i, w in enumerate(widths3, 1):
        ws3.column_dimensions[get_column_letter(i)].width = w
    for row in ws3.iter_rows(min_row=2, max_row=ws3.max_row, max_col=len(widths3)):
        for cell in row:
            cell.alignment = wrap
            cell.border = border
    style_header(ws3, len(widths3))
    _fit_rows(ws3, widths3)

    # ---------- Sheet 4: 统计 ----------
    ws4 = wb.create_sheet("统计")
    ws4.append(["维度", "取值", "用例数", "占比"])
    rows = []
    for key, label in (("pri", "优先级"), ("cat", "类型"), ("support", "可执行性")):
        for value, count in Counter(c[key] for c in CASES).most_common():
            shown = SUPPORT_LABEL.get(value, value)
            rows.append([label, shown, count, f"{count / len(CASES):.1%}"])
    rows.append([])
    rows.append(["合计", "", len(CASES), "100%"])
    for r in rows:
        ws4.append(r)
    for i, w in enumerate([14, 18, 10, 10], 1):
        ws4.column_dimensions[get_column_letter(i)].width = w
    for row in ws4.iter_rows(min_row=2, max_row=ws4.max_row, max_col=4):
        for cell in row:
            cell.alignment = Alignment(vertical="top")
            cell.border = border
    style_header(ws4, 4)

    path = OUT / "UITAP测试用例.xlsx"
    export_coverage_sheet(wb)
    wb.save(path)
    return path


def export_coverage_sheet(wb):
    """用例明细之外再加一张「官方 Scenario → 用例」映射，证明覆盖完整。"""
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    ws = wb.create_sheet("测试点覆盖")
    head_fill = PatternFill("solid", fgColor="1F4E78")
    head_font = Font(color="FFFFFF", bold=True, size=11)
    thin = Side(style="thin", color="BFBFBF")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    wrap = Alignment(wrap_text=True, vertical="top")

    ws.append(["被测页面", "官方 Scenario 测试点", "覆盖用例", "覆盖结论"])
    for page, items in SCENARIO_MAP.items():
        for point, ids in items:
            valid = [i for i in ids if i in CASE_IDS]
            missing = [i for i in ids if i not in CASE_IDS]
            verdict = "已覆盖" if valid and not missing else ("用例编号缺失" if missing else "未覆盖")
            ws.append([page, point, "、".join(valid), verdict])
    for i, w in enumerate([22, 62, 34, 12], 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, max_col=4):
        for cell in row:
            cell.alignment = wrap
            cell.border = border
    for col in range(1, 5):
        cell = ws.cell(row=1, column=col)
        cell.fill = head_fill
        cell.font = head_font
        cell.alignment = Alignment(wrap_text=True, horizontal="center")
        cell.border = border
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:D{ws.max_row}"
    return ws


def export_markdown():
    lines = []
    a = lines.append
    a("# UITAP Web UI 测试用例集")
    a("")
    a(f"- 被测系统：UI Test Automation Playground（<{BASE}/home>）")
    a(f"- 用例总数：**{len(CASES)}** 条，覆盖 **{len(PAGES)}** 个页面")
    a("- 编写格式：每条用例由「操作步骤 → 预期结果」组成，可直接提交给本项目 `/api/runs` 执行")
    a("- 优先级：P0 核心链路 / P1 主要功能 / P2 边界与健壮性")
    a("- 可执行性：`可执行` 直接跑；`弱断言` 能跑但证据依赖截图；`需补能力` 涉及 iframe / Shadow DOM / 上传，当前执行器不支持")
    a("")
    a("## 一、用例统计")
    a("")
    a("| 维度 | 取值 | 数量 |")
    a("| --- | --- | --- |")
    for key, label in (("pri", "优先级"), ("cat", "类型"), ("support", "可执行性")):
        for value, count in Counter(c[key] for c in CASES).most_common():
            a(f"| {label} | {SUPPORT_LABEL.get(value, value)} | {count} |")
    a(f"| 合计 | — | {len(CASES)} |")
    a("")
    a("## 二、页面覆盖矩阵")
    a("")
    a("| 页面 | 用例数 | P0 | P1 | P2 | 可执行性 | 自动化要点 |")
    a("| --- | --- | --- | --- | --- | --- | --- |")
    tip_map = {
        "Home": "入口卡片多，建议拆成独立冒烟用例",
        "Dynamic ID": "刷新后 ID 变化，按文字定位",
        "Class Attribute": "只认含 btn-primary 的蓝色按钮",
        "Hidden Layers": "第二次点击应被覆盖层挡住",
        "Load Delay": "按钮延迟出现，需等待",
        "AJAX Data": "接口返回，最长等 15 秒",
        "Client Side Delay": "前端 setTimeout 15 秒",
        "Click": "只认真实鼠标坐标点击",
        "Text Input": "需触发 change 后按钮文字才变",
        "Scrollbars": "双向滚动容器内取按钮",
        "Dynamic Table": "列顺序随机，按列名取值",
        "Verify Text": "DOM 文本含多余空白",
        "Progress Bar": "轮询到 75% 立即停",
        "Visibility": "七种隐藏方式逐类断言",
        "Sample App": "输入框 ID 随机，按 placeholder 定位",
        "Mouse Over": "悬停替换 DOM，用坐标悬停",
        "Non-Breaking Space": "文字含 \\u00a0",
        "Overlapped Element": "必须先滚动再输入",
        "Shadow DOM": "需穿透 Shadow DOM（不支持）",
        "Alerts": "confirm/prompt 需选择确定或取消",
        "File Upload": "需文件上传能力（不支持）",
        "Animated Button": "等 animationend 后再点",
        "Disabled Input": "等 disabled 解除",
        "Auto Wait": "3s/5s/10s 三种恢复等待",
        "Frames": "需切换 iframe（不支持）",
        "Geo Location": "需授予定位权限并注入坐标",
        "Clear Input": "9 个控件含 contenteditable",
        "Scroll to Click": "页面/容器/嵌套/hover 四类",
        "CSS Selectors": "三层 Shadow DOM + 五种隐藏",
        "Select": "单选/value/NBSP/多选/预选",
    }
    by_page = OrderedDict((p, [c for c in CASES if c["page"] == p]) for p in PAGES)
    for page, items in by_page.items():
        pri = Counter(c["pri"] for c in items)
        sup = Counter(c["support"] for c in items)
        sup_txt = "/".join(f"{SUPPORT_LABEL[k]}×{v}" for k, v in sup.items())
        a(f"| {page} | {len(items)} | {pri['P0']} | {pri['P1']} | {pri['P2']} | {sup_txt} | {tip_map.get(page, '')} |")
    a("")

    a("## 三、官方测试点覆盖")
    a("")
    a("页面 Scenario 一栏列出的测试点与用例的对应关系：")
    a("")
    a("| 页面 | 官方测试点 | 覆盖用例 |")
    a("| --- | --- | --- |")
    for page, items in SCENARIO_MAP.items():
        for point, ids in items:
            a(f"| {page} | {point} | {'、'.join(ids)} |")
    a("")

    a("## 四、用例明细")
    a("")
    n = 0
    for page, items in by_page.items():
        a(f"### {page}")
        a("")
        a(f"页面地址：<{page_url(page)}>")
        a("")
        a("| 编号 | 标题 | 优先级 | 类型 | 可执行性 |")
        a("| --- | --- | --- | --- | --- |")
        for c in items:
            a(f"| {c['id']} | {c['title']} | {c['pri']} | {c['cat']} | {SUPPORT_LABEL[c['support']]} |")
        a("")
        for c in items:
            n += 1
            a(f"#### {c['id']}　{c['title']}")
            a("")
            a(f"- 优先级：{c['pri']}　类型：{c['cat']}　可执行性：{SUPPORT_LABEL[c['support']]}")
            a(f"- 前置条件：可访问 <{page_url(page)}>，页面处于初始状态")
            a("")
            a("| # | 操作步骤 | 预期结果 |")
            a("| --- | --- | --- |")
            for i, step in enumerate(c["steps"], 1):
                a(f"| {i} | {step['desc']} | {step['expect']} |")
            a("")
    a("## 五、执行说明")
    a("")
    a("### 5.1 直接跑单条用例")
    a("")
    a("```powershell")
    a("$body = @{")
    a(f'  url = "{page_url(CASES[0]["page"])}"')
    a("  steps = @(")
    for step in CASES[0]["steps"]:
        a("    @{ desc = \"%s\"; expect = \"%s\" }" % (step["desc"], step["expect"]))
    a("  )")
    a("} | ConvertTo-Json -Depth 5")
    a("")
    a('Invoke-RestMethod -Uri http://127.0.0.1:8000/api/runs -Method Post -Body $body -ContentType "application/json"')
    a("```")
    a("")
    a("### 5.2 批量提交")
    a("")
    a("`uitap_runs.json` 已按 `/api/runs` 的请求体整理好（多了 id / title 等元数据，提交时取 `url` 和 `steps` 两个字段即可）。")
    a("")
    a("```python")
    a("import json, httpx")
    a('runs = json.load(open("testcases/uitap_runs.json", encoding="utf-8"))["runs"]')
    a("for run in runs:")
    a('    httpx.post("http://127.0.0.1:8000/api/runs",')
    a('              json={"url": run["url"], "steps": run["steps"]})')
    a("```")
    a("")
    a("### 5.3 已知能力边界（与用例中的「需补能力」对应）")
    a("")
    a("| 边界 | 影响的用例 | 处理建议 |")
    a("| --- | --- | --- |")
    a("| 不穿透 Shadow DOM | SHAD-001、SHAD-002、CSSS-003 | 元素采集加 shadow root 递归 |")
    a("| 不切换 iframe | FRAM-001、FRAM-002、UPLO-001~003 | 采集时合并 frame 元素并记录 frame 路径 |")
    a("| 不支持文件上传 | UPLO-001~003 | 增加 `set_input_files` 动作 |")
    a("| prompt 只能提交默认值 | ALER-004 | 增加 `dialog_text` 参数 |")
    a("| 无法读取剪贴板 | SHAD-002 | 断言阶段用 `navigator.clipboard.readText()` |")
    a("| 断言只认截图与页面文字，表格数值需人工核对 | DYTB-001、DYTB-002 | 断言时读取 aria table 的 cell 文本 |")
    a("")

    path = OUT / "UITAP测试用例.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def export_coverage():
    """输出一张能力-用例对照表，方便决定先补哪块能力。"""
    rows = []
    for c in CASES:
        if c["support"] != "yes":
            rows.append((c["id"], c["page"], c["title"], SUPPORT_LABEL[c["support"]]))
    path = OUT / "blocked_cases.md"
    lines = ["# 当前执行器无法完整覆盖的用例", "",
             "| 编号 | 页面 | 标题 | 原因 |", "| --- | --- | --- | --- |"]
    for r in rows:
        lines.append("| {} | {} | {} | {} |".format(*r))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-xlsx", action="store_true", help="当前解释器没装 openpyxl 时跳过 Excel")
    args = parser.parse_args()

    outputs = [export_json(), export_runs()]
    if not args.skip_xlsx:
        outputs.append(export_xlsx())
    outputs += [export_markdown(), export_coverage()]
    for f in outputs:
        print("wrote", f, f.stat().st_size, "bytes")
    print(f"\n共 {len(CASES)} 条用例，覆盖 {len(PAGES)} 个页面")
    print("优先级:", dict(Counter(c["pri"] for c in CASES)))
    print("可执行性:", dict(Counter(c["support"] for c in CASES)))
