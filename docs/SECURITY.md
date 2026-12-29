# Security, Process Hygiene & Privacy Boundaries

## 1. CDP 调试口只绑 `127.0.0.1` 的风险说明

WorkBuddy 调试口使用 Chrome DevTools Protocol（默认 `127.0.0.1:18491`）。

- **为什么必须写死 `127.0.0.1`**：如果绑定 `0.0.0.0` 或局域网 IP，同一 Wi-Fi/内网中的任何设备都能无鉴权连接 DevTools，执行任意 JS 并读取本地项目文件。`src/config_loader.py` 与 `scripts/start-trio.ps1` 均强制校验 `bind_host == "127.0.0.1"`，非回环地址直接拒绝启动。
- **仍存在的本机风险**：绑定 `127.0.0.1` 只能隔离外部网络，无法隔离**本机同一系统用户下的其他恶意进程**（或开启了端口转发的代理工具）。因此：
  1. 不要在多人共享账户的机器上常驻开启调试口。
  2. 不要把 `18491` 加入任何内网穿透（frp/ngrok/Cloudflare Tunnel）或局域网端口映射。
  3. 任务结束后及时运行 `scripts/stop-trio.ps1` 关闭托管实例。

## 2. 绝不乱杀进程的清理原则

Electron 类应用（WorkBuddy、VS Code、浏览器等）通常有大量同名子进程，直接执行 `taskkill /IM electron.exe /F` 或按窗口标题模糊杀进程会导致用户未保存工作丢失甚至误杀其他软件。

本项目的硬性清理原则：

1. **启动登记**：`start-trio.ps1` 仅记录自己拉起的进程 PID、进程名与专属启动标记 `--Muse-WorkBuddy-Gemini-managed` 到 `runtime/pids.json`。
2. **复用不杀**：如果启动时发现 WorkBuddy 已在目标端口运行（由用户手动打开），只复用连接，不写入托管 PID，停机脚本绝不关闭它。
3. **三重要素核对**：`stop-trio.ps1` 停止进程前，必须同时核对：
   - PID 存在；
   - 进程名匹配记录值；
   - 命令行包含 `--Muse-WorkBuddy-Gemini-managed`（针对托管 WorkBuddy）或 `dispatcher.py`（针对调度器）。
   任一项不匹配则跳过并打印警告，绝不强杀。

## 3. 隐私与仓库边界

- **本地配置隔离**：所有本机路径、目标仓库地址、Webhook 仅存于 `config.local.json`，已被 `.gitignore` 屏蔽。
- **最小授权原则**：使用军师任务模式导入私有仓库时，只导入当前任务所需的单个仓库/分支，不把包含密钥的根目录整个交给隔离桌面。
- **发布前强制脱敏**：执行 `.\scripts\sanitize-check.ps1`，确认 0 命中后再打包或推送。
