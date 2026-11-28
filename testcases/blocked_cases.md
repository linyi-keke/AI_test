# 当前执行器无法完整覆盖的用例

| 编号 | 页面 | 标题 | 原因 |
| --- | --- | --- | --- |
| CLIC-002 | Click | 仅触发 DOM 事件的点击不应改变按钮颜色 | 弱断言 |
| DYTB-001 | Dynamic Table | 读取 Chrome 的 CPU 值并与黄色标签对比 | 弱断言 |
| DYTB-002 | Dynamic Table | 刷新后表格列顺序变化仍能取到同一单元格 | 弱断言 |
| VERT-002 | Verify Text | 文案内部空白不影响文本断言 | 弱断言 |
| SHAD-001 | Shadow DOM | 生成 GUID 并复制到剪贴板 | 需补能力 |
| SHAD-002 | Shadow DOM | 剪贴板内容与输入框一致 | 需补能力 |
| ALER-004 | Alerts | prompt 弹窗提交非默认值 | 弱断言 |
| UPLO-001 | File Upload | 通过 Browse files 上传单个文件 | 需补能力 |
| UPLO-002 | File Upload | 拖拽上传文件 | 需补能力 |
| UPLO-003 | File Upload | 上传不支持的文件类型 | 需补能力 |
| FRAM-001 | Frames | 外层 iframe 内按不同定位策略点击按钮 | 需补能力 |
| FRAM-002 | Frames | 内层嵌套 iframe 内点击同名按钮 | 需补能力 |
| SCLK-004 | Scroll to Click | Case 4：悬停邮件行后点击 ⚑ Flag | 弱断言 |
| CSSS-001 | CSS Selectors | 按 ID 与 class 定位按钮 | 弱断言 |
| CSSS-002 | CSS Selectors | 五种隐藏方式下按钮均不可交互 | 弱断言 |
| CSSS-003 | CSS Selectors | 穿透三层 Shadow DOM 点击 Level 3 Button | 需补能力 |
| CSSS-004 | CSS Selectors | 按 nth-child 与组合器定位表格和列表元素 | 弱断言 |
