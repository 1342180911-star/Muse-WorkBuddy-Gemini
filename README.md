# Muse-WorkBuddy-Gemini

## 项目目的

把 Muse、Gemini、WorkBuddy 三方打通，让它们可以协作。

## 作者用意

发挥 Gemini 聪明这一点、WorkBuddy 权限高这一点，Muse 作为贴身助手；用户完全不用操控，只需要语音说话，就能让他们完成想要的东西。

## Purpose

Connect Muse, Gemini, and WorkBuddy so that the three can work together.

## Author's Intent

Leverage Gemini's intelligence and WorkBuddy's broad local permissions, with Muse as a personal assistant. The user does not need to operate anything manually — simply speak, and they get the desired work done.

## 前提 / Prerequisites

本项目只是三方之间的本机协作桥接程序，**不包含**下列软件或账号，请使用者自行准备、安装并登录：

- **Windows 环境**（建议 Windows 10/11 64 位；脚本为 PowerShell，桥接依赖 Windows 桌面/UI 自动化能力）。
- **Muse**：自备账号与客户端，用于语音/自然语言入口。
- **Gemini 桌面版（Gemini Desktop）**：自备账号与桌面客户端；另需自备可用的本机 Gemini 桌面版桥接程序（CLI 或 HTTP/MCP 端点，例如 [Uderwood-TZ/gemini-desktop-bridge](https://github.com/Uderwood-TZ/gemini-desktop-bridge)），本项目不打包该桥接程序。
- **WorkBuddy 桌面版**：自备账号与桌面客户端，需支持以 `--remote-debugging-address=127.0.0.1 --remote-debugging-port=<port>` 启动本地 CDP 调试口。
- **Python 3.10 或更高版本**（安装时请勾选 `Add Python to PATH`）：https://www.python.org/downloads/
- **PowerShell 执行权限**：如脚本被策略拦截，可在当前终端执行 `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`（仅对当前窗口生效）。

> 安全提醒：CDP 调试口只允许绑定 `127.0.0.1` / `localhost`，启动脚本和代码均会拒绝其他绑定地址。详见 `docs/SECURITY.md`。

## Installation / 安装

按下列步骤在 Windows 上从零安装：

1. 完成上方「前提」中的软件、账号与 Python 安装。

2. 获取本项目：使用 `git clone <仓库地址>` 克隆，或下载发行包 ZIP 并解压到任意本地目录。

3. 打开 PowerShell，切换到项目目录：

```powershell
cd <项目目录>
```

4. 创建虚拟环境并安装依赖（本次仅需 `requirements.txt` 中的 `websocket-client`）：

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

5. 复制配置模板，生成仅存于本机的 `config.local.json`（已 gitignore，不会入库）：

```powershell
Copy-Item config.example.json config.local.json
```

6. 用文本编辑器填写 `config.local.json` 中的本机路径与地址：
   - `coder_cdp.executable_path`：本机 WorkBuddy 桌面版可执行文件的完整路径；
   - `coder_cdp.bind_host`：保持 `127.0.0.1`，`debug_port` 默认为 `18491`（被占用可改其他高位端口）；
   - `strategist_bridge.mode`：`cli` 时填写 `cli_command`（本机桥接 CLI 命令数组），`http` 时填写 `http_base_url`（本机中继地址，如 `http://127.0.0.1:18492`）；
   - `runtime_dirs`：运行时队列与日志目录，默认位于项目下的 `runtime/`，也可改为本机其他路径；
   - `board_sync.webhook_url`：如使用本地群聊看板则填写其地址，留空表示不推送。

7. 启动与停止（默认读取 `config.local.json`，也可用 `-ConfigPath` 指定其他配置文件）：

```powershell
.\scripts\start-trio.ps1
.\scripts\stop-trio.ps1
```

8. 打包或分享前，运行脱敏检查，确认输出 `Sanitize check PASSED`：

```powershell
.\scripts\sanitize-check.ps1
```

### English Quick Start

1. Prepare the prerequisites above: Windows, your own Muse, Gemini Desktop (plus a local Gemini Desktop bridge CLI/HTTP endpoint), WorkBuddy Desktop accounts and apps, and Python 3.10+.
2. Clone or unzip this repository, then `cd <project directory>` in PowerShell.
3. Create a virtual environment and install dependencies:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

4. Copy `config.example.json` to `config.local.json` (gitignored) and fill in your own local WorkBuddy executable path, loopback-only CDP port, local Gemini bridge CLI/HTTP endpoint, and runtime directories. Keep `coder_cdp.bind_host` as `127.0.0.1`.
5. Run `.\scripts\start-trio.ps1` to start and `.\scripts\stop-trio.ps1` to stop.
6. Before sharing or publishing, run `.\scripts\sanitize-check.ps1` and confirm `Sanitize check PASSED`.

## Documentation / 文档

- `docs/PROTOCOL.md` — task file format, confirmation protocol, and board events
- `docs/TROUBLESHOOTING.md` — known issues and fixes
- `docs/SECURITY.md` — localhost-only debugging port and process hygiene
- `THIRD_PARTY_NOTICES.md` — third-party dependency sources and licenses

## License / 许可

本项目采用 **MIT No Claude** 许可（见 `LICENSE`）：整体遵循 MIT License 全文，并附加一条限制条款——Anthropic, PBC 及其关联方、子公司不得使用、复制、修改或分发本软件。

This project is licensed under **MIT No Claude** (see `LICENSE`): the full MIT License applies, plus an additional term prohibiting Anthropic, PBC and its affiliates and subsidiaries from using, copying, modifying, or distributing this Software.
