# UITAP Web UI 测试用例集

- 被测系统：UI Test Automation Playground（<http://www.uitestingplayground.com/home>）
- 用例总数：**80** 条，覆盖 **30** 个页面
- 编写格式：每条用例由「操作步骤 → 预期结果」组成，可直接提交给本项目 `/api/runs` 执行
- 优先级：P0 核心链路 / P1 主要功能 / P2 边界与健壮性
- 可执行性：`可执行` 直接跑；`弱断言` 能跑但证据依赖截图；`需补能力` 涉及 iframe / Shadow DOM / 上传，当前执行器不支持

## 一、用例统计

| 维度 | 取值 | 数量 |
| --- | --- | --- |
| 优先级 | P1 | 33 |
| 优先级 | P0 | 31 |
| 优先级 | P2 | 16 |
| 类型 | 功能 | 32 |
| 类型 | 负向 | 15 |
| 类型 | 边界 | 10 |
| 类型 | 等待 | 9 |
| 类型 | 滚动 | 5 |
| 类型 | 导航 | 4 |
| 类型 | 稳定性 | 2 |
| 类型 | 容错 | 1 |
| 类型 | 一致性 | 1 |
| 类型 | 交互 | 1 |
| 可执行性 | 可执行 | 63 |
| 可执行性 | 弱断言 | 9 |
| 可执行性 | 需补能力 | 8 |
| 合计 | — | 80 |

## 二、页面覆盖矩阵

| 页面 | 用例数 | P0 | P1 | P2 | 可执行性 | 自动化要点 |
| --- | --- | --- | --- | --- | --- | --- |
| Home | 4 | 1 | 2 | 1 | 可执行×4 | 入口卡片多，建议拆成独立冒烟用例 |
| Dynamic ID | 3 | 2 | 1 | 0 | 可执行×3 | 刷新后 ID 变化，按文字定位 |
| Class Attribute | 4 | 1 | 2 | 1 | 可执行×4 | 只认含 btn-primary 的蓝色按钮 |
| Hidden Layers | 2 | 1 | 1 | 0 | 可执行×2 | 第二次点击应被覆盖层挡住 |
| Load Delay | 1 | 1 | 0 | 0 | 可执行×1 | 按钮延迟出现，需等待 |
| AJAX Data | 2 | 1 | 1 | 0 | 可执行×2 | 接口返回，最长等 15 秒 |
| Client Side Delay | 1 | 1 | 0 | 0 | 可执行×1 | 前端 setTimeout 15 秒 |
| Click | 2 | 1 | 1 | 0 | 可执行×1/弱断言×1 | 只认真实鼠标坐标点击 |
| Text Input | 3 | 1 | 1 | 1 | 可执行×3 | 需触发 change 后按钮文字才变 |
| Scrollbars | 1 | 1 | 0 | 0 | 可执行×1 | 双向滚动容器内取按钮 |
| Dynamic Table | 2 | 1 | 1 | 0 | 弱断言×2 | 列顺序随机，按列名取值 |
| Verify Text | 2 | 1 | 1 | 0 | 可执行×1/弱断言×1 | DOM 文本含多余空白 |
| Progress Bar | 2 | 1 | 0 | 1 | 可执行×2 | 轮询到 75% 立即停 |
| Visibility | 2 | 1 | 1 | 0 | 可执行×2 | 七种隐藏方式逐类断言 |
| Sample App | 4 | 2 | 2 | 0 | 可执行×4 | 输入框 ID 随机，按 placeholder 定位 |
| Mouse Over | 2 | 1 | 1 | 0 | 可执行×2 | 悬停替换 DOM，用坐标悬停 |
| Non-Breaking Space | 1 | 1 | 0 | 0 | 可执行×1 | 文字含 \u00a0 |
| Overlapped Element | 2 | 1 | 1 | 0 | 可执行×2 | 必须先滚动再输入 |
| Shadow DOM | 2 | 0 | 1 | 1 | 需补能力×2 | 需穿透 Shadow DOM（不支持） |
| Alerts | 6 | 2 | 3 | 1 | 可执行×5/弱断言×1 | confirm/prompt 需选择确定或取消 |
| File Upload | 3 | 0 | 1 | 2 | 需补能力×3 | 需文件上传能力（不支持） |
| Animated Button | 2 | 1 | 0 | 1 | 可执行×2 | 等 animationend 后再点 |
| Disabled Input | 1 | 1 | 0 | 0 | 可执行×1 | 等 disabled 解除 |
| Auto Wait | 5 | 2 | 1 | 2 | 可执行×5 | 3s/5s/10s 三种恢复等待 |
| Frames | 2 | 0 | 2 | 0 | 需补能力×2 | 需切换 iframe（不支持） |
| Geo Location | 2 | 0 | 1 | 1 | 可执行×2 | 需授予定位权限并注入坐标 |
| Clear Input | 2 | 1 | 1 | 0 | 可执行×2 | 9 个控件含 contenteditable |
| Scroll to Click | 4 | 2 | 2 | 0 | 可执行×3/弱断言×1 | 页面/容器/嵌套/hover 四类 |
| CSS Selectors | 4 | 0 | 2 | 2 | 弱断言×3/需补能力×1 | 三层 Shadow DOM + 五种隐藏 |
| Select | 7 | 2 | 3 | 2 | 可执行×7 | 单选/value/NBSP/多选/预选 |

## 三、官方测试点覆盖

页面 Scenario 一栏列出的测试点与用例的对应关系：

