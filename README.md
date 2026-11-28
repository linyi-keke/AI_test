# AI_test：大模型驱动的 Web UI 自动化测试

给一个被测地址和一组「步骤 → 预期」，系统自己开浏览器、看截图决定下一步操作，最后产出一份带截图的 HTML 报告。

不用写选择器，也不用维护脚本。页面改版后，重新描述一遍步骤即可。

## 本次更新（2026-11-27）

- 新增 `click_when`：带可读数值的进度条/倒计时到指定值时，由代码轮询 DOM 并立即点击，不靠截图追时机。
- 新增 `drag`：按住元素、分段移动、松开，移动间隔随机化，模拟人工拖拽节奏。
- 新增验证码/人机验证检测：命中滑动拼图、安全验证等强特征词时直接标记为环境阻断，
  不再空跑 8 轮或 120 秒；不尝试自动破解验证码。
- 新增人工接管：`HUMAN_TAKEOVER=true` 时有头启动，遇到验证码暂停，
  自动检测「验证成功」后继续，检测不到时用页面按钮手动继续；
  处理完保存 `storage_state` 供后续复用。
- 新增 `scroll_to`：只把元素滚到可视区域，不触发点击，避免「找元素」变成「提前点元素」。
- 动作阶段现在同时拿到「步骤描述」和「预期结果」，页面达到预期就停，不会反复操作。
- 模型返回多个 JSON 对象或尾随说明时，只解析第一个完整对象，不再报 `Extra data`。
- 断言遇到「元素从无到有」按出现/可见判断，不再误套视觉样式前后对比。
- 修复链式弹窗：confirm 后延迟约 1 秒的 alert 不再被日志清理吞掉，动作历史也会告诉模型「弹窗已被系统自动关闭」。
- 报告新增「实际动作」概览；「通过但有过程异常」显示为「通过（有提示）」，不再同时出现「通过」和「阻断」。
- Windows 启动、临时目录、浏览器版本自动探测等兼容性修复。

## 能力

| 能力 | 说明 |
| --- | --- |
| 点击 | 包括忽略 DOM 事件的按钮 |
| 输入 | 用 `fill` 一次填完，不会漏字 |
| 下拉选择 | 单选、按 value 选、容忍不间断空格；多选暂未合并为一次动作 |
| 鼠标悬停 | 元素被替换也能触发 |
| 滚动到元素 | 只滚到可视区域，不触发点击 |
| 拖拽 | 按住元素分段移动再松开，模拟人工节奏 |
| 按数值条件点击 | 带可读数值的进度条/倒计时到指定值时代码轮询并立即点击，不靠截图追 |
| 按键 / 滚动 / 等待 | 常规操作 |
| 浏览器原生弹窗 | 记录内容，按步骤意图决定确定或取消，链式弹窗也能处理 |
| 新标签页 | 识别、记录地址、截图，断言时作为证据 |
| 视觉细微变化 | 聚焦环、颜色深浅等变化 |
| 自动定位视图 | 按步骤描述里的关键词滚动到相关区域 |
| 网络抖动 | 自动重试 3 次，间隔 3 秒、6 秒 |
| 阻断检测 | 超时、连续相同动作、轮数用完、页面报错、跳登录页 |
| 验证码检测 | 识别滑动拼图/人机验证页面，直接标记环境阻断，不尝试破解 |
| 人工接管 | 有头暂停，人工完成验证后点按钮继续，并保存会话 |

## 环境要求

- Python 3.10+
- 能访问模型接口的网络
- 不需要 Node.js

## 安装

Windows（PowerShell）：

```powershell
cd AI_test
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
```

macOS / Linux：

```bash
cd AI_test
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m playwright install chromium
```

> 如果 `python -m venv .venv` 在本机因为临时目录权限失败，可以先用
> `python -m venv --without-pip .venv`，再执行
> `python -m pip --python .venv\Scripts\python.exe install -r requirements.txt`。

## 配置模型

`app/config.py` 里默认读取环境变量，也可以用环境变量覆盖：

