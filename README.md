# 轻测：大模型驱动的 Web UI 自动化测试

给一条用例写下「步骤 → 预期」，系统自己开浏览器、看截图决定下一步操作，最后产出一份带截图的 HTML 报告。

不用写选择器，也不用维护脚本。页面改版后，重新描述一遍步骤即可。

现在它是一个多用户 Web 应用：注册登录 → 建用例集 → 写用例 → 配置模型 → 一键运行 → 看报告。

## 本次更新（2026-12-05）

- 新增登录态管理：每个用户可保存多套 Cookie/localStorage（不同账号/环境）；
  本机弹出 Chromium 让用户登录一次，加密落库，用例按需注入；登录 URL 和用例 URL
  会按 Cookie 域名 / localStorage origin 做作用域校验。
- 新增前置条件：自然语言描述（如"页面已经登录"），执行前由模型按截图和页面文字检查；
  不满足直接阻断，不执行步骤，报告展示证据。
- 新增依赖用例：编辑器从本用例集选择一条依赖；批次必须包含完整依赖链，按拓扑排序强制逐条执行；
  依赖未通过时依赖方直接阻断，不启动浏览器。
- 新增批量执行：用例集卡片 play 按钮 → 勾选用例弹窗 → 并行 2 条或逐条执行。
- 新增统一执行页：顶部用例集概况 + 左侧本次用例卡 + 右侧选中用例步骤，单条/批量共用一套模板。
- 新增批次表、批次进度聚合、`重跑失败项`（失败项及因依赖失败被阻断的用例，用当前用例内容）。
- 调度从全局锁改为 FIFO 队列 + 2 个 worker；数据库 v4 自动迁移，升级前自动备份。
- 新增 SQLite 落库：用户、会话、设置、用例集、用例、步骤、运行记录、步骤快照。
- 新增注册/登录/退出和 30 天会话；所有数据按用户隔离，别人的资源一律 404。
- 新增用例集与用例管理页面：新建、重命名、删除（软删除）、步骤增删排序。
- 新增「系统设置」页：模型接口地址、API Key、模型名称、是否支持图片；
  Key 只写不读，接口只返回末四位；带「测试连接」。
- 报告和截图改为登录鉴权 + 归属校验，不再是公开静态目录。
- 旧版「填地址 + 步骤直接跑」页面暂停使用，旧文件归档在 `prototype/legacy-quick.html`。
- 原有执行引擎（Playwright + 两段提示词 + 断言纠正）保持不变。

## 能力

| 能力 | 说明 |
| --- | --- |
| 点击 | 包括忽略 DOM 事件的按钮 |
| 按文字点击 | 文字可见但未进入元素列表的 `div`/`span` 按钮可直接按文字点击 |
| 输入 | 用 `fill` 一次填完，不会漏字 |
| 下拉选择 | 单选、按 value 选、容忍不间断空格；多选暂未合并为一次动作 |
| 鼠标悬停 | 元素被替换也能触发 |
| 滚动到元素 | 只滚到可视区域，不触发点击 |
| 拖拽 | 按住元素分段移动再松开，模拟人工节奏 |
| 图标按钮 | 识别 lucide 图标（加号/减号/删除/购物车等），无文字按钮也能定位；`click_text("+")` 有图标兜底 |
| 按数值条件点击 | 带可读数值的进度条/倒计时到指定值时代码轮询并立即点击，不靠截图追 |
| 按键 / 滚动 / 等待 | 常规操作 |
| 浏览器原生弹窗 | 记录内容，按步骤意图决定确定或取消，链式弹窗也能处理 |
| 新标签页 | 识别、记录地址、截图，断言时作为证据 |
| 视觉细微变化 | 聚焦环、颜色深浅等变化 |
| 自动定位视图 | 按步骤描述里的关键词滚动到相关区域 |
| 网络抖动 | 自动重试 3 次，间隔 3 秒、6 秒 |
| 阻断检测 | 超时、连续相同动作、轮数用完、页面报错、跳登录页 |
| 验证码检测 | 识别滑动拼图/人机验证页面，直接标记环境阻断，不尝试破解 |
| 访问限制检测 | 识别“访问暂时受限 / 触发安全防护 / 请求过于频繁”等风控页，直接停止整条运行 |
| 测试登录态 | 多套 Cookie/localStorage，按用例注入；按域名/origin 校验作用域 |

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

