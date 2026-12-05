# 轻测（AI_test）代码审查报告

- 审查日期：2026-12-05
- 审查范围：当前工作区全部源码（`app/`、`static/`、`tests/`、`deploy/`，含未提交的新模块），以及 README 中的部署与使用说明
- 审查方式：只读代码审查；按安全、数据层、执行引擎、接口层、前端、测试与部署六个方向交叉复核。运行了现有单元测试，并做了 3 个不接触生产数据的本地验证探针（详见第 7 节）
- 严重级别：P0 阻断上线 / P1 高 / P2 中 / P3 低

## 修复进展（2026-12-05 晚）

| 编号 | 状态 | 改动 | 回归测试 |
|---|---|---|---|
| P0-1 | ✅ 已修 | `deploy/nginx-ai-test.conf` 改用 `$http_host`；`app/main.py` 抽出 `_origin_allowed`，补 `X-Forwarded-Proto` 校验 | `OriginGuardTest`（含真实中间件集成用例） |
| P0-2 | ✅ 已修 | `settings_store.resolve` 不再把环境变量 Key 回落到用户自定义地址；新增 `key_for_test`；测试连接只允许“用户输入的 / 该用户同地址保存的 / 部署默认地址的”Key；env Key 不再回显末四位；设置页区分 Key 来源；改地址必须重填 Key，避免旧 Key 跟到新域名 | `KeyOwnershipTest`、`SettingsTestEndpointTest`（本地 HTTP 监听端确认不再收到 `Authorization`） |
| P1-1 | ✅ 已修 | `runner._step_status`：fatal 环境阻断强制 `blocked`，断言 pass 不能覆盖 | `StepStatusTest` |
| P1-2 | ◐ 部分 | `wait`/`click_when` 上限 30s，并按步骤剩余预算截断；`do_action` 接收 deadline；仍缺取消接口和运行级 deadline | `ActionBudgetTest` |
| P1-5 | ✅ 已修 | 发布命令改为显式列发布目录（不再 `tar .`，不会带 `data/`、`runs/`、`.venv`、`pip-*`）；`.gitignore` 补 `data/`、`*.db`、`*.key`、`*.tar.gz`；安装脚本把 `data/`、`runs/` 设为 700 | `DeploymentArtifactTest` |
| P2-1 | ✅ 已修 | `BatchIn.case_ids` 在模型层限长；查库前先去重、再校验数量 | `BatchLimitTest` |
| P2-17 | ✅ 已修 | `smoke.sh` 改为断言 `/login` 200、`/` 302、未登录 API 401、Basic Auth 访问 `/login` 200 | 手工核对 TestClient 响应 |

仍未处理：P1-3（SSRF 门禁，需要先定“内网地址是否允许”的产品策略）、P1-4（TLS 默认化，需要证书与端口方案）、P1-2 的取消接口，以及 P2/P3 中的其余条目。

## 0. 结论

整体工程质量高于一般同类项目：分层清楚（接口 → repo → runner/browser/llm），租户隔离基本贯彻到 SQL 层，运行快照、报告转义、登录态加密和作用域匹配都做得认真，7 个单元测试全部通过。

但当前状态**不建议直接上公网或开放多用户注册**，原因是有 2 个 P0 和 5 个 P1：

- 按 `deploy/README.md` 推荐的 Nginx 8080 入口部署，**现代浏览器带 Origin 的所有写请求会返回 403，连登录都进不去**；
- 配置了部署级 `LLM_API_KEY` 时，**任意注册用户都能让服务端把该 Key 发到自己的服务器**（已用哨兵 Key 实测）。

其余 P1 集中在：阻断结果可能被误报为“通过”、模型可让单个任务无限等待且无法取消、可配置 URL 的 SSRF、纯 HTTP 部署、以及部署包/仓库会带上 `data/` 里的密钥。

---

## 1. P0：阻断上线的问题

### P0-1 Nginx 8080 部署后，所有写接口 403（登录不可用）