```powershell
$env:LLM_BASE_URL = "https://api.deepseek.com/chat/completions"
$env:LLM_API_KEY  = "你的 key"    # 也兼容 $env:DEEPSEEK_API_KEY
$env:LLM_MODEL    = "deepseek-flash"
$env:LLM_SUPPORTS_VISION = "true"
```

> 模型必须支持图片输入，否则「看截图判断」的核心思路失效。`deepseek-flash` 支持 text + image。

## 启动

```powershell
.\.venv\Scripts\python.exe run.py
```

打开 <http://127.0.0.1:8000>，填地址和步骤即可。

也可以直接用 uvicorn，但 **Windows 下不能带 `--reload` 或 `--workers`**：

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

原因：Uvicorn 的 reload 在 Windows 上会切到 `SelectorEventLoop`，它不支持启动子进程，
Playwright 会报 `NotImplementedError`。`run.py` 默认不开 reload，并在 Windows 上拒绝
`--reload`，避免踩这个坑。改代码后手动重启即可；macOS/Linux 可以用
`python run.py --reload`。

> 不需要先执行 `Activate.ps1`。PowerShell 默认禁止运行未签名脚本，直接调用
> `.venv\Scripts\python.exe` 最省事。

想亲眼看它操作，把 `app/config.py` 里的 `HEADLESS` 改成 `False`，或设置环境变量 `HEADLESS=false`。

如果本机已经有 Chrome/Chromium，不想再下载一份，程序会自动探测 Playwright 已安装的
Chromium 和系统 Chrome。也可以手动指定：

```powershell
$env:BROWSER_EXECUTABLE = "C:\Program Files\Google\Chrome\Application\chrome.exe"
```

都找不到时，再执行 `playwright install chromium`。

### 人工接管验证码

默认遇到验证码直接阻断。需要人工完成时：

```powershell
$env:HUMAN_TAKEOVER = "true"
$env:HUMAN_AUTO_RESUME = "true"     # 默认 true，检测到成功文案自动继续
$env:CAPTCHA_WAIT_SECONDS = "300"   # 可选，默认 300 秒
.\.venv\Scripts\python.exe run.py
```

开启后浏览器以有头模式启动。命中验证码时任务暂停，控制页显示等待提示；
人工在浏览器里完成验证后：

- 系统每 2 秒检查一次页面（包括 iframe），出现「验证成功 / 验证通过」等文案就自动继续；
- 如果页面没有成功文案，回到控制页点「完成验证，继续」；
- 同一次运行里人工处理过一次验证码后，后续步骤不再重复暂停；
- 模型继续时会重新读取当前页面，再决定下一步动作。

自动检测的关键词在 `app/config.py` 的 `HUMAN_SUCCESS_KEYWORDS` 里。

验证完成后会把 cookies / localStorage 保存到
`.session/storage_state.json`，下次启动自动复用，减少重复验证。
`.session/` 已在 `.gitignore` 中。

> 人工接管需要本机有可见桌面，不适合纯 headless 服务器。

## 写用例的建议

1. **步骤里带上页面上的文字**，系统会按关键词滚动到相关区域。
   - 好：`在 Fruits 下拉框里选 Grape`
   - 差：`完成最后的设置`
2. **预期写具体可观察的变化**。
   - 好：`按钮外圈出现蓝色光晕`
   - 差：`按钮状态变化`
3. 不要依赖轮播、广告位这类会自动变化的内容。
4. 要测弹窗点取消，步骤描述里必须出现 `取消 / 拒绝 / 放弃 / 不确认` 之一。
5. 只要求「找到 / 滚动到 / 显示出来」时，步骤里不要写「点击」。系统会使用
   `scroll_to` 把元素滚进可视区域，不会触发点击；写成点击可能提前改变页面状态。
6. 点击类预期要写可观察的结果。如果按钮点击后页面没有任何文字、样式、URL 或弹窗变化，
   断言无法从截图证明「点击成功」，会按未达成处理。
7. 要卡精确时机时，直接把条件写出来，比如「进度条到 75% 时点击 Stop」。
   系统会用 `click_when` 在代码里每 30ms 读一次进度值，到点立即点击，
   不依赖截图和模型往返。
