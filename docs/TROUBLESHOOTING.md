# Troubleshooting (已知坑与解法)

## 1. 军师中继掉线 / `gemini-desktop-bridge` 无响应

- **现象**：提交任务报错连接失败、超时，或返回 `conversation_not_found`。
- **原因**：Windows 锁屏/休眠导致隔离桌面 UI Automation 句柄失效，或中继进程意外退出。
- **解法**：
  1. 先解锁 Windows 桌面，运行健康检查确认中继存活。
  2. 不要立刻换新 `task_id` 盲目重发（可能重复消耗额度）；先查原 `task_id` 状态，确认未提交后再重试。
  3. 长期跑任务时在系统电源设置中关闭自动休眠。

## 2. WorkBuddy 窗口未就绪（CDP 连上但找不到输入框）

- **现象**：`127.0.0.1:18491/json` 可访问，但发送提示词时报 `input element not found`。
- **原因**：Electron 主进程已起，但渲染进程还在加载插件/工作区，或者命中了 DevTools/背景页而非主聊天页。
- **解法**：
  1. `wb_cdp_client.py` 已内置目标页过滤（`type == "page"` 且 URL 匹配 `target_url_keyword`）和 `ready_timeout_seconds` 循环等待。
  2. 如果 WorkBuddy 升级后 DOM 类名变化，用浏览器打开 `http://127.0.0.1:18491/json` 找到页面，检查实际输入框与发送按钮选择器，仅需更新 `config.local.json` 中的 `input_selector` / `send_button_selector`，无需改代码。

## 3. 完工回执滞后或读到半截 JSON

- **现象**：总管检测到回执文件但 JSON 解析报 `JSONDecodeError`，或延迟很久才看到结果。
- **原因**：写入方未做原子落盘；或轮询间隔过大；或中文在 Windows 下默认 GBK 编码冲突。
- **解法**：
  1. 协议强制所有队列文件采用 `UTF-8 (无 BOM)` + 写 `.tmp` 后 `os.replace()` 原子重命名。
  2. `dispatcher.py` 默认 `poll_interval_seconds = 1.0`，回执写入 `outbox/` 的同时立刻追加 `board_events.jsonl` 并触发 Webhook，保证秒级可见。

## 4. 卡片/HTML/Canvas 回答取不到正文

- **现象**：军师或码农生成了交互式卡片/Canvas/Artifact，中继或 DOM 只抓到一行占位文字，丢掉了核心代码。
- **原因**：UI Automation 与常规 DOM 选择器难以穿透沙箱 iframe / Canvas 组件。
- **解法**：
  1. **源头阻断（默认开启）**：`config.local.json` 的 `dispatch.force_plain_text_suffix` 会自动在发给军师的提示词末尾追加「纯文本 Markdown 输出，不要卡片/HTML/SVG」。
  2. **空正文告警**：`dispatcher.py` 检测到回复长度低于 20 字符或仅含占位词时，不会静默标记成功，而是写入带告警标记的回执提醒总管人工复核或追问重出纯文本。

## 5. 端口 18491 被占用

- **现象**：`start-trio.ps1` 提示端口已被占用但目标不是 WorkBuddy。
- **解法**：运行 `Get-NetTCPConnection -LocalPort 18491 | Select OwningProcess` 查看占用进程；修改 `config.local.json` 中 `coder_cdp.debug_port` 为其他空闲高位端口（如 `18493`）即可，切勿随意强杀未知进程。