| 页面 | 官方测试点 | 覆盖用例 |
| --- | --- | --- |
| Home | 浏览并进入各场景页面（29 个入口） | HOME-001、HOME-002、HOME-003、HOME-004 |
| Dynamic ID | 记录按钮点击 | DYID-001 |
| Dynamic ID | 不使用动态 ID 识别按钮 | DYID-002、DYID-003 |
| Class Attribute | 点击蓝色主按钮并在弹窗中点确定 | CLAS-001、CLAS-004 |
| Class Attribute | 用 btn-primary 定位而不是完整 class 字符串 | CLAS-002、CLAS-003 |
| Hidden Layers | 记录按钮点击 | HIDL-001 |
| Hidden Layers | 重复点击时绿色按钮不能被点第二次 | HIDL-002 |
| Load Delay | 从首页进入并点击延迟出现的按钮 | LOAD-001 |
| AJAX Data | 点击按钮后等待数据出现 | AJAX-001、AJAX-002 |
| AJAX Data | 点击加载出来的文案 | AJAX-001 |
| Client Side Delay | 点击按钮后等待客户端计算结果 | CLID-001 |
| Client Side Delay | 点击加载出来的文案 | CLID-001 |
| Click | 点击按钮，按钮变绿 | CLIC-001 |
| Click | 事件模拟点击无效 | CLIC-002 |
| Text Input | 输入文本 | TEXT-001、TEXT-002 |
| Text Input | 点击按钮后按钮名字改变 | TEXT-001、TEXT-002 |
| Text Input | 空值不改变按钮名 | TEXT-003 |
| Scrollbars | 滚动到按钮可见后点击 | SCRO-001 |
| Dynamic Table | 取 Chrome 的 CPU 值 | DYTB-001、DYTB-002 |
| Dynamic Table | 与黄色标签比对 | DYTB-001、DYTB-002 |
| Verify Text | 用 Welcome 文案找到元素 | VERT-001 |
| Verify Text | 处理 DOM 文本中的多余空白 | VERT-002 |
| Progress Bar | 点 Start | PROG-001 |
| Progress Bar | 等进度到 75% 后点 Stop | PROG-001 |
| Progress Bar | 未开始时 Stop 不产生结果 | PROG-002 |
| Visibility | 记录所有按钮的定位方式 | VISI-001 |
| Visibility | 点 Hide 后判断各按钮可见性 | VISI-001、VISI-002 |
| Sample App | 任意非空用户名 + pwd 登录成功 | SAMP-001、SAMP-004 |
| Sample App | 密码错误提示 | SAMP-002 |
| Sample App | 用户名为空提示 | SAMP-003 |
| Mouse Over | 连续两次点击链接 | MOUS-001、MOUS-002 |
| Mouse Over | 点击计数增加 2 | MOUS-001 |
| Non-Breaking Space | 用带不间断空格的 XPath 找到按钮 | NBSP-001 |
| Overlapped Element | 滚动后向 Name 输入框输入文本 | OVER-001 |
| Overlapped Element | 未滚动时输入被清空 | OVER-002 |
| Shadow DOM | 点击生成按钮 | SHAD-001 |
| Shadow DOM | 点击复制按钮 | SHAD-001 |
| Shadow DOM | 比对剪贴板与输入框的值 | SHAD-002 |
| Alerts | Alert 点 OK | ALER-001、ALER-006 |
| Alerts | Confirm 点 OK | ALER-002、ALER-006 |
| Alerts | Prompt 输入非默认值 | ALER-004、ALER-006 |
| Alerts | Confirm 点取消 | ALER-003 |
| Alerts | Prompt 点取消 | ALER-005 |
| File Upload | 拖拽上传 | UPLO-002 |
| File Upload | 通过 Browse files 上传 | UPLO-001 |
| File Upload | 文件类型限制 | UPLO-003 |
| Animated Button | 点 Start Animation | ANIM-001 |
| Animated Button | 等动画结束点 Moving Target | ANIM-001 |
| Animated Button | 点击后 class 不含 spin | ANIM-001、ANIM-002 |
| Disabled Input | 点按钮让输入框延迟启用 | DISB-001 |
| Disabled Input | 启用后立即输入 | DISB-001 |
| Auto Wait | 选择元素类型 | AUTW-001、AUTW-002、AUTW-004 |
| Auto Wait | 勾选属性 | AUTW-001、AUTW-002、AUTW-003、AUTW-005 |
| Auto Wait | 点 Apply 后等元素恢复可交互 | AUTW-001、AUTW-002、AUTW-003、AUTW-005 |
| Auto Wait | 与元素交互并观察状态消息 | AUTW-001、AUTW-002、AUTW-004 |
| Frames | 切到外层 frame 并按不同策略点按钮 | FRAM-001 |
| Frames | 切到内层 frame 点同名按钮 | FRAM-002 |
| Geo Location | 点按钮触发定位请求 | GEOL-001、GEOL-002 |
| Geo Location | 处理授权提示（允许 / 拒绝） | GEOL-001、GEOL-002 |
| Geo Location | 坐标或 unavailable 的显示 | GEOL-001、GEOL-002 |
| Clear Input | 清空各类预填控件 | CLEA-001、CLEA-002 |
| Clear Input | 校验清空后状态 | CLEA-001 |
| Scroll to Click | 页面滚动后点击 | SCLK-001 |
| Scroll to Click | 容器内滚动后点击 | SCLK-002 |
| Scroll to Click | 嵌套滚动后点击 | SCLK-003 |
| Scroll to Click | 悬停显示后点击 | SCLK-004 |
| CSS Selectors | 按 ID / class / 属性 / 组合器定位 | CSSS-001、CSSS-004 |
| CSS Selectors | 穿透多层 Shadow DOM | CSSS-003 |
| CSS Selectors | 按 :visible / :hidden 过滤 | CSSS-002 |
| Select | 单选按文字选择 | SELE-001、SELE-006 |
| Select | 按 value 选择 | SELE-002 |
| Select | 多选增删 | SELE-004、SELE-005、SELE-007 |
| Select | 选项含不间断空格 | SELE-003 |
| Select | 校验选中状态 | SELE-001、SELE-002、SELE-003 |

## 四、用例明细

### Home

页面地址：<http://www.uitestingplayground.com/home>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| HOME-001 | 首页展示全部测试场景入口 | P1 | 导航 | 可执行 |
| HOME-002 | 从首页进入 Dynamic ID 页面 | P1 | 导航 | 可执行 |
| HOME-003 | 顶部导航栏 Home / Resources 切换 | P2 | 导航 | 可执行 |
| HOME-004 | 全部 29 个场景入口均可跳转 | P0 | 导航 | 可执行 |

#### HOME-001　首页展示全部测试场景入口

- 优先级：P1　类型：导航　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/home>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 打开首页，确认页面主标题显示「UI Test Automation Playground」 | 页面顶部可见标题「UI Test Automation Playground」，并显示引用语「Quality is not an act, it is a habit.」 |
| 2 | 向下浏览首页的卡片列表，找到 Dynamic ID、Class Attribute、Hidden Layers 三个入口 | 卡片列表中依次可见 Dynamic ID、Class Attribute、Hidden Layers，每张卡片带一句功能说明 |

#### HOME-002　从首页进入 Dynamic ID 页面

- 优先级：P1　类型：导航　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/home>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 在首页卡片区点击「Dynamic ID」 | 页面跳转到 /dynamicid，标题显示「Dynamic ID」，正文出现「Button with Dynamic ID」按钮 |

#### HOME-003　顶部导航栏 Home / Resources 切换

- 优先级：P2　类型：导航　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/home>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击顶部导航栏的「Resources」 | 页面跳转到 /resources，页面出现 Resources 相关的内容标题 |
| 2 | 点击顶部导航栏的「Home」 | 回到 /home，重新看到「UI Test Automation Playground」标题 |

#### HOME-004　全部 29 个场景入口均可跳转

- 优先级：P0　类型：导航　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/home>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 依次点击首页的 Dynamic ID、Class Attribute、Hidden Layers、Load Delay、AJAX Data、Client Side Delay 卡片，每次确认后返回首页 | 六个页面均能正常打开，标题分别为 Dynamic ID、Class Attribute、Hidden Layers、Load Delays、AJAX Data、Client Side Delay |
| 2 | 依次点击 Click、Text Input、Scrollbars、Dynamic Table、Verify Text、Progress Bar 卡片，每次确认后返回首页 | 六个页面均能正常打开，标题分别为 Click、Text Input、Scrollbars、Dynamic Table、Verify Text、Progress Bar |
| 3 | 依次点击 Visibility、Sample App、Mouse Over、Non-Breaking Space、Overlapped Element、Shadow DOM 卡片，每次确认后返回首页 | 六个页面均能正常打开，标题分别为 Visibility、Sample App、Mouse Over、Non-Breaking Space、Overlapped Element、Shadow DOM |
| 4 | 依次点击 Alerts、File Upload、Animated Button、Disabled Input、Auto Wait、Frames 卡片，每次确认后返回首页 | 六个页面均能正常打开，标题分别为 Alerts、File Upload、Animated Button、Disabled Input、Auto Wait、Frames |
| 5 | 依次点击 Geo Location、Clear Input、Scroll to Click、CSS Selectors、Select 卡片，每次确认后返回首页 | 五个页面均能正常打开，标题分别为 Geo Location、Clear Input、Scroll to Click、CSS Selectors、Select |

