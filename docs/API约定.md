# API 约定 v1（前后端冻结版）

> 所有接口前缀 `/api`，请求与响应均为 JSON（`Content-Type: application/json`）。
> 鉴权用 HttpOnly Cookie `sid`；同源请求浏览器会自动携带。
> 错误统一返回 `{"detail": "中文错误说明"}`，HTTP 状态码 400/401/404/409/500。
> 时间统一为 UTC ISO 字符串（如 `2026-12-05T06:30:00+00:00`），前端转本地时间显示。

---

## 1. 页面路由（服务端守卫）

| 路由 | 页面 | 未登录 |
| --- | --- | --- |
| `/login` | 登录/注册 | 可访问；已登录 302 `/home` |
| `/home` | 首页 | 302 `/login?next=/home` |
| `/sets` | 用例集列表 | 同上 |
| `/sets/{set_id}` | 某集下的用例列表 | 同上 |
| `/editor/{case_id}` | 用例编辑/运行 | 同上 |
| `/login-state` | 登录态管理（多套账号/环境） | 同上 |
| `/settings` | 系统设置 | 同上 |
| `/runs/{run_id}` | 运行详情 | 同上 |
| `/quick` | 快速检测（后续接入，先 302 `/home`） | 同上 |

静态资源统一在 `/static/*`（公开，不含数据）。

---

## 2. 认证

### POST `/api/auth/register`
```json
{ "username": "zhangsan", "nickname": "张同学", "password": "123456" }
```
- 用户名 3–20 位，`[A-Za-z0-9_]+`，唯一（不区分大小写）。
- 昵称选填，≤20 字；密码 ≥6 位。
- 成功：200，写 Cookie，返回：
```json
{ "user": { "id": 1, "username": "zhangsan", "display_name": "张同学" } }
```
- 失败：400 `"这个用户名已经有人用了"`。

### POST `/api/auth/login`
```json
{ "username": "zhangsan", "password": "123456" }
```
- 成功同上；失败 401 `"用户名或密码不对，再试一次。"`（不区分哪一项错）。

### POST `/api/auth/logout`
- 200 `{ "ok": true }`，同时清 Cookie。

### GET `/api/auth/me`
```json
{
  "user": { "id": 1, "username": "zhangsan", "display_name": "张同学" },
  "settings_configured": true
}
```
- 未登录：401 `"未登录"`。前端收到 401 跳 `/login?next=<当前地址>`。

---

## 3. 系统设置

### GET `/api/settings`
```json
{
  "llm_base_url": "https://api.deepseek.com/chat/completions",
  "llm_model": "deepseek-flash",
  "llm_supports_vision": true,
  "api_key_set": true,
  "api_key_hint": "••••••wxyz",
  "api_key_source": "user",
  "has_stored_key": true,
  "source": "database",
  "max_action_rounds": 8,
  "max_step_seconds": 120,
  "headless": true
}
```
- **永远不返回完整 key**。`source`：`database` / `env` / `default`，前端显示"当前使用：本地设置 / 环境变量 / 默认值"。
- `api_key_source`：`user`（用户自己保存的 Key）/ `env`（部署环境变量，**不回显末四位**）/ `none`。
- Key 归属：用户保存过自定义 `llm_base_url` 后，只使用自己保存的 Key；环境变量 Key 只配环境变量/默认地址，不会跟着自定义地址走。
- 执行参数是只读展示，来自服务端 `app/config.py` 与环境变量。
- 未配置 key 时 `api_key_set=false`，`api_key_hint=""`。

### PUT `/api/settings`
```json
{
  "llm_base_url": "https://api.deepseek.com/chat/completions",
  "llm_model": "deepseek-flash",
  "llm_supports_vision": true,
  "api_key": "sk-xxxx",
  "clear_api_key": false
}
```
- `api_key` 为空或不传 = 保持原值；`clear_api_key=true` = 清空。
- 改了 `llm_base_url` 又没重新填 `api_key` 时返回 400：旧 Key 不能自动带到新地址。
- 校验：base_url 必须 `http(s)://`；model 非空；key 不校验格式。
- 成功返回同 GET。

### POST `/api/settings/test`
```json
{
  "llm_base_url": "https://api.deepseek.com/chat/completions",
  "llm_model": "deepseek-flash",
  "llm_supports_vision": true,
  "api_key": "sk-xxxx"
}
```
- 用当前表单值发一次最小请求。`api_key` 为空时，只允许使用：
  该用户保存在同一 `llm_base_url` 下的 Key，或地址恰好等于部署默认地址时的环境变量 Key。
  用户把地址改到别处时，不会带上环境变量 Key。