首次启动后：

1. 打开 <http://127.0.0.1:8000>，注册一个账号。
2. 点右上角头像 →「系统设置」。
3. 填接口地址（写到 `/chat/completions` 这一层）、API Key、模型名称，点「测试连接」再保存。

配置按用户存在 `data/app.db` 的 `user_settings` 表里，接口不回传完整 Key。

环境变量仍然可用，作为"没在页面上配置过"时的兜底：

```powershell
$env:LLM_BASE_URL = "https://api.deepseek.com/chat/completions"
$env:LLM_API_KEY  = "你的 key"    # 也兼容 $env:DEEPSEEK_API_KEY
$env:LLM_MODEL    = "deepseek-flash"
$env:LLM_SUPPORTS_VISION = "true"
```

也可以把项目根目录的 `.env.example` 复制成 `.env` 再填，启动时自动加载（`.env` 已在 `.gitignore` 里，不会被提交）；已经 export 的环境变量优先。

> 模型必须支持图片输入，否则「看截图判断」的核心思路失效。`deepseek-flash` 支持 text + image。
> 本地网关（如 Ollama）不需要 Key 时，可以把 Key 留空，只填地址和模型名。

> Key 归属规则：用户在设置页保存过接口地址后，只会使用该用户自己保存的 Key；
> 部署级 `LLM_API_KEY` 只配环境变量里的默认地址，不会跟着用户自定义地址走。

## 启动

```powershell
.\.venv\Scripts\python.exe run.py
```

打开 <http://127.0.0.1:8000>，会进入登录页；没有账号就先注册。

首次使用顺序：

1. 注册 / 登录。
2. 首页点「用例集管理」→ 新建用例集（填被测地址）。
3. 进集 → 新建用例 → 写步骤和预期。
4. 右上角头像 →「系统设置」配置模型（只需一次）。
5. 用例编辑页点「运行」，跳到执行页看进度；跑完点「打开报告」。
   也可以在用例集卡片点 play，勾选多条用例并行/逐条执行。

> 数据库升级（当前 v4）会自动备份到 `data/app.db.bak-v<旧版本>-<时间戳>`，迁移失败可直接用备份恢复。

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

## 登录态管理（多套账号/环境）

首页 →「登录态管理」，或直接打开 `/login-state`。

1. 填名称（如「测试-管理员」）和登录地址；
2. 点「打开登录页」，**这台机器上会弹出一个 Chromium 窗口**；
3. 在窗口里自己完成登录（账密、短信、SSO 都行）；
4. 回页面点「我已登录，保存登录态」；
5. 保存的是 Cookie + localStorage，加密后写入 `login_states` 表，最多 10 套；
6. 用例编辑页打开「使用登录态」，选择对应账号/环境。

部署在**无桌面的 Linux 服务器/云服务器**时，服务器弹不出浏览器，改用「导入 Cookie」：

1. 在你自己的电脑浏览器里登录目标站点；
2. F12 → Network → 任意请求 → Request Headers → `Cookie`，复制整行；
3. 回「登录态管理」点「导入 Cookie」，填名称、登录地址，粘贴 Cookie 行；
4. 服务端按登录地址的域名构造登录态，加密落库，页面不回显 Cookie；
5. 用例里照常选择这套登录态。

> 带 `__Secure-` / `__Host-` 前缀的 Cookie 必须用 `https://` 地址；导入接口只接受单行 Cookie 请求头，粘贴 `Set-Cookie` 会报错。

URL 作用域：
- Cookie 按域名匹配（`app.test.com` 能用 `.test.com` 的 Cookie）；
- localStorage 按 `scheme://host:port` 精确匹配；
- 完全无交集不允许开启；只覆盖一部分时给警告；
- 运行前还会再校验一次，不匹配直接阻断。