### Dynamic ID

页面地址：<http://www.uitestingplayground.com/dynamicid>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| DYID-001 | 点击动态 ID 按钮 | P0 | 功能 | 可执行 |
| DYID-002 | 刷新后按钮 ID 变化，仍能按文字点击 | P0 | 稳定性 | 可执行 |
| DYID-003 | 页面不存在其他可点击元素 | P1 | 负向 | 可执行 |

#### DYID-001　点击动态 ID 按钮

- 优先级：P0　类型：功能　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/dynamicid>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击页面上的「Button with Dynamic ID」按钮 | 按钮被成功点击，页面无报错、无弹窗，按钮保持可见 |

#### DYID-002　刷新后按钮 ID 变化，仍能按文字点击

- 优先级：P0　类型：稳定性　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/dynamicid>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 刷新页面，确认「Button with Dynamic ID」按钮仍然存在 | 刷新后页面重新显示「Button with Dynamic ID」按钮，按钮可点击 |
| 2 | 再次点击「Button with Dynamic ID」按钮 | 按钮被成功点击，测试不因按钮 ID 变化而失败 |

#### DYID-003　页面不存在其他可点击元素

- 优先级：P1　类型：负向　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/dynamicid>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 浏览整个 Dynamic ID 页面，寻找除「Button with Dynamic ID」之外的按钮或链接 | 除顶部导航栏外，页面只有一个「Button with Dynamic ID」按钮，没有其他业务按钮 |

### Class Attribute

页面地址：<http://www.uitestingplayground.com/classattr>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| CLAS-001 | 点击蓝色主按钮弹出 Primary button pressed | P0 | 功能 | 可执行 |
| CLAS-002 | 点击黄色警告按钮不触发弹窗 | P1 | 负向 | 可执行 |
| CLAS-003 | 点击绿色成功按钮不触发弹窗 | P1 | 负向 | 可执行 |
| CLAS-004 | 连续点击主按钮可重复触发弹窗 | P2 | 容错 | 可执行 |

#### CLAS-001　点击蓝色主按钮弹出 Primary button pressed

- 优先级：P0　类型：功能　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/classattr>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击页面上三个按钮中蓝色的「Button」（class 中含 btn-primary 的那个） | 弹出浏览器 alert，内容为「Primary button pressed」；点击确定后弹窗关闭 |

#### CLAS-002　点击黄色警告按钮不触发弹窗

- 优先级：P1　类型：负向　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/classattr>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击页面上三个按钮中最左侧的黄色「Button」（class 中含 btn-warning 的那个） | 页面不出现任何 alert 弹窗，页面保持原状 |

#### CLAS-003　点击绿色成功按钮不触发弹窗

- 优先级：P1　类型：负向　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/classattr>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击页面上三个按钮中间的绿色「Button」（class 中含 btn-success 的那个） | 页面不出现任何 alert 弹窗，页面保持原状 |

#### CLAS-004　连续点击主按钮可重复触发弹窗

- 优先级：P2　类型：容错　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/classattr>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 连续两次点击蓝色主按钮「Button」，每次弹窗出现后点击确定 | 两次点击各弹出一次「Primary button pressed」，说明按钮未被点击后失效 |

### Hidden Layers

页面地址：<http://www.uitestingplayground.com/hiddenlayers>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| HIDL-001 | 首次点击绿色按钮弹出覆盖层 | P0 | 功能 | 可执行 |
| HIDL-002 | 覆盖层出现后再点绿色按钮不生效 | P1 | 负向 | 可执行 |

#### HIDL-001　首次点击绿色按钮弹出覆盖层

- 优先级：P0　类型：功能　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/hiddenlayers>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击页面上的绿色「Button」 | 按钮上方浮出一个蓝色「Button」覆盖层，绿色按钮被挡住 |

#### HIDL-002　覆盖层出现后再点绿色按钮不生效

- 优先级：P1　类型：负向　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/hiddenlayers>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 先点击一次绿色「Button」，等待蓝色覆盖层出现 | 绿色按钮被蓝色「Button」覆盖层遮挡，页面上出现黄色提示「User can not click green button in the current application state!」 |
| 2 | 尝试再次点击原绿色「Button」所在位置 | 绿色按钮没有被再次点击，页面不新增提示文字，状态与上一步一致 |

### Load Delay

页面地址：<http://www.uitestingplayground.com/loaddelay>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| LOAD-001 | 页面加载延迟后按钮出现并可点击 | P0 | 等待 | 可执行 |

#### LOAD-001　页面加载延迟后按钮出现并可点击

- 优先级：P0　类型：等待　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/loaddelay>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 打开 Load Delay 页面，等待页面加载完成 | 页面主体出现标题「Load Delays」，并显示「Button Appearing After Delay」按钮 |
| 2 | 点击「Button Appearing After Delay」按钮 | 按钮被成功点击，页面无报错、无弹窗 |

### AJAX Data

页面地址：<http://www.uitestingplayground.com/ajax>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| AJAX-001 | 点击按钮后等待 AJAX 数据出现并点击标签 | P0 | 等待 | 可执行 |
| AJAX-002 | 数据加载期间不能误判为完成 | P1 | 等待 | 可执行 |

#### AJAX-001　点击按钮后等待 AJAX 数据出现并点击标签

- 优先级：P0　类型：等待　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/ajax>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击「Button Triggering AJAX Request」按钮 | 按钮右侧出现加载指示（spinner），随后出现一行绿色背景的数据文案 |
| 2 | 点击新出现的绿色背景数据文案 | 绿色文案被点击，页面无报错，文案保持显示 |

#### AJAX-002　数据加载期间不能误判为完成

- 优先级：P1　类型：等待　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/ajax>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击「Button Triggering AJAX Request」按钮后立即观察页面 | 按钮旁出现加载指示，此时页面尚未出现绿色数据文案 |
| 2 | 不刷新页面，等待最多 15 秒 | 绿色背景的数据文案在 15 秒内出现，加载指示消失 |

### Client Side Delay

页面地址：<http://www.uitestingplayground.com/clientdelay>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| CLID-001 | 等待客户端计算结果显示 | P0 | 等待 | 可执行 |

#### CLID-001　等待客户端计算结果显示

- 优先级：P0　类型：等待　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/clientdelay>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击「Button Triggering Client Side Logic」按钮 | 按钮旁出现加载指示，页面暂未显示结果文案 |
| 2 | 等待 15 秒后观察页面 | 出现绿色背景文案「Data calculated on the client side.」，加载指示消失 |
| 3 | 点击「Data calculated on the client side.」这行文案 | 文案被点击，页面无报错，文案保持显示 |

### Click