8. 链式弹窗可以直接写完整预期，例如「confirm 点确定后约 1 秒弹出 alert Yes」。
   系统会记录 confirm 和后续 alert 的内容，并按步骤意图自动关闭。
9. 拖动滑块或拖放时，把方向和距离写清楚，例如「按住滑块向右拖动 180 像素后松开」。
   `drag` 会模拟人工节奏：按下后停顿、分段移动、每段随机间隔、松开前停顿；
   `duration_ms` 默认 900，范围 250~5000 毫秒。

## 工作流程

```
提交 → 起跑 → 执行（截图 → 模型出动作 → 代码执行 → 再截图）→ 断言 → 收尾 → 回看
```

- 模型只输出动作和元素编号，不碰浏览器。
- 动作阶段同时拿到「步骤描述」和「预期结果」，页面达到预期就返回 done，
  不会因为不知道目标而反复操作。
- 每轮重新读取页面元素，页面跳转或元素替换后会自动适配；
  悬停导致 DOM 替换时，不需要为了刷新引用重复 hover。
- 单步骤三道闸门：120 秒、连续 3 轮相同动作、8 轮上限。
- 弹窗日志按步骤累计，链式 confirm → alert 会等 1.2 秒收全。
- 断言同时看首尾截图、页面文字、新标签页截图和弹窗文字记录。
- 步骤状态以断言结果为准。执行过程中模型返回格式错误、超时或被闸门拦下，
  但最终页面已经达到预期时，卡片显示「通过（有提示）」，并附一条「执行过程提示」，
  不把已经达成的结果误判成失败；过程细节可以展开动作轨迹查看。

## 模型可用的动作

| 动作 | 用途 | 关键字段 |
| --- | --- | --- |
| `click` | 点击元素 | `target` |
| `drag` | 按住元素拖动，模拟人工节奏 | `target`、`offset_x`、`offset_y`、`duration_ms` |
| `scroll_to` | 只滚动到元素，不点击 | `target` |
| `click_when` | 等数值达到条件后立即点击 | `target`、`watch`、`operator`、`value`、`timeout_ms` |
| `type` | 输入文本 | `target`、`text` |
| `select` | 下拉选择 | `target`、`text` 或 `value` |
| `hover` | 鼠标悬停 | `target` |
| `press` | 按键 | `key` |
| `scroll` | 滚动页面 | `direction`、`amount` |
| `wait` | 等待 | `ms` |
| `done` | 当前步骤完成 | 无 |

`click_when` 目前监控带 `role="progressbar"`、`<progress>` 或 `aria-valuenow` 的元素。
`watch` 填「可监控的数值元素」编号，例如 `v1` 就填 `1`：

```json
{"action": "click_when", "target": 5, "watch": 1, "operator": ">=", "value": 75, "timeout_ms": 15000}
```

## 报告

每个步骤一张卡片，包含：

- 状态、耗时、步骤描述、预期结果
- 「实际动作」一行概览，直接看到模型输入/点击了什么
- 逐条断言要求和证据
- 开始/结束截图，新标签页截图
- 触发的浏览器弹窗内容及系统处理方式
- 可展开的动作轨迹和模型思考

当结果已经达成、但执行过程有异常时，徽章显示「通过（有提示）」，下面列「执行过程提示」，
而不是「阻断原因」。

## 测试用例集

`testcases/` 下附带一套针对 UI Test Automation Playground 的用例，共 79 条，
覆盖首页和 29 个练习页面，包含 Excel、Markdown、JSON 和可直接提交的 `/api/runs` 清单。

- 用例说明：[testcases/README.md](testcases/README.md)
- 主交付物：`testcases/UITAP测试用例.xlsx`
- 重新生成：`python testcases/build_cases.py`

## 代码结构

| 文件 | 职责 |
| --- | --- |
| `app/config.py` | 配置和阈值 |
| `app/models.py` | 接口请求结构 |
| `app/browser.py` | 启动浏览器、截图、读页面、执行动作 |
| `app/llm.py` | 决定动作、判断预期两套提示词 |
| `app/agent.py` | 单步骤动作循环 + 阻断判断 |
| `app/runner.py` | 整体编排 |
| `app/report.py` | 生成 HTML 报告 |
| `app/main.py` | HTTP 接口 |
| `run.py` | 本地启动入口（Windows 上自动避开 reload 坑） |
| `static/index.html` | 填写页面 |