- 成功：`{ "ok": true, "latency_ms": 820 }`
- 失败：400 `{ "detail": "连接失败：模型接口返回 401：..." }`

---

## 4. 用例集

### GET `/api/sets`
```json
[
  {
    "id": 1,
    "name": "登录与账号",
    "description": "登录、注册、退出三条主流程。",
    "url": "https://demo.example.com",
    "case_count": 3,
    "updated_at": "2026-12-05T06:30:00+00:00",
    "last_run": { "status": "pass", "finished_at": "2026-12-05T06:40:00+00:00" }
  }
]
```
- 按 `updated_at` 倒序；`last_run` 为该集下最近一条运行，可为 `null`。
- `status`：`queued` / `running` / `done` 的汇总结果在 `last_run.status` 里用 `pass|fail|blocked`，无运行则 null。

### POST `/api/sets`
```json
{ "name": "登录与账号", "description": "", "url": "https://demo.example.com" }
```
- 名称必填 ≤40；描述 ≤200；地址可为空，填了必须 http(s)://。
- 成功 200 返回集合对象（同上单项）。

### PATCH `/api/sets/{set_id}`
```json
{ "name": "登录与账号（改）", "description": "...", "url": "..." }
```
- 只传要改的字段；返回集合对象。

### DELETE `/api/sets/{set_id}`
- 软删除，连同其下用例。返回 `{ "ok": true }`。别人的集返回 404 `"没有找到这个用例集"`。

---

## 5. 用例

### GET `/api/sets/{set_id}/cases`
```json
{
  "set": {
    "id": 1,
    "name": "登录与账号",
    "description": "登录、注册、退出三条主流程。",
    "url": "https://demo.example.com",
    "case_count": 3,
    "updated_at": "..."
  },
  "cases": [
    {
      "id": 101,
      "name": "登录成功",
      "url": "",
      "step_count": 2,
      "updated_at": "...",
      "precondition": "页面已经登录",
      "depends_on_case_id": 102,
      "depends_on_case_name": "创建账号",
      "dependency_missing": false,
      "login_state_id": 3,
      "login_state_name": "测试-管理员",
      "login_state_missing": false,
      "login_state_compatible": true,
      "login_state_warning": "",
      "login_state_reason": "",
      "last_run": { "id": "20261205_143001_ab12", "status": "pass", "finished_at": "..." }
    }
  ]
}
```
- `last_run.status` 取值：`pass|fail|blocked|failed|running|queued`，无运行为 null。

### POST `/api/sets/{set_id}/cases`
```json
{ "name": "登录成功" }
```
- 名称必填 ≤60；创建后步骤为空。返回：
```json
{ "id": 101, "set_id": 1, "name": "登录成功", "url": "", "steps": [] }
```

### GET `/api/cases/{case_id}`
```json
{
  "id": 101,
  "set_id": 1,
  "name": "登录成功",
  "url": "",
  "precondition": "页面已经登录",
  "depends_on_case_id": 102,
  "login_state_id": 3,
  "dependency": {
    "case_id": 102,
    "name": "创建账号",
    "step_count": 2,
    "exists": true,
    "last_run": { "id": "...", "status": "pass", "finished_at": "..." }
  },
  "login_state": {
    "id": 3,
    "name": "测试-管理员",
    "login_url": "https://test.example.com/login",
    "status": "ready",
    "exists": true,
    "compatible": true,
    "warning": "",
    "reason": "",
    "domains": ["example.com"],
    "origins": ["https://app.example.com"]
  },
  "dependency_chain": [
    { "case_id": 102, "name": "创建账号" },
    { "case_id": 103, "name": "打开注册页" }
  ],
  "set": {
    "id": 1,
    "name": "登录与账号",
    "url": "https://demo.example.com"
  },
  "steps": [
    { "desc": "打开登录页，输入正确的用户名和密码", "expect": "页面提示登录成功，并跳转到首页" }
  ],
  "last_run": { "id": "20261205_143001_ab12", "status": "pass", "finished_at": "..." }
}
```

### PUT `/api/cases/{case_id}`
```json
{
  "name": "登录成功",
  "url": "",
  "precondition": "页面已经登录",
  "depends_on_case_id": 102,
  "steps": [
    { "desc": "打开登录页", "expect": "页面正常显示" },
    { "desc": "输入账号密码", "expect": "登录成功" }
  ]
}
```
- `precondition`：自然语言，≤300 字，可为空。
- `depends_on_case_id`：同用例集内的其他用例 id，可为 null；不能依赖自己；不能形成环；依赖用例必须未删除。
- `login_state_id`：当前用户的登录态 id，可为 null；开启后执行前注入 Cookie/localStorage；登录态必须已保存且域名/origin 覆盖用例有效地址。
- 违反规则返回 400 `detail`。
- 整体保存：步骤按数组顺序覆盖。名称必填 ≤60；步骤 `desc` 必填，`expect` 可空；最多 50 步。
- 返回同 GET（不含 `last_run` 亦可）。