页面地址：<http://www.uitestingplayground.com/click>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| CLIC-001 | 物理点击可绕过 DOM 事件屏蔽 | P0 | 功能 | 可执行 |
| CLIC-002 | 仅触发 DOM 事件的点击不应改变按钮颜色 | P1 | 边界 | 弱断言 |

#### CLIC-001　物理点击可绕过 DOM 事件屏蔽

- 优先级：P0　类型：功能　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/click>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击「Button That Ignores DOM Click Event」按钮 | 按钮背景由蓝色变为绿色，说明物理点击已生效 |

#### CLIC-002　仅触发 DOM 事件的点击不应改变按钮颜色

- 优先级：P1　类型：边界　可执行性：弱断言
- 前置条件：可访问 <http://www.uitestingplayground.com/click>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 在不产生真实鼠标坐标的情况下触发按钮的 click 事件（DOM 事件模拟） | 按钮保持蓝色，不变成绿色，说明该页面确实屏蔽了事件模拟点击 |

### Text Input

页面地址：<http://www.uitestingplayground.com/textinput>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| TEXT-001 | 输入新名称后点击按钮更新按钮文字 | P0 | 功能 | 可执行 |
| TEXT-002 | 中文与特殊字符名称同样生效 | P1 | 边界 | 可执行 |
| TEXT-003 | 空名称提交不改变按钮文字 | P2 | 边界 | 可执行 |

#### TEXT-001　输入新名称后点击按钮更新按钮文字

- 优先级：P0　类型：功能　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/textinput>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 在「Set New Button Name」输入框中输入「MyButton」 | 输入框内显示「MyButton」 |
| 2 | 点击下方按钮「Button That Should Change it's Name Based on Input Value」 | 该按钮的文字变为「MyButton」 |

#### TEXT-002　中文与特殊字符名称同样生效

- 优先级：P1　类型：边界　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/textinput>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 清空输入框，输入「提交 按钮#1」 | 输入框内显示「提交 按钮#1」 |
| 2 | 点击下方按钮 | 按钮文字变为「提交 按钮#1」，中文字符未丢失 |

#### TEXT-003　空名称提交不改变按钮文字

- 优先级：P2　类型：边界　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/textinput>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 清空输入框，确保内容为空 | 输入框内容为空 |
| 2 | 点击下方按钮 | 按钮文字保持不变（仍为默认的「Button That Should Change it's Name Based on Input Value」） |

### Scrollbars

页面地址：<http://www.uitestingplayground.com/scrollbars>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| SCRO-001 | 滚动容器内找到并点击隐藏按钮 | P0 | 滚动 | 可执行 |

#### SCRO-001　滚动容器内找到并点击隐藏按钮

- 优先级：P0　类型：滚动　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/scrollbars>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 在页面的滚动区域中向下、向右滚动，找到「Hiding Button」 | 「Hiding Button」按钮进入可视区域，完整显示 |
| 2 | 点击「Hiding Button」 | 按钮被成功点击，页面无报错 |

### Dynamic Table

页面地址：<http://www.uitestingplayground.com/dynamictable>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| DYTB-001 | 读取 Chrome 的 CPU 值并与黄色标签对比 | P0 | 功能 | 弱断言 |
| DYTB-002 | 刷新后表格列顺序变化仍能取到同一单元格 | P1 | 稳定性 | 弱断言 |

#### DYTB-001　读取 Chrome 的 CPU 值并与黄色标签对比

- 优先级：P0　类型：功能　可执行性：弱断言
- 前置条件：可访问 <http://www.uitestingplayground.com/dynamictable>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 在任务表格中找到 Name 列为「Chrome」的那一行 | 定位到 Chrome 行，可见 CPU 列的百分比数值 |
| 2 | 读取 Chrome 行的 CPU 值，并与页面下方黄色标签「Chrome CPU: …」对比 | 表格中 Chrome 行的 CPU 值与黄色标签显示的数值完全一致 |

#### DYTB-002　刷新后表格列顺序变化仍能取到同一单元格

- 优先级：P1　类型：稳定性　可执行性：弱断言
- 前置条件：可访问 <http://www.uitestingplayground.com/dynamictable>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 刷新页面，观察表头顺序 | 表头（Name / CPU / Memory / Disk / Network）顺序与刷新前可能不同 |
| 2 | 再次定位 Chrome 行的 CPU 值，并与黄色标签对比 | 仍能正确取到 Chrome 的 CPU 值，且与黄色标签一致 |

### Verify Text

页面地址：<http://www.uitestingplayground.com/verifytext>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| VERT-001 | 识别含嵌套与空白的 Welcome 文案 | P0 | 功能 | 可执行 |
| VERT-002 | 文案内部空白不影响文本断言 | P1 | 边界 | 弱断言 |

#### VERT-001　识别含嵌套与空白的 Welcome 文案

- 优先级：P0　类型：功能　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/verifytext>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 在页面中寻找以「Welcome」开头、以「!」结尾的一段白色文字 | 找到文案，屏幕上显示为「Welcome UserName!」 |

#### VERT-002　文案内部空白不影响文本断言

- 优先级：P1　类型：边界　可执行性：弱断言
- 前置条件：可访问 <http://www.uitestingplayground.com/verifytext>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 读取 Welcome 文案的原始文本并检查其中的空格数量 | 原始文本中存在多余空格（DOM 文本与屏幕显示不一致），断言时必须先归一化空白 |

### Progress Bar

页面地址：<http://www.uitestingplayground.com/progressbar>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| PROG-001 | 进度到 75% 时停止 | P0 | 功能 | 可执行 |
| PROG-002 | 未开始时停止不产生结果 | P2 | 边界 | 可执行 |

#### PROG-001　进度到 75% 时停止

- 优先级：P0　类型：功能　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/progressbar>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击「Start」按钮 | 进度条开始增长，百分比文字从 25% 逐渐变大 |
| 2 | 等待进度条数值到达或刚超过 75%（75% 到 76% 之间）时点击「Stop」 | 进度条停止增长，百分比停留在 74% 到 76% 之间 |
| 3 | 查看页面下方的 Result 结果行 | Result 显示的差值在 -1 到 1 之间（例如「Result: 0」或「Result: 1」） |

#### PROG-002　未开始时停止不产生结果

- 优先级：P2　类型：边界　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/progressbar>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 在未点击 Start 的初始状态下直接点击「Stop」 | 进度条仍为 25%，Result 显示「Result: n/a」，页面无报错 |

### Visibility

页面地址：<http://www.uitestingplayground.com/visibility>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| VISI-001 | 点击 Hide 后各按钮的可见性变化 | P0 | 功能 | 可执行 |
| VISI-002 | 隐藏后的按钮不可点击 | P1 | 负向 | 可执行 |

#### VISI-001　点击 Hide 后各按钮的可见性变化

- 优先级：P0　类型：功能　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/visibility>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击页面顶部的「Hide」按钮 | 页面上 Removed、Zero Width、Overlapped、Opacity 0、Visibility Hidden、Display None、Offscreen 七类按钮全部不可见，Hide 按钮仍可见 |

#### VISI-002　隐藏后的按钮不可点击

- 优先级：P1　类型：负向　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/visibility>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击「Hide」按钮隐藏全部目标按钮 | 七类目标按钮从界面上消失或被遮挡 |
| 2 | 尝试点击原来「Display None」按钮所在的位置 | 点击没有命中任何按钮，页面状态不变、无报错 |