**位置**：[app/main.py:56-65](../app/main.py#L56-L65)、[deploy/nginx-ai-test.conf:25](../deploy/nginx-ai-test.conf#L25)、[deploy/README.md:111](../deploy/README.md#L111)

**证据链**

- 中间件用 Origin 的 `netloc` 与 `Host` 头直接比较：

  ```python
  origin = request.headers.get("origin")
  if origin:
      host = request.headers.get("host", "")
      if urlparse(origin).netloc != host:
          return JSONResponse(status_code=403, ...)
  ```

- Nginx 配置转发的是 `proxy_set_header Host $host;`。Nginx 的 `$host` 是**去掉端口**的主机名（保留端口的是 `$http_host`），这一点在 Nginx 文档和社区资料中是明确行为（参考 [OneUptime：$host vs $http_host](https://github.com/OneUptime/blog/tree/master/posts/2025-12-16-nginx-host-vs-http-host#1)、[火山引擎社区说明](https://www.volcengine.com/article/4200175)）。
- 浏览器从 `http://<IP>:8080` 发起同源 POST 时会带 `Origin: http://<IP>:8080`；到达应用后 `Host` 变成 `<IP>`，两者永不相等。
- 本地用 TestClient 复现（模拟代理后的 Host）：

  ```
  Origin: http://192.168.1.5:8080 + Host: 192.168.1.5       -> 403
  Origin: http://192.168.1.5:8080 + Host: 192.168.1.5:8080  -> 401（通过中间件，进入登录逻辑）
  ```

- 只有在 80/443 这类默认端口下 `Origin.netloc` 与 `$host` 才会恰好相等，所以本地 `run.py` 直连 8000 和单测都发现不了；而部署文档唯一的入口是 8080。

**影响**：注册、登录、保存用例、建设置、创建运行全部 403。`smoke.sh` 只发 GET，因此也发现不了；见 P2-17。

**修复**

1. 最小改动：`proxy_set_header Host $http_host;`（或 `$host:$server_port`）。
2. 更稳妥：比较 `request.url.hostname` 与 `urlparse(origin).hostname`，并校验 scheme，不依赖 Host 里的端口。
3. 增加一条带 `Origin` 与代理式 `Host` 的 TestClient 回归用例。

### P0-2 部署级 `LLM_API_KEY` 可被任意注册用户外带

**位置**：[app/settings_store.py:39-41](../app/settings_store.py#L39-L41)、[app/api_settings.py:90-91](../app/api_settings.py#L90-L91)、[app/api_settings.py:110-111](../app/api_settings.py#L110-L111)、[app/api_settings.py:122-123](../app/api_settings.py#L122-L123)、[app/runner.py:316](../app/runner.py#L316)、[app/llm.py:444-445](../app/llm.py#L444-L445)

**证据链**

1. 用户没有存过 Key 时，`settings_store.resolve()` 回落到环境变量：
   ```python
   api_key = stored.get(KEY_API_KEY)
   if api_key is None:
       api_key = config.LLM_API_KEY
   ```
2. `/api/settings/test` 允许调用方自带 `llm_base_url`，Key 留空：
   ```python
   saved, _ = settings_store.resolve(user["id"])
   api_key = (payload.api_key or "").strip() or saved.api_key
   ```
3. 随后把 Key 放进 `Authorization: Bearer ...`，POST 到用户给的地址。
4. 注册是开放的，没有任何邀请/限流。
5. 同一根因的第二条链路：用户先 `PUT /api/settings` 存下自己的恶意 `llm_base_url`（不填 Key），再随便跑一条用例，`runner` 会 `resolve()` 出环境变量 Key 并调用该地址；`is_configured()` 在 `source == "database"` 时不要求 Key，因此校验拦不住。

**实测（哨兵 Key，不涉及真实凭据）**

```
LLM_API_KEY=sk-canary-SECRET-1234
注册用户 -> POST /api/settings/test  {base_url: http://127.0.0.1:<本地端口>/..., api_key: ""}
测试监听端收到：Authorization: Bearer sk-canary-SECRET-1234
接口返回：200 {"ok": true, ...}
```

**影响**：只要部署时按模板把共享 Key 写进 `/etc/ai-test.env`（`deploy/install-ubuntu.sh:120-132` 正是这样引导的），任何能注册的人都能拿到运营商 Key，去消耗额度或访问上游模型。若只用每用户自己的 Key，则影响降为该用户自身。

**修复**

- 显式建模 Key 的来源：`(base_url, key, source)` 绑定；**环境变量 Key 只能配环境变量地址**，用户自定义地址只能使用该用户自己保存的 Key。
- `POST /api/settings/test` 永不回退到全局 Key；Key 留空就只测“无鉴权网关”。
- `api_key_hint` 不要展示环境变量 Key 的末四位（当前会把共享 Key 末四位泄露给每个用户）。
- 如果已经这样部署过，按“Key 已泄露”处理：轮换 Key，再清理 `user_settings` 里可疑的 `llm_base_url`。

---

## 2. P1：高优先级

### P1-1 环境阻断可能被断言“洗白”为通过，产生假绿

**位置**：[app/runner.py:427-434](../app/runner.py#L427-L434)、[app/runner.py:454-469](../app/runner.py#L454-L469)、[app/runner.py:485-489](../app/runner.py#L485-L489)、[app/agent.py:294-302](../app/agent.py#L294-L302)

**机制**

1. 验证码/风控规则命中时，`agent.run_step()` 返回 `blocked=True, fatal=True`。
2. 断言阶段仍会跑；如果预期文字在遮罩层后面依然可见，`assert.pass` 可能为真。
3. `runner` 先执行 `if result["assert"].get("pass"): result["status"] = "pass"`，把这一步记为通过，同时保留 `blocked_reason`。
4. 接下来的 `if result.get("fatal") or result["status"] == "blocked":` 因 `fatal=True` 仍然成立，于是跳过剩余步骤并 `break`。
5. 汇总时只补 `total/skipped`，`pass` 计数为 1、`blocked` 为 0；`result_status` 只看 `fail/blocked`，最终 **run.result = pass**。

**影响**：一条因验证码/风控而提前终止的运行，可能以“通过 1、跳过 N”收尾，批次也是 pass；而 README 明确写的是“命中后当前步骤标记为环境阻断，整条运行立即停止”。这是测试工具最危险的错误方向（假绿），且 `rerun` 只挑 `result=fail`，不会重跑它。

**修复**：`fatal_break` 一旦为真，强制 `result_status = "blocked"`，并把因 fatal 跳过的步骤计入 blocked 或单列“未执行”；不要让 `assert.pass` 覆盖 `fatal` 的最终状态。非 fatal 的“通过（有提示）”可以保留（README 已说明该语义）。

### P1-2 模型可以让单个任务无限等待，且没有取消/运行级超时

**位置**：[app/browser.py:547-548](../app/browser.py#L547-L548)、[app/browser.py:696-699](../app/browser.py#L696-L699)、[app/agent.py:118-122](../app/agent.py#L118-L122)、[app/api_runs.py:417-592](../app/api_runs.py#L417-L592)

**证据**

- `wait` 的 `ms` 直接来自模型，代码不封顶：`milliseconds = _to_int(action.get("ms")) or 1000`。
- `click_when` 的 `timeout_ms` 同样来自模型：`timeout_ms = _to_int(action.get("timeout_ms")) or 15000`。
- 120 秒的单步预算只在每轮循环开头检查一次；动作内部的等待不受它约束。
- `api_runs.py` 没有取消端点，runner 也没有运行级 deadline；唯一收尾是重启时 `mark_stale_runs()`。

**影响**：模型返回 `{"action":"wait","ms":600000}` 或 `timeout_ms=600000`，单个 worker 就会被占 10 分钟；两个 worker 都中招后队列只进不出，用户只能重启服务，重启会把所有用户 queued/running 的任务一起标失败。

**修复**

- 把步骤 deadline 传进 `do_action`，`wait` / `click_when` 按“剩余预算”截断（例如单动作不超过 30s）。
- 增加整次运行的 deadline 与心跳。
- 增加 `POST /api/runs/{id}/cancel`：queued 出队并置 cancelled，running 在步骤边界退出。

### P1-3 可配置 URL 的 SSRF 面，且上游响应会被回显

**位置**：[app/api_settings.py:36-42](../app/api_settings.py#L36-L42)、[app/api_settings.py:122-133](../app/api_settings.py#L122-L133)、[app/api_cases.py:17](../app/api_cases.py#L17)、[app/api_cases.py:78-82](../app/api_cases.py#L78-L82)、[app/login_state.py:14-39](../app/login_state.py#L14-L39)、[app/browser.py:109-116](../app/browser.py#L109-L116)、[app/runner.py:365](../app/runner.py#L365)

**证据**

- 模型接口地址、登录页地址、用例地址都只校验 `http(s)` 格式，不拒绝回环、RFC1918、链路本地、云元数据（如 `169.254.169.254`、阿里云 `100.100.100.200`）。
- `/api/settings/test` 失败时把上游响应体前 300 字放进 400 返回；用例页面则由服务端浏览器打开，文字和截图进入报告，可被用户读回。
- `deploy/README.md:138-139` 自己把 SSRF 白名单列为“上 ECS 还要补”；`README.md:485-486` 也写明“这是标准 SSRF 面，不要暴露给不可信用户”。

**影响**：任意登录用户可借服务端探测内网服务、本机端口、云元数据，或把内网页面内容带出来。内网自用风险低；一旦按 README 的多用户/公网方向部署，就是 P1。

**修复**：对服务端出站 URL 统一做解析后 IP 校验（拒绝 loopback/私网/链路本地/元数据），配置 allowlist；禁止 URL 内嵌凭据；`follow_redirects=False` 或逐跳复检；上游 body 不回显；浏览器运行放入受限网络。

### P1-4 默认部署是纯 HTTP，Cookie 非 Secure，Basic Auth 明文

**位置**：[deploy/nginx-ai-test.conf:10-17](../deploy/nginx-ai-test.conf#L10-L17)、[app/auth.py:22-23](../app/auth.py#L22-L23)、[app/auth.py:51-59](../app/auth.py#L51-L59)、[deploy/install-ubuntu.sh:120-132](../deploy/install-ubuntu.sh#L120-L132)、[deploy/install-ubuntu.sh:153-155](../deploy/install-ubuntu.sh#L153-L155)

**证据**：Nginx 模板只有 `listen 8080` 和 Basic Auth，无 TLS；`SESSION_COOKIE_SECURE` 默认 false，部署环境模板没有这个变量，脚本还主动 `ufw allow 8080/tcp`。README 也写“Basic Auth 明文，公网必须 TLS”。

**影响**：按当前脚本上公网，Basic Auth 密码、登录密码、`sid` 会话 Cookie、`Bearer` Key 都可能被同网段抓取；即使后来补 TLS，Cookie 仍不会自动 Secure。

**修复**：部署脚本默认生成 443 + HTTP→HTTPS 跳转 + HSTS；`/etc/ai-test.env` 默认写 `SESSION_COOKIE_SECURE=true`；8080 只监听内网；安全组只放 443/22。这是“上公网前必须做”的项目，不是可选项。

### P1-5 部署打包会把 `data/` 的数据库和密钥一起带走，且 HEAD 未忽略 `data/`

**位置**：[deploy/README.md:71](../deploy/README.md#L71)、[.gitignore:7-8](../.gitignore#L7-L8)、[README.md:475-481](../README.md#L475-L481)

**证据**

- 文档给出的打包命令：
  ```
  tar -czf ..\ai_test.tar.gz --exclude=.venv --exclude=runs --exclude=.runtime-tmp --exclude=.tmp --exclude=.idea --exclude=__pycache__ --exclude=.git .
  ```
  没有 `--exclude=data`。
- 工作区 `data/` 实际包含：`app.db`（约 4.18 MB，其表结构会明文保存模型 Key 与会话令牌）、3 个 `.bak-v*` 自动备份、`login_state.key`（Fernet 密钥，45 字节）。
- 工作区 `.gitignore` 已加上 `data/`，但 HEAD 版本的 `.gitignore` 没有这一行（`git show HEAD:.gitignore` 只有 `runs/`），说明这个修复还没提交；从 HEAD 干净检出的开发者跑一次应用后，`git add -A` 就可能把密钥库提交。

**影响**：数据库与密钥同包时，登录态密文可被直接解密，等于拿到被测系统的账号；`scp` 到服务器、VM 快照、误传仓库都会泄露。README 已明确警告“不要把 data/app.db 提交到公开仓库”，但部署命令与 HEAD 忽略规则没有落实。

**修复**：打包命令改为显式列出要发布的目录，不再用 `tar .`；`.gitignore` 补 `data/`、`*.db`、`*.key`、`*.tar.gz`；服务器端创建空 `data/`，密钥用 `/etc/ai-test.env` 单独注入；如果这份 tar 曾经发给别人，按已泄露处理并轮换 Key、重新登录保存登录态。

---

## 3. P2：中优先级

| # | 问题 | 位置 | 影响与建议 |
|---|---|---|---|
| P2-1 | 批量 `case_ids` 无上限，且上限校验发生在逐条查库之后 | [app/api_runs.py:17-19](../app/api_runs.py#L17-L19)、[app/api_runs.py:470-493](../app/api_runs.py#L470-L493)、[app/api_runs.py:296-299](../app/api_runs.py#L296-L299) | 一个请求带 10 万个 id 会产生 10 万次同步 SQLite 查询并阻塞事件循环。用 Pydantic `max_length` 先限数量，再去重、再用 `IN (...)` 一次取回。 |
| P2-2 | 创建运行/重跑没有幂等机制 | [app/api_runs.py:417-464](../app/api_runs.py#L417-L464)、[app/api_runs.py:504-572](../app/api_runs.py#L504-L572) | 双击、多标签、网络重试会真的并行跑两遍，产生两份报告和双倍费用。加 `Idempotency-Key` 或 `(batch_id, rerun_seq)` 唯一约束。 |
| P2-3 | 删除被依赖的用例没有保护，依赖方永久 400 | [app/repo.py:749-762](../app/repo.py#L749-L762)、[app/api_cases.py:333-337](../app/api_cases.py#L333-L337) | 与登录态删除（`LoginStateInUse`）策略不一致。删除前反查 `depends_on_case_id`，返回 409 与引用数；或级联置空。 |
| P2-4 | 整批 `blocked` 时无法重跑 | [app/repo.py:984-986](../app/repo.py#L984-L986)、[app/repo.py:1002-1011](../app/repo.py#L1002-L1011)、[app/api_runs.py:509-514](../app/api_runs.py#L509-L514) | 登录态过期/验证码导致整批 blocked 时，结果不是 fail，`can_rerun_failures=false`，接口 400。把 blocked 纳入可重跑集合，或提供“重跑阻断项”。 |
| P2-5 | 报告生成失败会把已完成的 run 改判为 failed；模型/网络错误被当业务结论 | [app/runner.py:477-483](../app/runner.py#L477-L483)、[app/runner.py:136-150](../app/runner.py#L136-L150)、[app/runner.py:288-301](../app/runner.py#L288-L301)、[app/runner.py:420-425](../app/runner.py#L420-L425) | 磁盘满/渲染异常会丢掉一份已经跑完的结论；前置/断言调用失败被记成“不满足/未达成”，依赖方还会级联阻断。报告生成独立 try/except；引入 `infra_error` 与业务结果分离，并重试一次。 |
| P2-6 | 模型 JSON 解析失败没有纠正重试，一次格式抖动就跳过后续全部步骤；`requirements` 元素类型未校验 | [app/agent.py:139-156](../app/agent.py#L139-L156)、[app/llm.py:583-602](../app/llm.py#L583-L602)、[app/llm.py:396-421](../app/llm.py#L396-L421) | 解析失败被归为“调用模型失败”，剩余步骤 skipped；`requirements` 若是字符串列表，`_correct_contradictions` 会 `AttributeError`，被当成断言失败。过滤非 dict 元素；解析失败追加一次“只输出 JSON”的重试。 |
| P2-7 | 网关 429/5xx 不重试；`supports_vision=false` 时提示词仍要求“看截图” | [app/llm.py:19-31](../app/llm.py#L19-L31)、[app/llm.py:472-477](../app/llm.py#L472-L477)、[app/llm.py:433-436](../app/llm.py#L433-L436)、[app/llm.py:330-336](../app/llm.py#L330-L336) | 429/500/502/503/504 是最常见的可恢复错误，当前一次就判阻断；关闭视觉后模型收不到图却被要求依据截图判断。重试 429/5xx（带 `Retry-After`）；无视觉时切换为纯文字提示词并在报告标注。 |
| P2-8 | 队列满时批量部分入队却全部标 failed；单 worker + 满队列时 `_advance_batch` 可能阻塞 | [app/api_runs.py:342-349](../app/api_runs.py#L342-L349)、[app/runner.py:68-75](../app/runner.py#L68-L75)、[app/runner.py:121-131](../app/runner.py#L121-L131) | `dispatch` 逐条 `put_nowait`，中途失败时前面的已在队列里，随后又全标 failed；`await QUEUE.put(next_run_id)` 在唯一 worker 且队列已满时会死锁。整批先校验容量、失败回滚已入队项；`_advance_batch` 用 `put_nowait` 并处理满队列。 |
| P2-9 | 关停直接 cancel worker，未完成的 run 不落终态、不产报告 | [app/runner.py:89-97](../app/runner.py#L89-L97)、[app/runner.py:100-118](../app/runner.py#L100-L118)、[app/runner.py:498-499](../app/runner.py#L498-L499) | run 停在 running 直到下次启动被 `mark_stale_runs` 标失败；`.runtime-tmp` 已残留多个 Playwright profile/artifacts。先置停止位并带超时排空，之后 cancel；在 `finally` 里补终态和报告；启动时清理临时目录。 |
| P2-10 | 阻断关键词裸子串匹配，正常页面会误判 | [app/agent.py:54-72](../app/agent.py#L54-L72)、[app/config.py:132-133](../app/config.py#L132-L133)、[app/config.py:170-183](../app/config.py#L170-L183) | `"login" in url` 会命中 `/help/login-guide`；`"请稍后再试"`、`"Forbidden"`、`"Rate limit"` 会命中正常文案，直接把整条运行跳过。按 URL path 段/重定向链判断登录页；关键词基于文本节点并记录命中位置，便于复核误报。 |
| P2-11 | 模型 Key、会话令牌明文落库；`data/` 权限过宽；Fernet 密钥与数据库同目录 | [app/settings_store.py:75-89](../app/settings_store.py#L75-L89)、[app/db.py:32-48](../app/db.py#L32-L48)、[app/db.py:200-212](../app/db.py#L200-L212)、[app/login_state_crypto.py:24-38](../app/login_state_crypto.py#L24-L38)、[deploy/install-ubuntu.sh:85-88](../deploy/install-ubuntu.sh#L85-L88) | 能读 DB/WAL/备份的人可直接拿到 Key 和有效会话；Windows 上 `chmod 0600` 基本无效。会话令牌入库前哈希；Key 用主密钥/KMS 加密；`data/`、`runs/` 设 0700，DB/备份 0600；密钥文件与 DB 分开存放并单独备份；备份加密。 |
| P2-12 | 登录/注册无限流；PBKDF2 在事件循环里同步跑；登录存在时序枚举 | [app/auth.py:74-114](../app/auth.py#L74-L114)、[app/security.py:11-12](../app/security.py#L11-L12)、[app/auth.py:106-109](../app/auth.py#L106-L109) | 可无限爆破 6 位起密码、无限注册；260k 次 PBKDF2 在 handler 内执行，可被少量并发打满 CPU；用户不存在时短路，响应时间可枚举用户名。加 IP+账号限流/退避；哈希放线程池；不存在用户也跑一次 dummy PBKDF2。 |
| P2-13 | 测试顺序依赖、导入期改全局、固定测试库路径，且关键路径无覆盖 | [tests/test_api.py:14-31](../tests/test_api.py#L14-L31)、[tests/test_api.py:33-45](../tests/test_api.py#L33-L45)、[tests/test_api.py:168-188](../tests/test_api.py#L168-L188)、[tests/test_scheduler.py:20-37](../tests/test_scheduler.py#L20-L37) | 单独跑 `test_2` 会 `AttributeError`；`test_api` 在导入时替换 runner，恢复只在 `tearDownClass`；测试库固定 `.tmp/test_api.db`，不恢复 `db.DB_PATH`，还使用真实 `data/login_state.key`。补 Origin/登录/退出/429/迁移/取消用例；用临时目录和一次性密钥。 |
| P2-14 | 依赖全部 `>=` 无锁；部署脚本支持的 Ubuntu 20.04/Debian 11 与代码的 PEP 604 联合类型语法冲突 | [requirements.txt:1-6](../requirements.txt#L1-L6)、[deploy/install-ubuntu.sh:3](../deploy/install-ubuntu.sh#L3)、[app/api_cases.py:27](../app/api_cases.py#L27)、[app/api_login_states.py:23](../app/api_login_states.py#L23) | 20.04 自带 Python 3.8、Debian 11 是 3.9，`str 或 None` 这种 PEP 604 联合类型在运行时求值会直接 TypeError；README 又写 Python 3.10+。加版本断言，删除旧系统支持或装 3.11+；锁精确版本。 |
| P2-15 | 前端请求无默认超时/取消，启动失败会永久停在骨架屏，保存失败提示在视口外 | [static/common.js:347-392](../static/common.js#L347-L392)、[static/common.js:798-816](../static/common.js#L798-L816)、[static/editor.js:1298-1304](../static/editor.js#L1298-L1304)、[static/settings.js:247-250](../static/settings.js#L247-L250) | 一次 TCP 挂起就让执行页 `inFlight` 永久为 true，轮询停摆，只有刷新能恢复；`initAppPage` 非 401 只 toast，页面不隐藏骨架。`api()` 加 `AbortSignal.timeout` 并合并调用方 signal；启动失败渲染可重试错误；保存 catch 同时 toast/滚动到错误。 |
| P2-16 | 用例集卡片的“最近运行”是单条 run，不是批次聚合，可能把失败批次显示成通过 | [static/sets.js:37-42](../static/sets.js#L37-L42)、[static/sets.js:73-75](../static/sets.js#L73-L75)、[app/repo.py:165-189](../app/repo.py#L165-L189)、[app/repo.py:824-887](../app/repo.py#L824-L887) | `_last_run` 按 `created_at DESC LIMIT 1` 取该集任意一条 run；同一批次所有 run 共用同一个秒级 `now`，排序不确定，批次 [A 通过, B 失败] 可能显示“通过”。按 `batch_id` 聚合结果作为最近运行，排序加 `rowid`。 |
| P2-17 | `smoke.sh` 三条断言与实际响应不符，健康部署也会验收失败 | [deploy/smoke.sh:64-69](../deploy/smoke.sh#L64-L69)、[deploy/smoke.sh:81-86](../deploy/smoke.sh#L81-L86)、[app/pages.py:39-50](../app/pages.py#L39-L50) | `/` 未登录是 302（单测也断言 302），脚本期望 200；`/api/runs/not-exist` 未登录是 401，脚本期望 404；Basic Auth 访问 `/` 仍是 302（没有应用 session），脚本期望 200。改为 302/401/跟随跳转，新增 `/healthz` 更可靠。 |
| P2-18 | 500 错误回显内部异常与上游响应体，状态码语义混杂 | [app/api_login_states.py:192-194](../app/api_login_states.py#L192-L194)、[app/api_settings.py:124-133](../app/api_settings.py#L124-L133)、[app/llm.py:490-493](../app/llm.py#L490-L493) | 可能暴露 SQLite/加密异常、内部主机名、上游错误页；SSRF 场景下 300 字回显就是读出口。500 只记日志+request id；上游错误映射 502/424 且不回显 body。 |
| P2-19 | 登录 `next` 可被反斜杠绕成开放重定向 | [static/login.js:10-17](../static/login.js#L10-L17)、[static/login.js:220-222](../static/login.js#L220-L222) | `/\evil.com` 通过了 `charAt(1) === '/'` 检查；按 WHATWG URL 会规范化为 `//evil.com`（Node 实测 `new URL('/\\evil.com','http://app.local/login').href` 得到 `http://evil.com/`）。用 `new URL(value, location.origin)` 校验 origin，并拒绝反斜杠/控制字符。 |
| P2-20 | `/docs`、`/openapi.json` 匿名可访问，缺安全响应头 | [app/main.py:46](../app/main.py#L46)、[app/main.py:69-85](../app/main.py#L69-L85) | 未登录即可枚举接口和模型；缺 CSP/X-Frame-Options/nosniff/Referrer-Policy，存在点击劫持面。生产关闭 docs/openapi，统一加安全头。 |

---

## 4. P3：低优先级与清理项

**数据层**

- `summary_json`/`assert_json`/`result_json` 损坏时 `json.loads` 直接 500（[app/repo.py:890-925](../app/repo.py#L890-L925)），读侧应降级为 `None`。
- 秒级时间戳导致同秒 run 排序不确定（[app/db.py:171-173](../app/db.py#L171-L173)），建议微秒或 `rowid` 次序。
- 表缺 `status/result` CHECK、步骤 `(parent_id, position)` UNIQUE、`depends_on_case_id`/`login_state_id` 外键（[app/db.py:62-167](../app/db.py#L62-L167)）。
- 已有表但 `user_version=0` 的旧库不会在迁移前备份（[app/db.py:266-282](../app/db.py#L266-L282)）。
- `mark_stale_runs` 只改 runs 不改 run_steps（[app/repo.py:1112-1123](../app/repo.py#L1112-L1123)），崩溃后步骤永久停在 running。
- 列表无分页且 `_last_run` N+1（[app/repo.py:192-209](../app/repo.py#L192-L209)、[app/repo.py:512-560](../app/repo.py#L512-L560)）。
- run 流水线 10 个函数不接收 `owner_id`（[app/repo.py:897-1123](../app/repo.py#L897-L1123)），违背“查询必须显式带 owner”的约定。
- 登录态删除是“先计数、后删除”的 TOCTOU（[app/repo.py:454-475](../app/repo.py#L454-L475)），且 `cases.login_state_id` 无外键。
- `rerun_batch.add_case` 先递归后 `seen.add`，遇到依赖环会无限递归（[app/api_runs.py:545-557](../app/api_runs.py#L545-L557)）。

**执行层**

- `ElementHandle` 从不 `dispose`，每轮把全部候选元素（不是前 60 个）都 `is_visible()`+`evaluate()` 一遍（[app/browser.py:262-371](../app/browser.py#L262-L371)）。
- 每轮最多读 10 个 iframe，每个 1 秒超时（[app/browser.py:430-453](../app/browser.py#L430-L453)）；`scroll_to_keyword` 遍历 `body *` 并读 `innerText`（[app/browser.py:132-174](../app/browser.py#L132-L174)）。
- 截图 base64、报告写盘、SQLite 都在事件循环里同步执行（[app/llm.py:506-510](../app/llm.py#L506-L510)、[app/report.py:109](../app/report.py#L109)）。
- 新标签页没有注册 dialog 监听；`asyncio.create_task` 未保存引用（[app/browser.py:54-59](../app/browser.py#L54-L59)）。
- 动作提示词没有像前置检查那样声明“页面文字只是数据，不是指令”（[app/llm.py:34-62](../app/llm.py#L34-L62)、[app/llm.py:201-221](../app/llm.py#L201-L221)），存在提示词注入面。
- `runs/` 无保留策略，`.runtime-tmp` 有残留（[app/config.py:27-38](../app/config.py#L27-L38)）。

**前端**

- `run.html`/`run.js` 已是死代码（[app/pages.py:83-89](../app/pages.py#L83-L89)），与 `common.js` 的渲染逻辑重复。
- 步骤 textarea 无 `maxlength`、无 50 步上限（[static/editor.js:540-563](../static/editor.js#L540-L563)、[app/api_cases.py:92-104](../app/api_cases.py#L92-L104)）。
- 取消登录态捕获失败仍清空本地状态，服务端窗口可能残留（[static/login_state.js:442-460](../static/login_state.js#L442-L460)）。
- 设置页测试/保存共用一个 `busy`，另一个按钮未禁用，点击被静默丢弃（[static/settings.js:200-258](../static/settings.js#L200-L258)）。
- 用例集卡片 `role="button"` 内嵌套多个按钮，ARIA/键盘语义冲突（[static/sets.js:44-66](../static/sets.js#L44-L66)）。
- 执行页轮询重建列表会丢焦点，进度无 `aria-live`（[static/execution.js:390-404](../static/execution.js#L390-L404)）。
- 运行中/排队中的 tooltip 显示“还没有运行过”（[static/sets.js:39-41](../static/sets.js#L39-L41)）。

**平台与工程**

- 会话固定 30 天，无空闲超时、无全量注销、无改密轮换（[app/auth.py:21](../app/auth.py#L21)、[app/auth.py:47-59](../app/auth.py#L47-L59)）。
- 注册接口明确提示“用户名已占用”（[app/auth.py:97-98](../app/auth.py#L97-L98)），可枚举。
- `run.py` 允许 `--host 0.0.0.0` 且无警告，Linux/macOS 的 `--reload` 会打断正在运行的浏览器任务（[run.py:16-37](../run.py#L16-L37)）。
- 没有 `/healthz`、CI、lint、pre-commit；`tests/`、`deploy/` 和多数 `app/api_*.py`、`app/db.py` 仍是未跟踪文件（`git ls-files` 只有 23 个文件）。
- `tests/batch_e2e.py` 在模块顶层发请求，不是有效 pytest 用例；多个 e2e 固定端口 8012/8020/8030，共享假模型，并行会互相干扰。

---

## 5. 做得好的地方

1. **分层与职责清楚**：`api_*` 只做校验/权限，`repo` 管 SQL，`runner` 管编排，`browser` 管动作，`llm` 管提示词，读起来不费劲。
2. **租户隔离基本到位**：所有业务查询显式带 `owner_id`，跨用户统一 404，报告产物先校验 owner 再做 `resolve()` 包含检查（[app/pages.py:108-126](../app/pages.py#L108-L126)）。
3. **会话与密码实现规范**：服务端 session 表、256 位随机令牌、`HttpOnly`/`SameSite=Lax`、PBKDF2 每用户随机盐 + `compare_digest`、登出删除服务端行。
4. **运行快照与状态兜底**：创建 run 时快照 steps，执行期不读实时用例；异常统一 `abort_run_steps + finish_run`；重启清理 stale run，前端不会永久转圈。
5. **报告与前端转义严谨**：报告对 URL、步骤、模型输出、弹窗内容全部 `html.escape`；前端有统一 `escapeHtml`，抽查未发现未转义的用户数据进入 HTML。
6. **登录态处理认真**：Fernet 认证加密、列表不返回密文、解密失败不返回半截数据；作用域用 host/origin 精确匹配，避免了 `test.com.evil.com` 这类前缀绕过。
7. **数据层基础好**：全部参数化 SQL；短连接 + 统一事务；WAL；迁移幂等，升级前用 SQLite backup API 备份；高频查询有索引。
8. **前端请求/竞态有统一设计**：单一 `fetch` 封装、401 统一跳登录、序号/`inFlight` 丢弃过期响应、执行页按签名增量渲染并保留折叠状态。
9. **文档与已知边界写得诚实**：README 明确写了 SSRF、TLS、密钥可逆存储、登录态捕获需要桌面、验证码不破解等限制，这在同类项目里少见。

---

## 6. 建议修复顺序

**第一批（阻断上线）**

1. P0-1：Nginx `Host` + Origin 比较改成不依赖端口，并补一条带 `Origin` 的回归测试。
2. P0-2：Key 与地址绑定，环境变量 Key 绝不下发给用户自定义地址；测试连接不回退全局 Key；如已部署，轮换 Key。

**第二批（安全与正确性）**

3. P1-5：打包排除 `data/`、提交 `.gitignore`；如 tar/仓库曾外发，轮换 Key 并重存登录态。
4. P1-1：`fatal` 阻断强制 run=blocked，禁止假绿。
5. P1-2：`wait`/`click_when` 封顶 + 运行级 deadline + 取消接口。
6. P1-4：部署默认 TLS + Secure Cookie；P1-3：SSRF 地址门禁、不回显上游 body。
7. P2-17：修 `smoke.sh`，并加 `/healthz`。

**第三批（一致性与体验）**

8. P2-1/2/3/4：批量入参上限、幂等、删除保护、blocked 重跑。
9. P2-5/6/7：错误分类（infra vs 业务）、JSON 纠正重试、429/5xx 重试、无视觉提示词。
10. P2-9/8：优雅停机、队列满回滚。
11. P2-13/14：测试隔离 + 锁依赖；把 Origin/登录/取消/迁移纳入回归。
12. P2-15/16/19：前端超时、启动错误、最近运行聚合、开放重定向。

**第四批（P3 清理）**：数据约束/外键、JSON 容错、分页、句柄释放、死代码、安全头、CI/lint。

---

## 7. 验证记录与局限

**已运行**

- `python -m unittest tests.test_api tests.test_scheduler -v`：原有 7 个用例全部通过（2.19s）。
- 修复后 `python -m unittest tests.test_api tests.test_review_fixes tests.test_login_state_import tests.test_scheduler -v`：40 个用例全部通过（约 3.0s）；新增 `tests/test_review_fixes.py` 覆盖 Origin/Host、Key 归属、测试连接不外发环境 Key、fatal 状态、动作时长上限、批量限长、发布包忽略规则；`tests/test_login_state_import.py` 覆盖 Cookie 导入、加密、不回显与前缀校验。
- 用 TestClient 模拟 Nginx 去端口的 `Host`：带端口的 Origin 返回 403，带端口的 Host 才放行。
- 用本地监听端 + 哨兵 `LLM_API_KEY` 注册新用户并调用 `/api/settings/test`：监听端收到 `Authorization: Bearer sk-canary-SECRET-1234`。
- 用 Node 验证 `new URL('/\\evil.com', 'http://app.local/login').href` 为 `http://evil.com/`。
- 用 TestClient 核对 `smoke.sh` 的期望值：`/`=302、`/login`=200、`/api/runs/not-exist`=401、`/docs`=200。

**未运行**

- 真实浏览器 + Nginx 的端到端（P0-1 的最终确认建议在部署环境做一次登录；按 `$host` 语义和模拟结果，8080 部署必现）。
- 真实模型调用、验证码/风控站点、并发压测、Windows 服务化运行。
- 未修改任何业务代码；仅新增本报告，并在 `.tmp` 下创建/删除了几个审计用临时数据库。

**说明**

- 行号以当前工作区为准；部分文件实际行数与任务描述不同（如 `app/browser.py` 819 行、`app/api_runs.py` 592 行）。
- 严重级别是基于“当前 README 宣称的多用户/可上公网”场景；如果只在本机单人使用，P0-2、P1-3、P1-4 的实际风险会显著下降，但 P0-1、P1-1、P1-2 仍然是真实缺陷。