### DELETE `/api/cases/{case_id}`
- 软删除，返回 `{ "ok": true }`。

---

## 5A. 登录态管理

> 登录态属于当前用户，最多 `LOGIN_STATE_MAX`（默认 10）套；保存的是 Playwright `storage_state`（Cookie + localStorage），加密落库，任何接口都不返回 Cookie 值。

### GET `/api/login-states?url=<可选>`
- 返回当前用户的登录态摘要：
```json
{
  "items": [
    {
      "id": 3,
      "name": "测试-管理员",
      "login_url": "https://test.example.com/login",
      "domains": ["test.example.com"],
      "origins": ["https://app.example.com"],
      "cookie_count": 12,
      "origin_count": 1,
      "is_default": true,
      "status": "ready",
      "created_at": "...",
      "updated_at": "...",
      "last_used_at": "..."
    }
  ],
  "count": 1,
  "max": 10
}
```
- 传 `url` 时每项额外带 `compatible`、`cookie_match`、`origin_match`、`warning`、`reason`。
- 匹配规则：Cookie 域名等于 host 或是 host 的父域；localStorage 的 origin 精确匹配。完全无交集 `compatible=false`。

### POST `/api/login-states/import`
从浏览器复制出来的 `Cookie:` 请求头导入登录态，不需要服务器有桌面/浏览器。
```json
{
  "name": "测试-管理员",
  "login_url": "https://test.example.com/login",
  "cookie_header": "session=...; token=...",
  "is_default": false
}
```
- `login_url` 只用来确定 Cookie 的 host；Cookie 按 host-only、`path=/`、`Secure`（https 时）、`SameSite=Lax` 构造；`__Secure-`/`__Host-` 前缀视为 HttpOnly，其余保持非 HttpOnly，避免站点前端用 JS 读 Cookie 时行为不一致。
- `cookie_header` 必须是单行 Request Headers 里的 `Cookie:`（可以带 `Cookie:` 前缀）；粘贴 `Set-Cookie` 会 400。
- 带 `__Secure-` / `__Host-` 前缀的 Cookie 如果 `login_url` 不是 https，400。
- 单次最多 50 个 Cookie、请求头最多 16KB。
- 成功返回 profile 摘要；服务端 Fernet 加密后落库，任何接口都不返回 Cookie 值。
- 同名 400；超过 `LOGIN_STATE_MAX` 400。

### POST `/api/login-states/captures`
启动一个 **headed Chromium** 窗口打开登录地址。

> 仅适合有桌面的 Windows/Ubuntu Desktop；无头 Linux 服务器（云服务器常见）无法打开这个窗口，请改用上面的 `/import`。
```json
{ "name": "测试-管理员", "login_url": "https://test.example.com/login", "profile_id": null }
```
- 新建时 `name/login_url` 必填；重新登录已有 profile 时传 `profile_id`。
- 成功后返回：
```json
{ "id": "capture-token", "status": "waiting", "login_url": "...", "name": "...", "profile_id": null, "elapsed": 1.2, "timeout": 600 }
```
- 同一用户同时只能有一个捕获窗口；有窗口时 409。
- 服务端无桌面会话/浏览器打不开时 400。

### GET `/api/login-states/captures/{capture_id}`
- 返回捕获状态：`waiting` / `saving` / `saved` / `closed` / `expired` / `cancelled`。
- 只允许创建者查询。

### POST `/api/login-states/captures/{capture_id}/save`
```json
{ "is_default": false }
```
- 用户确认已登录后调用；服务端读取 `storage_state`、校验至少有一个 Cookie/origin、加密、创建或更新 profile。
- 成功返回 profile 摘要；如果什么都没抓到返回 400，不创建。
- 保存后浏览器自动关闭。

### DELETE `/api/login-states/captures/{capture_id}`
- 取消捕获并关闭浏览器。

### PUT `/api/login-states/{state_id}`
```json
{ "name": "测试-管理员2", "is_default": true }
```
- 改名或设为默认；同名 400。

### DELETE `/api/login-states/{state_id}`
- 删除登录态；该用户有启用它的用例时 400，detail 里带引用数量。
- 默认项删除后自动把最近更新的一套设为默认。

## 6. 运行