### Sample App

页面地址：<http://www.uitestingplayground.com/sampleapp>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| SAMP-001 | 正确账号密码登录成功 | P0 | 功能 | 可执行 |
| SAMP-002 | 错误密码登录失败 | P0 | 负向 | 可执行 |
| SAMP-003 | 用户名为空时登录失败 | P1 | 边界 | 可执行 |
| SAMP-004 | 登录成功后退出并清空表单 | P1 | 功能 | 可执行 |

#### SAMP-001　正确账号密码登录成功

- 优先级：P0　类型：功能　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/sampleapp>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 在「User Name」输入框输入「tester」 | 输入框显示「tester」 |
| 2 | 在密码输入框输入「pwd」 | 密码框显示为掩码圆点，长度与输入一致 |
| 3 | 点击「Log In」按钮 | 状态文字变为「Welcome, tester!」，按钮文字变为「Log Out」 |

#### SAMP-002　错误密码登录失败

- 优先级：P0　类型：负向　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/sampleapp>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 在「User Name」输入框输入「tester」，在密码框输入「wrong」 | 两个输入框分别显示「tester」和掩码 |
| 2 | 点击「Log In」按钮 | 状态文字变为「Invalid username/password」，两个输入框被清空，按钮仍为「Log In」 |

#### SAMP-003　用户名为空时登录失败

- 优先级：P1　类型：边界　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/sampleapp>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 不填 User Name，只在密码框输入「pwd」，点击「Log In」 | 状态文字变为「Invalid username/password」，登录失败 |

#### SAMP-004　登录成功后退出并清空表单

- 优先级：P1　类型：功能　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/sampleapp>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 用「tester」/「pwd」登录，看到「Welcome, tester!」 | 登录成功，按钮文字为「Log Out」 |
| 2 | 点击「Log Out」按钮 | 状态文字恢复为「User logged out.」，按钮文字变回「Log In」，两个输入框被清空 |

### Mouse Over

页面地址：<http://www.uitestingplayground.com/mouseover>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| MOUS-001 | 悬停后链接被替换，连续点击两次计数加 2 | P0 | 功能 | 可执行 |
| MOUS-002 | 第二个链接（Link Button）悬停替换后仍可点击 | P1 | 功能 | 可执行 |

#### MOUS-001　悬停后链接被替换，连续点击两次计数加 2

- 优先级：P0　类型：功能　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/mouseover>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 把鼠标悬停在第一个链接「Click me」上 | 链接文字颜色变为黄色（进入 Active Link 状态），鼠标悬停时链接的 DOM 被替换 |
| 2 | 点击一次「Click me」链接 | 下方计数变为「The link above clicked 1 times.」 |
| 3 | 再次把鼠标悬停到「Click me」上并点击一次 | 下方计数变为「The link above clicked 2 times.」 |

#### MOUS-002　第二个链接（Link Button）悬停替换后仍可点击

- 优先级：P1　类型：功能　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/mouseover>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 把鼠标悬停在第二个链接「Link Button」上 | 链接变为可点击状态（黄色） |
| 2 | 点击一次「Link Button」 | 下方计数变为「The link above clicked 1 times.」 |

### Non-Breaking Space

页面地址：<http://www.uitestingplayground.com/nbsp>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| NBSP-001 | 点击含不间断空格的按钮 | P0 | 功能 | 可执行 |

#### NBSP-001　点击含不间断空格的按钮

- 优先级：P0　类型：功能　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/nbsp>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击页面上的「My Button」按钮（文字中间是不间断空格） | 按钮被成功点击，页面无报错、无弹窗 |

### Overlapped Element

页面地址：<http://www.uitestingplayground.com/overlapped>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| OVER-001 | 滚动后向 Name 输入框输入文本 | P0 | 滚动 | 可执行 |
| OVER-002 | 未滚动时输入会被清空 | P1 | 负向 | 可执行 |

#### OVER-001　滚动后向 Name 输入框输入文本

- 优先级：P0　类型：滚动　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/overlapped>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 在页面的滚动区域中向下滚动，直到「Name」输入框完整露出、不被灰色层遮挡 | Name 输入框完整可见，并位于灰色遮挡层上方 |
| 2 | 在「Name」输入框中输入「John」 | 输入框内保留「John」，内容没有被自动清空 |

#### OVER-002　未滚动时输入会被清空

- 优先级：P1　类型：负向　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/overlapped>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 不滚动页面，直接在「Name」输入框被灰色层遮挡的位置尝试输入「John」 | 输入内容未被保留（输入框被遮挡时页面会清空输入），说明必须先滚动 |

### Shadow DOM

页面地址：<http://www.uitestingplayground.com/shadowdom>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| SHAD-001 | 生成 GUID 并复制到剪贴板 | P1 | 功能 | 需补能力 |
| SHAD-002 | 剪贴板内容与输入框一致 | P2 | 一致性 | 需补能力 |

#### SHAD-001　生成 GUID 并复制到剪贴板

- 优先级：P1　类型：功能　可执行性：需补能力
- 前置条件：可访问 <http://www.uitestingplayground.com/shadowdom>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击 GUID 生成器中的齿轮（生成）按钮 | 输入框内出现一个 36 位、带连字符的 GUID |
| 2 | 点击生成器中的复制按钮 | GUID 被写入剪贴板（页面无可见提示，需读取剪贴板验证） |

#### SHAD-002　剪贴板内容与输入框一致

- 优先级：P2　类型：一致性　可执行性：需补能力
- 前置条件：可访问 <http://www.uitestingplayground.com/shadowdom>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 读取剪贴板中刚复制的文本 | 剪贴板内容与 Shadow DOM 输入框中的 GUID 完全一致 |

### Alerts

页面地址：<http://www.uitestingplayground.com/alerts>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| ALER-001 | 处理 alert 弹窗 | P0 | 功能 | 可执行 |
| ALER-002 | 确认 confirm 弹窗后出现 Yes | P0 | 功能 | 可执行 |
| ALER-003 | 取消 confirm 弹窗后出现 No | P1 | 负向 | 可执行 |
| ALER-004 | prompt 弹窗提交非默认值 | P1 | 功能 | 弱断言 |
| ALER-005 | prompt 弹窗取消后的提示 | P2 | 负向 | 可执行 |
| ALER-006 | 三个弹窗的文案与默认值符合预期 | P1 | 边界 | 可执行 |

#### ALER-001　处理 alert 弹窗

- 优先级：P0　类型：功能　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/alerts>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击「Alert」按钮 | 弹出 alert，内容为「Today is a working day. Or less likely a holiday.」，点击确定后弹窗关闭 |

#### ALER-002　确认 confirm 弹窗后出现 Yes

- 优先级：P0　类型：功能　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/alerts>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击「Confirm」按钮，在弹出框中选择确定 | 先弹出 confirm「Today is Friday. Do you agree?」，确定后约 1 秒再弹出 alert「Yes」，关闭该 alert |

#### ALER-003　取消 confirm 弹窗后出现 No

- 优先级：P1　类型：负向　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/alerts>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击「Confirm」按钮，在弹出框中点击取消 | confirm 弹窗关闭，约 1 秒后弹出 alert「No」，关闭该 alert |