> 捕获必须运行在有桌面的 Windows 会话里；作为 Windows 服务/无桌面运行，或部署到远程 Linux 时，
> 用户看不到服务器弹出的窗口，这条路径不可用，请用上面的「导入 Cookie」。
>
> 加密密钥优先读 `LOGIN_STATE_KEY`；没有时自动生成 `data/login_state.key`。
> 密钥丢失后旧登录态无法解密，需要重新登录保存。接口和日志都不会回显 Cookie 值。
> 导入的 Cookie 等同于登录凭证：页面通过 HTTPS 提交，服务端 Fernet 加密落库；公网部署必须上 HTTPS。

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
10. 如果入口文字在页面上能看到、但不在元素列表里，系统会用 `click_text` 按文字点击。
   这类入口常见于 `div`/`span` 自定义按钮，比如「登录注册」。

## 工作流程

```
点运行 → 起跑 → 执行（截图 → 模型出动作 → 代码执行 → 再截图）→ 断言 → 写库 → 看报告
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
| `click_text` | 按可见文字点击非标准按钮 | `text` |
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

## 本地自测沙箱

`/sandbox` 是给执行器自己用的静态控件页，覆盖点击、输入、下拉、悬停、拖拽、
按数值条件点击、弹窗、新标签页、动态 DOM 和 canvas，每个控件旁边有确定的「状态文本」可以直接断言。
新建用例集时把被测地址填成 `http://127.0.0.1:8000/sandbox` 就能拿它自测。

- 主场景：<http://127.0.0.1:8000/sandbox>
- 特殊场景：`?scene=captcha`（验证码）、`?scene=error`（系统繁忙）、
  `?scene=login`（登录跳转）、`?scene=delayed`（白屏 2 秒）、
  `?scene=dynamic`（元素频繁增删）、`?scene=tab`（新标签页内容）
- 回归用例：`testcases/sandbox_cases.json`（39 条，6 组），说明见 `testcases/sandbox_cases.md`；
  附带的 `testcases/run_sandbox_cases.py` 面向旧版 `/api/runs`，新版下未接入，只作回归素材

## 测试用例集

`testcases/` 下附带一套针对 UI Test Automation Playground 的用例，共 79 条，
覆盖首页和 29 个练习页面，包含 Excel、Markdown 和 JSON。

- 用例说明：[testcases/README.md](testcases/README.md)
- 主交付物：`testcases/UITAP测试用例.xlsx`
- 重新生成：`python testcases/build_cases.py`

> 它们现在不会直接提交给 `/api/runs`（旧接口已下线），主要作为写用例和后续导入功能的素材。

## 代码结构

| 文件 | 职责 |
| --- | --- |
| `app/db.py` | SQLite 连接、建表、事务 |
| `app/repo.py` | 数据访问层；每个查询都带 `owner_id`，含批次聚合 |
| `app/security.py` | PBKDF2 密码哈希、会话令牌 |
| `app/auth.py` | 注册 / 登录 / 退出 / 当前用户 |
| `app/settings_store.py` | 每用户模型配置，Key 掩码与来源判断 |
| `app/api_cases.py` | 用例集 / 用例接口 |
| `app/api_login_states.py` | 登录态 CRUD、headed 捕获接口 |
| `app/api_settings.py` | 设置读写、模型连接测试 |
| `app/api_runs.py` | 创建运行、查进度、最近运行 |
| `app/login_state.py` | URL 规范化、Cookie/localStorage 作用域匹配、storage_state 摘要 |
| `app/login_state_crypto.py` | 登录态 Fernet 加密/解密与密钥文件 |
| `app/login_capture.py` | 本机 headed Chromium 捕获会话、超时/关闭清理 |
| `app/pages.py` | 页面登录守卫、运行产物鉴权 |
| `app/config.py` | 兜底默认值与执行阈值 |
| `app/browser.py` | 启动浏览器、截图、读页面、执行动作，支持注入 storage_state |
| `app/llm.py` | 决定动作、判断预期两套提示词 |
| `app/agent.py` | 单步骤动作循环 + 阻断判断 |
| `app/runner.py` | FIFO 队列 + 2 worker；登录态注入、依赖检查、逐条推进、出报告 |
| `app/report.py` | 生成 HTML 报告 |
| `app/main.py` | 应用入口、路由装配、启动恢复 |
| `static/*.html` | 登录、首页、用例集、用例、编辑、登录态、设置、统一执行页 |
| `static/sandbox.html` | 本地自测沙箱（7 个场景） |
| `static/app.css` | 设计系统与全部页面样式 |
| `static/common.js` | 顶栏、请求封装、Toast、弹窗、状态工具 |
| `testcases/sandbox_cases.json` | 沙箱回归用例 |
| `run.py` | 本地启动入口（Windows 上自动避开 reload 坑） |