### POST `/api/cases/{case_id}/runs`
- 无请求体。用当前保存的用例内容创建一次运行（快照步骤）。
- 前置校验：
  - 用例没有步骤 → 400 `"这条用例还没有步骤，先加一步再运行"`
  - 用例和用例集都没填地址 → 400 `"先填被测地址再运行"`
  - 没配置模型 → 400 `"请先在系统设置里配置模型服务"`
- 成功：202 `{ "run_id": "20261205_143001_ab12" }`，执行在后台串行进行。

### GET `/api/runs/{run_id}`
```json
{
  "id": "20261205_143001_ab12",
  "status": "running",
  "result": "",
  "url": "https://demo.example.com",
  "set_id": 1,
  "case_id": 101,
  "batch_id": null,
  "set_name": "登录与账号",
  "case_name": "登录成功",
  "total": 2,
  "current": 1,
  "current_desc": "打开登录页，输入正确的用户名和密码",
  "error": "",
  "summary": null,
  "precondition": {
    "text": "页面已经登录",
    "dependency": {
      "case_id": 102,
      "case_name": "创建账号",
      "run_id": "20261205_143000_ab12",
      "status": "passed",
      "reason": ""
    },
    "login_state": {
      "id": 3,
      "name": "测试-管理员",
      "status": "used",
      "reason": ""
    },
    "check": {
      "met": true,
      "reason": "页面右上角显示当前用户名",
      "evidence": "截图右上角出现“张同学”和退出按钮"
    },
    "met": true,
    "blocked_reason": ""
  },
  "login_state": { "id": 3, "name": "测试-管理员" },
  "created_at": "...",
  "started_at": "...",
  "finished_at": null,
  "duration": 12.3,
  "report_url": "",
  "steps": [
    {
      "position": 1,
      "desc": "打开登录页，输入正确的用户名和密码",
      "expect": "页面提示登录成功，并跳转到首页",
      "status": "running",
      "duration": null,
      "blocked_reason": "",
      "assert": null,
      "before_url": "/runs/20261205_143001_ab12/step_1/before.png",
      "after_url": ""
    }
  ]
}
```
- `status`：`queued` / `running` / `done` / `failed`。
- `result`：未结束为 `""`；结束后 `pass` / `fail` / `blocked`。
- `batch_id`：批量执行时非空；单条运行为 null。
- `precondition`：没有前置条件和依赖时为 null；否则：
  - `text`：自然语言前置条件；
  - `dependency`：本批次内被依赖的用例运行情况，`status` 为 `passed|failed|running|missing`；
  - `check`：页面前置条件检查结果，未检查为 null；
  - `met`：整体是否满足；
  - `blocked_reason`：不满足时的中文原因。
- 前置不满足时：`status=done`、`result=blocked`，所有步骤 `status=skipped`，不会启动浏览器或不会执行步骤。
- 步骤 `status`：`pending` / `running` / `pass` / `fail` / `blocked`。
- `summary` 完成后为 `{ "total": 2, "pass": 2, "fail": 0, "blocked": 0, "skipped": 0 }`。
- `report_url` 完成后为 `/runs/<id>/report.html`。
- `assert` 结构与报告一致：`{ "pass": bool, "reason": "...", "requirements": [{ "item": "...", "met": true, "evidence": "...", "corrected": false }] }`。
- 前端 `queued/running` 时每 1.5 秒轮询一次；`done/failed` 停止。

### GET `/api/cases/{case_id}/runs?limit=5`
```json
[
  { "id": "...", "status": "done", "summary": {"pass":2,"fail":0,"blocked":0,"skipped":0,"total":2}, "created_at": "...", "report_url": "/runs/.../report.html" }
]
```
- 用于编辑页显示"最近运行"。可选实现。

### 运行产物
- 报告与截图：`/runs/{run_id}/report.html`、`/runs/{run_id}/step_1/before.png` 等。
- 需要登录，且只能看自己的运行；别人的返回 404。

---

## 7. 批量执行

### POST `/api/sets/{set_id}/runs`
```json
{
  "case_ids": [101, 102],
  "mode": "parallel"
}
```
- `mode`：`parallel`（默认）或 `serial`。**只要勾选用例里存在依赖，服务端强制 `serial`**。
- 校验：
  - 用例属于该集、都属于当前用户；
  - 1–20 条；
  - 每条都有步骤；地址（用例覆盖或集地址）非空；模型已配置；
  - **依赖闭包完整**：每条被勾选用例的依赖用例（含链式祖先）也必须在本次 `case_ids` 里，否则 400
    `"缺少前置用例「A」，请一起勾选"`；
  - **不能有环**：否则 400 `"前置依赖有环：A → B → A"`；
  - **登录态可用**：开启登录态的用例，其 profile 必须存在、已保存、域名/origin 覆盖用例地址，否则 400；
  - 单条运行（`POST /api/cases/{id}/runs`）遇到有依赖的用例直接 400
    `"这条用例依赖「A」，请到用例集里批量执行"`。