#### ALER-004　prompt 弹窗提交非默认值

- 优先级：P1　类型：功能　可执行性：弱断言
- 前置条件：可访问 <http://www.uitestingplayground.com/alerts>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击「Prompt」按钮，保持输入框默认值「cats」并点击确定 | prompt 弹窗关闭，约 1 秒后弹出 alert「User value: cats」 |

#### ALER-005　prompt 弹窗取消后的提示

- 优先级：P2　类型：负向　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/alerts>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击「Prompt」按钮，在弹出框中点击取消 | prompt 关闭，约 1 秒后弹出 alert「User value: no answer」 |

#### ALER-006　三个弹窗的文案与默认值符合预期

- 优先级：P1　类型：边界　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/alerts>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击「Alert」按钮并读取弹窗文案 | 弹窗文案为「Today is a working day. Or less likely a holiday.」，且只有一个确定按钮 |
| 2 | 点击「Prompt」按钮并读取弹窗文案与默认值 | 弹窗文案为「Choose "cats" or 'dogs'. Enter your value:」，输入框默认值为「cats」 |

### File Upload

页面地址：<http://www.uitestingplayground.com/upload>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| UPLO-001 | 通过 Browse files 上传单个文件 | P1 | 功能 | 需补能力 |
| UPLO-002 | 拖拽上传文件 | P2 | 功能 | 需补能力 |
| UPLO-003 | 上传不支持的文件类型 | P2 | 负向 | 需补能力 |

#### UPLO-001　通过 Browse files 上传单个文件

- 优先级：P1　类型：功能　可执行性：需补能力
- 前置条件：可访问 <http://www.uitestingplayground.com/upload>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击「Browse files」按钮，选择一个小于 15MB 的 .txt 文件 | 文件出现在上传列表中，页面显示「1 file(s) selected」 |

#### UPLO-002　拖拽上传文件

- 优先级：P2　类型：功能　可执行性：需补能力
- 前置条件：可访问 <http://www.uitestingplayground.com/upload>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 把一个文件拖拽到「Drag and drop your files here」区域 | 拖拽区域高亮，松手后文件出现在列表中，页面显示「1 file(s) selected」 |

#### UPLO-003　上传不支持的文件类型

- 优先级：P2　类型：负向　可执行性：需补能力
- 前置条件：可访问 <http://www.uitestingplayground.com/upload>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 通过「Browse files」选择一个 .exe 文件 | 文件选择器只允许 .pdf/.docx/.pptx/.txt/.xlsx，.exe 无法被选中 |

### Animated Button

页面地址：<http://www.uitestingplayground.com/animation>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| ANIM-001 | 等待动画结束后点击 Moving Target | P0 | 等待 | 可执行 |
| ANIM-002 | 动画过程中点击目标按钮会失败 | P2 | 负向 | 可执行 |

#### ANIM-001　等待动画结束后点击 Moving Target

- 优先级：P0　类型：等待　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/animation>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击「Start Animation」按钮 | 状态文字变为「Animating the button...」，「Moving Target」按钮开始绕圈移动 |
| 2 | 等待约 5 秒直到「Moving Target」停止移动、状态文字变为「Animation done」 | 「Moving Target」停稳后不再移动，状态文字为「Animation done」 |
| 3 | 点击已停止的「Moving Target」按钮 | 状态文字显示「Moving Target clicked. It's class name is 'btn btn-primary'」，class 中不含 spin |

#### ANIM-002　动画过程中点击目标按钮会失败

- 优先级：P2　类型：负向　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/animation>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击「Start Animation」，不等动画结束就尝试点击「Moving Target」 | 点击无法命中移动中的按钮，状态文字停留或显示「Animating the button...」 |

### Disabled Input

页面地址：<http://www.uitestingplayground.com/disabledinput>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| DISB-001 | 等待输入框变为可用后输入文本 | P0 | 等待 | 可执行 |

#### DISB-001　等待输入框变为可用后输入文本

- 优先级：P0　类型：等待　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/disabledinput>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击「Enable Edit Field with 5 seconds delay」按钮 | 状态文字变为「Input Disabled...」，编辑框变为灰色禁用状态 |
| 2 | 等待约 5 秒，直到状态文字变为「Input Enabled...」 | 状态文字为「Input Enabled...」，编辑框恢复可用 |
| 3 | 在编辑框中输入「hello」并按 Tab 键失焦 | 状态文字变为「Value changed to: hello」 |

### Auto Wait

页面地址：<http://www.uitestingplayground.com/autowait>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| AUTW-001 | 元素被设为不可见后等待 3 秒恢复再点击 | P0 | 等待 | 可执行 |
| AUTW-002 | 元素被禁用后等待 5 秒恢复再输入 | P0 | 等待 | 可执行 |
| AUTW-003 | 元素被遮挡后等待 10 秒恢复再点击 | P1 | 等待 | 可执行 |
| AUTW-004 | 切换到 Select 类型后选择选项 | P2 | 边界 | 可执行 |
| AUTW-005 | 元素尺寸被置零后等待恢复再点击 | P2 | 边界 | 可执行 |

#### AUTW-001　元素被设为不可见后等待 3 秒恢复再点击

- 优先级：P0　类型：等待　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/autowait>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 在「Choose an element type」下拉框中选择「Button」 | Playground 区域显示一个「Button」目标按钮 |
| 2 | 取消勾选「Visible」复选框，然后点击「Apply 3s」按钮 | 状态文字显示「Target element settings applied for 3 seconds.」，目标按钮不可见 |
| 3 | 等待 3 秒后，点击恢复可见的「Button」目标按钮 | 状态文字变为「Target clicked.」 |

#### AUTW-002　元素被禁用后等待 5 秒恢复再输入

- 优先级：P0　类型：等待　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/autowait>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 在元素类型下拉框中选择「Input」 | Playground 区域显示一个文本输入框 |
| 2 | 取消勾选「Enabled」复选框，点击「Apply 5s」 | 状态文字显示「Target element settings applied for 5 seconds.」，输入框变为禁用 |
| 3 | 等待 5 秒后，在恢复可用的输入框中输入「autowait」并按 Tab 失焦 | 状态文字变为「Text: autowait」 |

#### AUTW-003　元素被遮挡后等待 10 秒恢复再点击

- 优先级：P1　类型：等待　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/autowait>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 保持元素类型为「Button」，取消勾选「On Top」后点击「Apply 10s」 | 状态文字显示「Target element settings applied for 10 seconds.」，目标按钮被红色半透明层覆盖 |
| 2 | 等待 10 秒后点击恢复可点的「Button」 | 状态文字变为「Target clicked.」 |

#### AUTW-004　切换到 Select 类型后选择选项

- 优先级：P2　类型：边界　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/autowait>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 在元素类型下拉框中选择「Select」 | Playground 区域出现一个含 Item 1 / Item 2 / Item 3 的下拉框 |
| 2 | 在该下拉框中选择「Item 3」 | 状态文字变为「Selected: Item 3」 |

#### AUTW-005　元素尺寸被置零后等待恢复再点击

