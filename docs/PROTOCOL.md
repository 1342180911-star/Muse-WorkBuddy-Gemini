# Muse-WorkBuddy-Gemini Protocol (派活与回执协议)

## 1. 额度优化四步闭环

1. **总管只出提示词（Coordinator）**：不让总管直接长篇改代码，总管只负责把用户语音/自然语言拆成结构化派活单。
2. **军师做到代码级（Strategist）**：军师（Gemini Desktop 任务模式，可导入目标仓库）一次性输出完整可抄的代码级方案，且必须附加纯文本约束，禁止输出无法被桥接抓取的交互卡片/HTML/SVG。
3. **码农直接抄不先审（Coder）**：码农（WorkBuddy）拿到军师的代码级方案后直接落盘修改并跑验证，不在施工前消耗额度重新做全仓审计。
4. **抄完再审（Post-Review）**：码农产出变更摘要与测试结果回执后，再由总管或军师做定向复核。

## 2. 目录状态机

| 目录 | 含义 | 写入方 | 消费方 |
| :--- | :--- | :--- | :--- |
| `runtime/inbox/` | 新建待派活任务 | 总管 AI / 脚本 | `dispatcher.py` |
| `runtime/pending_confirm/` | 等待用户二次确认 | `dispatcher.py` | 用户 / 总管确认指令 |
| `runtime/outbox/` | 完工回执（供总管第一时间读取并播报） | `dispatcher.py` | 总管 AI / 看板 |
| `runtime/done/` | 已完成归档任务原件 | `dispatcher.py` | 审计与复盘 |
| `runtime/failed/` | 超时或执行失败任务 | `dispatcher.py` | 人工排查 |

## 3. 任务文件格式（`inbox/<task_id>.json`）

命名规则：`<task_id>.json`，`task_id` 仅允许 `[A-Za-z0-9_-]`，长度 1~64。
写入规则：**必须先写 `<task_id>.json.tmp`，写完 `flush + fsync` 后再原子重命名为 `<task_id>.json`**，防止监听器读到半截 JSON。

```json
{
  "task_id": "20261229_001",
  "target": "strategist",
  "phase": "design_code_level",
  "title": "Design rate limiter middleware",
  "repo_url": "https://github.com/<your-org>/<your-repo>",
  "branch": "main",
  "prompt": "Provide full copy-paste-ready code for ...",
  "require_confirm": true,
  "timeout_seconds": 480,
  "created_at": "2026-12-29T10:00:00+08:00",
  "meta": {
    "requested_by": "Coordinator",
    "continue_from_task_id": ""
  }
}
```

字段说明：
- `target`：`strategist`（军师）或 `coder`（码农）。
- `phase`：推荐枚举 `design_code_level` | `implement_direct` | `post_review`。
- `require_confirm`：默认继承 `config.local.json` 的 `dispatch.require_double_confirm`（默认 true）。

## 4. 二次确认协议

当 `require_confirm` 为 true 时：

1. `dispatcher.py` 将 `inbox/<task_id>.json` 移入 `pending_confirm/<task_id>.json`，并向看板写入 `awaiting_confirm` 事件。
2. 总管向用户口头/文字复述：任务ID + 目标角色 + 一句话摘要，等待用户确认。
3. 用户确认后，总管写入空标记文件 `pending_confirm/<task_id>.confirm`（若取消则写入 `pending_confirm/<task_id>.cancel`）。
4. `dispatcher.py` 检测到 `.confirm` 后立即派活，写入 `dispatched` 事件；检测到 `.cancel` 后移入 `failed/` 并写入 `cancelled` 事件。

## 5. 回执文件格式（`outbox/<task_id>.receipt.json`）

同样采用 `.tmp -> rename` 原子落盘：

```json
{
  "task_id": "20261229_001",
  "target": "strategist",
  "status": "completed",
  "started_at": "2026-12-29T10:01:02+08:00",
  "completed_at": "2026-12-29T10:03:18+08:00",
  "duration_seconds": 136.2,
  "summary": "First 200 chars of reply...",
  "reply_text": "Full plain-text response...",
  "error": ""
}
```

## 6. 群聊看板事件格式（`runtime/board_events.jsonl`）

每行一条 JSON，供群聊前端或通知服务增量轮询（例如每 3~5 秒读取文件新增行）：

```json
{
  "event_id": "evt_20261229_001_completed",
  "timestamp": "2026-12-29T10:03:18+08:00",
  "task_id": "20261229_001",
  "actor": "Strategist",
  "event_type": "completed",
  "title": "Design rate limiter middleware",
  "snippet": "Full plain-text response (truncated to 400 chars for feed)..."
}
```

`event_type` 枚举：`queued` | `awaiting_confirm` | `confirmed` | `cancelled` | `dispatched` | `completed` | `failed`。