## 接口

```http
POST /api/runs
{"url": "http://www.uitestingplayground.com/textinput",
 "steps": [{"desc": "在输入框输入 Button", "expect": "按钮文字变成 Button"}]}
```

返回 `{"run_id": "..."}`。之后轮询 `GET /api/runs/{run_id}`，报告地址是
`/runs/{run_id}/report.html`。

## 已知边界

- 不支持文件上传（浏览器安全限制）
- 不穿透 Shadow DOM / iframe
- `prompt` 弹窗只能提交空值
- 原生弹窗截图拍不到，只有文字记录
- 新标签页只记录地址和截图，不会切过去继续操作
- 不做登录态复用
- 多选下拉框暂未合并为一次动作
- `click_when` 依赖可读的 DOM 数值，canvas/图片型进度条不支持
- 点击后页面毫无变化的按钮，无法仅凭截图证明「点击成功」
- 不自动破解滑块/图形验证码；检测到验证码会直接标记环境阻断
- 人工接管需要本机有可见桌面，不能跑在无头服务器上

验证码识别的特征词在 `app/config.py` 的 `CAPTCHA_KEYWORDS` / `CAPTCHA_TITLE_KEYWORDS` 里，
可以用 `ENABLE_CAPTCHA_CHECK = False` 关闭。

## 常见问题

**报 `NotImplementedError`，浏览器起不来**

Windows 下启动时带了 `--reload` 或 `--workers`。Uvicorn 会切到不支持子进程的
`SelectorEventLoop`，Playwright 无法启动 Chromium。改用：

```powershell
.\.venv\Scripts\python.exe run.py
```

**报 `EPERM: operation not permitted, mkdtemp ...playwright-artifacts-...`**

系统 `%TEMP%` 被安全软件或沙箱限制，Playwright 建不了临时目录。程序在 Windows 上
会自动把 `TMP`/`TEMP` 指到项目内的 `.runtime-tmp`，正常情况下不会再出现。
如果仍然报错，删掉 `.runtime-tmp` 后重启服务，并确认项目目录可读写。

**报 `Executable doesn't exist at ...chromium_headless_shell-1255...`**

Playwright 版本升级后要的 Chromium 版本和机器上已安装的不一致。程序会自动探测
Playwright 目录下已有的 Chromium 和系统 Chrome，直接复用。如果自动探测也找不到，
再执行：

```powershell
.\.venv\Scripts\python.exe -m playwright install chromium
```

或者手动指定：

```powershell
$env:BROWSER_EXECUTABLE = "C:\Program Files\Google\Chrome\Application\chrome.exe"
```

**报告里显示「通过（有提示）」是什么意思**

结果断言已经达成，但执行过程中出现过异常（例如模型返回格式错误、超时或被闸门拦下）。
结果不判失败，但建议展开动作轨迹人工复核。

**为什么遇到验证码直接阻断，不再继续点**

滑动拼图、人机验证属于目标站点的安全控制，不适合自动破解。系统命中强特征词后
会直接标记为环境阻断，避免空跑 8 轮或 120 秒。需要继续时请人工完成验证，或改用
测试环境的固定验证码/白名单。

**PowerShell 提示 `Activate.ps1` 未数字签名**

不用激活虚拟环境，直接用 `.\.venv\Scripts\python.exe` 执行命令即可。
确实想激活，可以只对当前窗口放开：

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## 目录说明

```
runs/<任务号>/         每次运行的截图和报告
  start.png
  step_1/
    before.png
    round_1.png
    after.png
  report.html
```

整个 `runs/<任务号>/` 目录可以直接打包发给别人，截图使用相对路径。
`.runtime-tmp/` 是 Playwright/Chromium 的临时目录，可以随时删除。

## 安全提示

`app/config.py` 里默认写了一个 API key，方便本机直接跑。请不要把带 key 的代码提交到公开仓库；
建议用环境变量传入，并定期轮换 key。