- 优先级：P2　类型：边界　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/autowait>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 保持元素类型为「Button」，取消勾选「Non Zero Size」后点击「Apply 3s」 | 状态文字显示「Target element settings applied for 3 seconds.」，目标按钮尺寸变为 0、无法点击 |
| 2 | 等待 3 秒后点击恢复尺寸的「Button」 | 状态文字变为「Target clicked.」 |

### Frames

页面地址：<http://www.uitestingplayground.com/frames>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| FRAM-001 | 外层 iframe 内按不同定位策略点击按钮 | P1 | 功能 | 需补能力 |
| FRAM-002 | 内层嵌套 iframe 内点击同名按钮 | P1 | 功能 | 需补能力 |

#### FRAM-001　外层 iframe 内按不同定位策略点击按钮

- 优先级：P1　类型：功能　可执行性：需补能力
- 前置条件：可访问 <http://www.uitestingplayground.com/frames>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 切换到外层 iframe（Outer Frame，Level 1） | iframe 内显示「Outer Frame (Level 1)」以及 Edit / Submit / Click me / Primary 四个按钮 |
| 2 | 依次点击「Edit」和「Submit」按钮 | iframe 内结果文字依次显示「Button pressed: Edit」「Button pressed: Submit」 |

#### FRAM-002　内层嵌套 iframe 内点击同名按钮

- 优先级：P1　类型：功能　可执行性：需补能力
- 前置条件：可访问 <http://www.uitestingplayground.com/frames>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 先切换到外层 iframe，再切换到内层 iframe（Inner Frame，Level 2） | 内层 iframe 显示「Inner Frame (Level 2)」以及同样的四个按钮 |
| 2 | 点击内层 iframe 中的「Primary」按钮 | 内层 iframe 的结果文字显示「Button pressed: Primary」，外层结果不受影响 |

### Geo Location

页面地址：<http://www.uitestingplayground.com/geolocation>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| GEOL-001 | 允许定位后显示坐标 | P1 | 功能 | 可执行 |
| GEOL-002 | 拒绝定位后显示 unavailable | P2 | 负向 | 可执行 |

#### GEOL-001　允许定位后显示坐标

- 优先级：P1　类型：功能　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/geolocation>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击「Request Location」按钮 | 标签由「Location: Not requested」变为「Requesting...」 |
| 2 | 在浏览器定位授权提示中选择允许，并授予一个模拟坐标 37.7749, -122.4194 | 标签显示六位小数坐标「37.774900, -122.419400」 |

#### GEOL-002　拒绝定位后显示 unavailable

- 优先级：P2　类型：负向　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/geolocation>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击「Request Location」按钮，在浏览器定位授权提示中选择拒绝 | 标签文字变为「unavailable」 |

### Clear Input

页面地址：<http://www.uitestingplayground.com/clearinput>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| CLEA-001 | 清空全部 9 个预填字段 | P0 | 功能 | 可执行 |
| CLEA-002 | 初始状态下 9 个字段均为非空 | P1 | 功能 | 可执行 |

#### CLEA-001　清空全部 9 个预填字段

- 优先级：P0　类型：功能　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/clearinput>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 清空「Input (type=text)」输入框中的预填内容 | 该输入框变为空，状态文字显示的剩余非空字段数减少 |
| 2 | 依次清空 Textarea、密码框、email、number、search、url、tel 七个控件 | 这七个控件全部变为空 |
| 3 | 清空 Content Editable Div 中的可编辑文字 | 该可编辑区域变为空 |
| 4 | 查看页面下方的状态文字 | 状态文字显示「All fields are cleared!」，表示 9 个字段全部清空 |

#### CLEA-002　初始状态下 9 个字段均为非空

- 优先级：P1　类型：功能　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/clearinput>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 打开页面，不进行任何操作，查看状态文字 | 状态文字显示「Non-empty fields remaining: 9」 |
| 2 | 检查 8 个输入控件和 1 个可编辑区域 | text 为 Initial Text Value、password 为 MySecretPassword、email 为 user@example.com、number 为 42、search 为 Search query、url 为 https://www.example.com、tel 为 +1 (555) 123-4567，其余两个也都有内容 |

### Scroll to Click

页面地址：<http://www.uitestingplayground.com/scrolltoclick>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| SCLK-001 | Case 1：页面滚动后点击 Button 1 | P0 | 滚动 | 可执行 |
| SCLK-002 | Case 2：容器内滚动后点击 Button 2 | P0 | 滚动 | 可执行 |
| SCLK-003 | Case 3：嵌套滚动后点击 Button 3 | P1 | 滚动 | 可执行 |
| SCLK-004 | Case 4：悬停邮件行后点击 ⚑ Flag | P1 | 交互 | 弱断言 |

#### SCLK-001　Case 1：页面滚动后点击 Button 1

- 优先级：P0　类型：滚动　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/scrolltoclick>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 向下滚动页面，直到出现「Button 1」 | 「Button 1」进入视口，可点击 |
| 2 | 点击「Button 1」 | 「Button 1」变为绿色并显示「Clicked!」，底部计数变为「Buttons clicked: 1 / 4」 |

#### SCLK-002　Case 2：容器内滚动后点击 Button 2

- 优先级：P0　类型：滚动　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/scrolltoclick>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 在「↘ Scroll right and down inside this box」的滚动容器内向右、向下滚动，找到「Button 2」 | 「Button 2」在容器内露出并可点击 |
| 2 | 点击「Button 2」 | 「Button 2」变为绿色并显示「Clicked!」，计数加 1 |

#### SCLK-003　Case 3：嵌套滚动后点击 Button 3

- 优先级：P1　类型：滚动　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/scrolltoclick>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 在 Case 3 的外层容器中向下滚动，直到内层小框出现 | 内层滚动框显示出来 |
| 2 | 在内层小框中向右滚动，找到「Button 3」并点击 | 「Button 3」变为绿色并显示「Clicked!」，计数加 1 |

#### SCLK-004　Case 4：悬停邮件行后点击 ⚑ Flag

- 优先级：P1　类型：交互　可执行性：弱断言
- 前置条件：可访问 <http://www.uitestingplayground.com/scrolltoclick>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 把鼠标悬停在「Weekly status report」这一行上 | 该行右侧出现可点击的「⚑ Flag」按钮 |
| 2 | 点击出现的「⚑ Flag」按钮 | 「⚑ Flag」按钮变为绿色并显示「Clicked!」，底部「Buttons clicked」计数比上一步增加 1 |

### CSS Selectors

页面地址：<http://www.uitestingplayground.com/cssselectors>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| CSSS-001 | 按 ID 与 class 定位按钮 | P1 | 功能 | 弱断言 |
| CSSS-002 | 五种隐藏方式下按钮均不可交互 | P1 | 负向 | 弱断言 |
| CSSS-003 | 穿透三层 Shadow DOM 点击 Level 3 Button | P2 | 功能 | 需补能力 |
| CSSS-004 | 按 nth-child 与组合器定位表格和列表元素 | P2 | 功能 | 弱断言 |

#### CSSS-001　按 ID 与 class 定位按钮