## 接口

完整契约见 [docs/API约定.md](docs/API约定.md)。核心几组：

```http
POST /api/auth/register|login|logout
GET  /api/auth/me

GET  /api/sets
POST /api/sets
GET  /api/sets/{id}/cases
POST /api/sets/{id}/cases

GET  /api/cases/{id}
PUT  /api/cases/{id}
POST /api/cases/{id}/runs

POST /api/sets/{id}/runs          # 批量执行
GET  /api/batches/{batch_id}
POST /api/batches/{batch_id}/rerun

GET  /api/runs/{run_id}
GET  /api/settings
PUT  /api/settings
POST /api/settings/test

GET    /api/login-states
POST   /api/login-states/captures
GET    /api/login-states/captures/{id}
POST   /api/login-states/captures/{id}/save
DELETE /api/login-states/captures/{id}
PUT    /api/login-states/{id}
DELETE /api/login-states/{id}
```

运行创建后返回 `run_id` 或 `batch_id`，前端每 1.5 秒轮询进度；
报告地址是 `/runs/{run_id}/report.html`，需要登录且只能看自己的。

## 自测

接口层（不需要浏览器）：

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_api tests.test_review_fixes tests.test_login_state_import tests.test_scheduler -v
```

端到端（会真的开浏览器，用一个本地假模型网关，不消耗真实 Key）：

```powershell
.\.venv\Scripts\python.exe tests\e2e_smoke.py
# 批量执行：先起 tests/run_fake_model.py 和一句独立测试库的服务
.\.venv\Scripts\python.exe tests\batch_e2e.py
# 前置条件/依赖阻断
.\.venv\Scripts\python.exe tests\precondition_e2e.py
# 登录态捕获、加密、注入、缺失阻断（需要本机桌面会话）
.\.venv\Scripts\python.exe tests\login_state_e2e.py
# iframe 验证码识别 + 整条运行停止
.\.venv\Scripts\python.exe tests\captcha_e2e.py
# 访问受限/安全防护页 + 整条运行停止
.\.venv\Scripts\python.exe tests\access_block_e2e.py
# 纯图标加号识别与 click_text 兜底（真实站点）
.\.venv\Scripts\python.exe tests\icon_plus_e2e.py
```

看界面设计：打开 `prototype/index.html` 或看 [docs/UI设计规范.md](docs/UI设计规范.md)；
正式页面截图在 [docs/screenshots](docs/screenshots)。

## 已知边界

- 单机单进程：默认 2 个 worker 并行，可用 `MAX_PARALLEL_RUNS` 调整；`HEADLESS=false` 时强制单并发
- SQLite 单文件，适合单机 / 小团队；多实例部署要换 Postgres + 队列
- 批次最多 20 条用例；等待队列上限 100，超过直接拒绝
- 有前置依赖时批次强制逐条执行，不能并行
- 依赖只在**同一批次**内生效：依赖用例必须一起勾选、先执行成功；不读历史批次
- 页面条件检查是模型判断，不确定一律判不满足；登录态开关只注入已保存的 Cookie/localStorage，
  不会自动完成登录，也不会复用其他用例的浏览器会话
- 一条用例第一版只支持一个直接依赖
- 运行开始后不能取消单条，只能等批次跑完或进程退出
- 升级前 `runs/` 下的历史报告仍然留在磁盘上，但没有用户归属，未导入数据库，页面里看不到；
  需要的话可以单独做一次导入
- API Key 明文存放在本机 `data/app.db`（密码本身是哈希，Key 需要能还原去调用模型）；
  建议限制目录权限、服务只监听内网，后续可接系统密钥库
- 没有找回密码 / 邮箱验证；内网自用开放注册
- 不支持文件上传（浏览器安全限制）
- 不穿透 Shadow DOM / iframe
- `prompt` 弹窗只能提交空值
- 原生弹窗截图拍不到，只有文字记录
- 新标签页只记录地址和截图，不会切过去继续操作
- 登录态捕获必须在本机有桌面的 Windows 会话里运行；远程/服务化部署看不到弹窗，需要另做导入
- 登录态注入不等于浏览器会话共享：每个 run 仍是全新 context，只是带着 Cookie/localStorage；
  同一账号并行跑多条用例，业务数据仍可能互相影响
- Cookie 会过期；平台不自动续期，失效后由页面前置条件或步骤失败暴露
- 加密密钥丢失后，已保存的登录态无法解密，只能重新登录保存
- 一条用例只能使用一套登录态，不能在中途切换账号；跨角色流程请拆成两条用例 + 依赖
- 多选下拉框暂未合并为一次动作
- `click_when` 依赖可读的 DOM 数值，canvas/图片型进度条不支持
- 点击后页面毫无变化的按钮，无法仅凭截图证明「点击成功」
- 不自动破解滑块/图形验证码；检测到验证码会直接标记环境阻断，并停止当前运行的后续步骤
- 任何步骤被阻断（验证码、风控、超时、连续无效动作、模型调用失败）都会停止当前运行的后续步骤，
  避免用不确定的页面状态继续跑出误导性的“通过”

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

滑动拼图、人机验证、访问暂时受限/安全防护属于目标站点的安全控制或风控，不适合自动破解。
系统会检查主页面和 iframe 的可见文字/iframe 地址，也会识别“访问暂时受限”“触发了安全防护”
等风控文案；命中后当前步骤标记为环境阻断，**整条运行立即停止**，剩余步骤标记为跳过。

当前执行器**不内置**暂停、人工继续或会话复用。需要在验证码之后继续的用例，
请改用测试环境的固定验证码/白名单，或先在外部处理好验证码再重跑。

**PowerShell 提示 `Activate.ps1` 未数字签名**

不用激活虚拟环境，直接用 `.\.venv\Scripts\python.exe` 执行命令即可。
确实想激活，可以只对当前窗口放开：

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## 目录说明

```
data/app.db              用户、会话、设置、用例、运行记录、加密登录态（备份复制这一个文件）
data/login_state.key     登录态加密密钥（没有配置 LOGIN_STATE_KEY 时自动生成）
runs/<运行号>/           每次运行的截图和报告
  start.png
  step_1/
    before.png
    round_1.png
    after.png
  report.html