- 成功：202
```json
{ "batch_id": "20261205_140000_ab12", "run_ids": ["...", "..."], "mode": "serial" }
```
- 失败：400 `detail` 写清楚第几条为什么不能跑；队列满了返回 429 `"前面排队的任务太多了，稍后再试"`。

### GET `/api/batches/{batch_id}`
```json
{
  "id": "20261205_140000_ab12",
  "set_id": 1,
  "set_name": "测试大模型操作能力",
  "url": "https://www.uitestingplayground.com",
  "mode": "parallel",
  "parallelism": 2,
  "created_at": "...",
  "status": "running",
  "result": "",
  "progress": {
    "total": 5, "done": 2, "running": 1, "queued": 2,
    "pass": 1, "fail": 0, "blocked": 0
  },
  "can_rerun_failures": false,
  "cases": [
    {
      "run_id": "20261205_140001_ab12",
      "case_id": 101,
      "case_name": "登录成功",
      "position": 1,
      "precondition": "页面已经登录",
      "depends_on_case_id": 102,
      "depends_on_case_name": "创建账号",
      "status": "done",
      "result": "pass",
      "current": 2,
      "total": 2,
      "current_desc": "",
      "duration": 18.4,
      "error": "",
      "summary": { "total": 2, "pass": 2, "fail": 0, "blocked": 0, "skipped": 0 },
      "report_url": "/runs/20261205_140001_ab12/report.html"
    }
  ]
}
```
- 批次 `status`：`queued` / `running` / `done` / `failed`。
- 批次 `result`：未结束为 `""`；结束后 `pass`（全通过）/ `fail`（任一失败）/ `blocked`（无失败但有阻断）。
- 单条 `status`：运行状态 `queued|running|done|failed`；`result`：`pass|fail|blocked` 或 `""`。
- `can_rerun_failures`：批次已结束且存在 `result=fail` 的用例时为 true。
- 前端轮询这一个接口更新顶部和左侧；右侧选中用例再轮询 `GET /api/runs/{run_id}` 拿步骤。

### POST `/api/batches/{batch_id}/rerun`
- 只把 `result=fail` 的用例重新组成新批次，用**当前用例内容**（失败后可能已经改了用例）。
- 沿用原批次的 `mode`；有依赖时仍然是 `serial`。
- 依赖用例即使上次通过，也会被一起带进新批次，保证“依赖必须同批次先成功”。
- 因依赖失败而被阻断的用例，也会一起加入重跑。
- 成功：202 `{ "batch_id": "...", "run_ids": ["..."], "mode": "serial" }`。
- 无失败项：400 `"这一批没有失败的用例"`；有失败用例已被删除：400 `"有失败用例或它的依赖已被删除，无法重跑"`。

### 执行页路由
| 路由 | 用途 |
| --- | --- |
| `/runs/{run_id}` | 单条执行，渲染同一套三段式执行页 |
| `/batches/{batch_id}` | 批量执行，渲染同一套三段式执行页 |

- 单条执行时左侧仍显示一张用例卡（产品确认）。
- 页面状态：排队/运行/完成都在同一页切换，不跳页。
- 选中的用例写进 URL `?case=<run_id>`；默认选第一条 running，没有则第一条；用户没手动点过时自动跟随 running。
- 顶部信息来自批次或单条 run；左侧来自批次 `cases`（单条时合成一条）；右侧来自 `GET /api/runs/{run_id}` 的 steps。
- 轮询 1.5 秒，页面隐藏暂停。

---

## 8. 前端约定

- 所有请求 `fetch` 默认同源带上 Cookie；不要手动设置 `Authorization`。
- 收到 401：跳 `/login?next=` + `encodeURIComponent(location.pathname + location.search)`。
- 收到 4xx：直接把 `detail` 显示在表单下方或 Toast，不要自己编文案。
- 按钮提交期间 `disabled` + 文案"正在…"，防重复提交。
- 运行页轮询间隔 1500ms；页面隐藏时暂停轮询（`visibilitychange`）。
- 设置页保存后，用返回的 `api_key_hint` 更新输入框 placeholder；`api_key_source=env` 时提示"由环境变量提供"，不要展示末四位。
- 所有页面共用 `static/common.js`：`api()`、`toast()`、`openModal()`、`renderTopbar()`、`requireMe()`。