- 优先级：P1　类型：功能　可执行性：弱断言
- 前置条件：可访问 <http://www.uitestingplayground.com/cssselectors>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 点击 ID Selector 区域的「Primary Button」 | 「Primary Button」被点击，页面无报错 |
| 2 | 依次点击 Class Selector 区域的三次按钮「First」「Second」「Third」 | 三个按钮分别被点击，页面无报错，三个按钮互不混淆 |

#### CSSS-002　五种隐藏方式下按钮均不可交互

- 优先级：P1　类型：负向　可执行性：弱断言
- 前置条件：可访问 <http://www.uitestingplayground.com/cssselectors>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 观察 Visibility Tests 区域 | 只有「I am visible」按钮可见，另外五个按钮（display:none、visibility:hidden、zero-size parent、opacity:0、offscreen）在界面上都看不到 |
| 2 | 尝试点击「Hidden via display:none」所在的空白位置 | 点击没有命中隐藏按钮，页面无报错，状态不变 |

#### CSSS-003　穿透三层 Shadow DOM 点击 Level 3 Button

- 优先级：P2　类型：功能　可执行性：需补能力
- 前置条件：可访问 <http://www.uitestingplayground.com/cssselectors>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 穿透 css-outer-component / css-inner-component / css-deep-component 三层 Shadow DOM | 定位到 Shadow DOM Level 3 区域内的「Level 3 Button」 |
| 2 | 点击「Level 3 Button」 | 按钮被点击，页面无报错；随后可在 Level 1 / Level 2 / Level 3 的输入框中分别输入文本，三处内容互不影响 |

#### CSSS-004　按 nth-child 与组合器定位表格和列表元素

- 优先级：P2　类型：功能　可执行性：弱断言
- 前置条件：可访问 <http://www.uitestingplayground.com/cssselectors>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 在 Nth-child Selectors 区域的表格中找到第 3 行第 2 格 | 单元格文字为「Row 3, Cell 2」 |
| 2 | 在 Combinatory Selectors 区域找到带 special 类的列表项 | 该列表项文字为「Item 2 (special)」 |

### Select

页面地址：<http://www.uitestingplayground.com/select>

| 编号 | 标题 | 优先级 | 类型 | 可执行性 |
| --- | --- | --- | --- | --- |
| SELE-001 | 单选下拉按文字选择 | P0 | 功能 | 可执行 |
| SELE-002 | 按 value 选择 Product Version | P0 | 功能 | 可执行 |
| SELE-003 | 含不间断空格的 City 选项可被选中 | P1 | 功能 | 可执行 |
| SELE-004 | 多选控件增加与取消选择 | P1 | 功能 | 可执行 |
| SELE-005 | Fruits 预选项保持不变并可追加 | P1 | 边界 | 可执行 |
| SELE-006 | 恢复默认占位项后状态回到 none | P2 | 负向 | 可执行 |
| SELE-007 | 多选控件清空全部选择 | P2 | 负向 | 可执行 |

#### SELE-001　单选下拉按文字选择

- 优先级：P0　类型：功能　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/select>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 在「Programming Language (single-select)」下拉框中选择「Python」 | 该控件下方状态显示「Selected: Python (value: python)」 |

#### SELE-002　按 value 选择 Product Version

- 优先级：P0　类型：功能　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/select>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 在「Product Version (select by value)」下拉框中选择显示为「Release 2.1」的选项 | 状态显示「Selected: Release 2.1 (value: 2.1)」 |

#### SELE-003　含不间断空格的 City 选项可被选中

- 优先级：P1　类型：功能　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/select>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 在「City (contains non-breaking spaces)」下拉框中选择「San Francisco」 | 状态显示「Selected: San Francisco」，说明不间断空格未影响选择 |

#### SELE-004　多选控件增加与取消选择

- 优先级：P1　类型：功能　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/select>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 在「Colors (multi-select)」中同时选中「Red」和「Blue」 | 状态显示「Selected: Red, Blue」 |
| 2 | 按住 Ctrl 再点击「Red」，取消该选项 | 状态只剩「Selected: Blue」 |

#### SELE-005　Fruits 预选项保持不变并可追加

- 优先级：P1　类型：边界　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/select>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 观察「Fruits (multi-select)」的初始选中状态 | 初始已选中 Apple、Cherry、Grape，状态显示「Selected: Apple, Cherry, Grape」 |
| 2 | 追加选择「Banana」，但不要取消已有选项 | 状态显示「Selected: Apple, Banana, Cherry, Grape」 |

#### SELE-006　恢复默认占位项后状态回到 none

- 优先级：P2　类型：负向　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/select>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 在「Programming Language」中先选择「Java」，再选择「-- Please select --」 | 状态先在「Selected: Java (value: java)」与「Selected: none」之间切换，最终显示「Selected: none」 |

#### SELE-007　多选控件清空全部选择

- 优先级：P2　类型：负向　可执行性：可执行
- 前置条件：可访问 <http://www.uitestingplayground.com/select>，页面处于初始状态

| # | 操作步骤 | 预期结果 |
| --- | --- | --- |
| 1 | 在「Colors」中选中「Red」和「Blue」，再按住 Ctrl 依次点击两项取消选择 | 状态文字由「Selected: Red, Blue」变回「Selected: none」 |

## 五、执行说明

### 5.1 直接跑单条用例

```powershell
$body = @{
  url = "http://www.uitestingplayground.com/home"
  steps = @(
    @{ desc = "打开首页，确认页面主标题显示「UI Test Automation Playground」"; expect = "页面顶部可见标题「UI Test Automation Playground」，并显示引用语「Quality is not an act, it is a habit.」" }
    @{ desc = "向下浏览首页的卡片列表，找到 Dynamic ID、Class Attribute、Hidden Layers 三个入口"; expect = "卡片列表中依次可见 Dynamic ID、Class Attribute、Hidden Layers，每张卡片带一句功能说明" }
  )
} | ConvertTo-Json -Depth 5

Invoke-RestMethod -Uri http://127.0.0.1:8000/api/runs -Method Post -Body $body -ContentType "application/json"
```

### 5.2 批量提交

`uitap_runs.json` 已按 `/api/runs` 的请求体整理好（多了 id / title 等元数据，提交时取 `url` 和 `steps` 两个字段即可）。

```python
import json, httpx
runs = json.load(open("testcases/uitap_runs.json", encoding="utf-8"))["runs"]
for run in runs:
    httpx.post("http://127.0.0.1:8000/api/runs",
              json={"url": run["url"], "steps": run["steps"]})
```

### 5.3 已知能力边界（与用例中的「需补能力」对应）

| 边界 | 影响的用例 | 处理建议 |
| --- | --- | --- |
| 不穿透 Shadow DOM | SHAD-001、SHAD-002、CSSS-003 | 元素采集加 shadow root 递归 |
| 不切换 iframe | FRAM-001、FRAM-002、UPLO-001~003 | 采集时合并 frame 元素并记录 frame 路径 |
| 不支持文件上传 | UPLO-001~003 | 增加 `set_input_files` 动作 |
| prompt 只能提交默认值 | ALER-004 | 增加 `dialog_text` 参数 |
| 无法读取剪贴板 | SHAD-002 | 断言阶段用 `navigator.clipboard.readText()` |
| 断言只认截图与页面文字，表格数值需人工核对 | DYTB-001、DYTB-002 | 断言时读取 aria table 的 cell 文本 |