docs/                    设计规范、API 约定
prototype/               已确认的可点原型（不参与线上）
```

`runs/<运行号>/` 可以直接打包发给别人，报告里的截图使用相对路径。
`.runtime-tmp/` 是 Playwright/Chromium 的临时目录，可以随时删除。

## 安全提示

- 不要把 `data/app.db` 提交到公开仓库；里面可能有 API Key 和被测页面截图。
- 测试登录态（Cookie/localStorage）用 Fernet 加密后存 `login_states.state_encrypted`，
  密钥在 `LOGIN_STATE_KEY` 或 `data/login_state.key`；备份数据库时要把密钥一起备份，
  但不要和数据库一起发给别人。
- 密码用 PBKDF2-SHA256 加盐哈希；API Key 需要发给模型网关，只能可逆存储，
  接口侧永远不返回完整 Key。
- 上公网前至少做三件事：HTTPS（`SESSION_COOKIE_SECURE=true`）、限制注册、
  给 `data/` 和 `runs/` 做目录权限与定期备份。
- 反向代理必须把原始 Host（含端口）转发给应用，Nginx 用 `$http_host`；
  用 `$host` 会丢掉端口，8080 入口的所有写请求会被同源校验拒绝。
- 服务端会主动打开用户填的 URL，这是标准 SSRF 面；内网自用也要限制可访问网段，
  不要把它暴露给不可信用户。
