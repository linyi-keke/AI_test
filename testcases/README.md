# UITAP 测试用例集

针对 [UI Test Automation Playground](http://www.uitestingplayground.com/home) 编写的一套 Web UI 测试用例，
覆盖首页与 29 个练习页面，共 **79 条**用例。

用例不是照抄页面说明，而是先抓了每个页面的真实 DOM 与脚本后写的，预期结果都对应页面上
可观察的变化（颜色、文案、计数、状态行等）。

## 文件说明

| 文件 | 用途 |
| --- | --- |
| `UITAP测试用例.xlsx` | 主交付物。含用例总览、用例明细、覆盖矩阵、测试点覆盖、统计 5 张表 |
| `UITAP测试用例.md` | 同一份内容的 Markdown 版，便于在仓库/PR 里评审 |
| `uitap_cases.json` | 结构化用例库（id / title / url / priority / category / support / steps） |
| `uitap_runs.json` | 已整理成 `/api/runs` 请求体的批量清单，可直接提交执行 |
| `blocked_cases.md` | 当前执行器跑不了的用例与原因，按能力补即可解锁 |
| `case_defs.py` | 用例定义源（唯一数据源），改用例只改这里 |
| `build_cases.py` | 生成上面所有产物 |

## 用例设计

- **格式**：每条用例 = 若干「操作步骤 → 预期结果」，步骤描述里带页面上的原文，
  便于本项目的执行器按关键词定位元素并滚动到相关区域。
- **优先级**：P0 核心链路（31 条）/ P1 主要功能（32 条）/ P2 边界与健壮性（16 条）。
- **类型**：功能、等待、滚动、负向、边界、稳定性、交互、容错、导航、一致性。
- **可执行性**（针对本项目现有执行器）：
  - `可执行` 63 条：直接跑
  - `弱断言` 8 条：能跑，但断言依赖截图或页面文字（如动态表格数值、DOM 事件点击）
  - `需补能力` 8 条：iframe / Shadow DOM / 文件上传，执行器当前不支持

## 重新生成

```powershell
# 用装了 openpyxl 的解释器（生成 Excel）；只想更新 JSON/Markdown 时加 --skip-xlsx
python testcases\build_cases.py
```

改用例只需编辑 `case_defs.py` 里的 `CASES`（以及新增页面时补 `PAGE_SLUG` / `SCENARIO_MAP`），
再执行上面的命令。

## 执行示例

单条：

```powershell
$body = @{
  url = "http://www.uitestingplayground.com/textinput"
  steps = @(
    @{ desc = "在「Set New Button Name」输入框中输入「MyButton」"; expect = "输入框内显示「MyButton」" }
    @{ desc = "点击下方按钮"; expect = "该按钮的文字变为「MyButton」" }
  )
} | ConvertTo-Json -Depth 5

Invoke-RestMethod -Uri http://127.0.0.1:8000/api/runs -Method Post -Body $body -ContentType "application/json"
```

批量：

```python
import json, httpx

runs = json.load(open("testcases/uitap_runs.json", encoding="utf-8"))["runs"]
for run in runs:
    if run["support"] == "no":
        continue  # 先跳过需要补能力的用例
    httpx.post("http://127.0.0.1:8000/api/runs", json={"url": run["url"], "steps": run["steps"]})
```

## 建议的执行顺序

1. 先跑 P0（31 条）做冒烟，确认执行器和页面都正常。
2. 再跑 P1，重点看等待类（AJAX、Client Side Delay、Animated Button、Disabled Input、Auto Wait）。
3. 最后跑 P2 与 `弱断言` 用例，人工复核截图证据。
