import json
import time
import urllib.error
import urllib.request
from typing import Any, Dict, Optional

import websocket


class WorkBuddyCDPError(RuntimeError):
    pass


class WorkBuddyCDPClient:
    """
    码农 AI（WorkBuddy Desktop）本地 CDP 客户端。
    仅连接 127.0.0.1:<debug_port>，实现窗口就绪检测、提示词注入发送与回复稳定抓取。
    """

    def __init__(self, cfg: Dict[str, Any]) -> None:
        ccfg = cfg["coder_cdp"]
        self.host = str(ccfg.get("bind_host", "127.0.0.1"))
        if self.host not in ("127.0.0.1", "localhost"):
            raise ValueError(f"Refusing non-loopback CDP host: {self.host}")
        self.port = int(ccfg.get("debug_port", 18491))
        self.target_keyword = str(ccfg.get("target_url_keyword", ""))
        self.input_selector = str(ccfg.get("input_selector", "textarea, [contenteditable='true']"))
        self.send_selector = str(ccfg.get("send_button_selector", "button[type='submit']"))
        self.response_selector = str(ccfg.get("response_selector", ".message-assistant"))
        self.generating_selector = str(ccfg.get("generating_selector", ".is-streaming"))
        self.ready_timeout = float(ccfg.get("ready_timeout_seconds", 30))
        self.stable_window = float(ccfg.get("stable_window_seconds", 4.0))
        self._msg_id = 0

    def _discover_ws_url(self) -> Optional[str]:
        url = f"http://{self.host}:{self.port}/json"
        try:
            with urllib.request.urlopen(url, timeout=3) as resp:
                targets = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
            return None

        pages = [t for t in targets if t.get("type") == "page" and t.get("webSocketDebuggerUrl")]
        if not pages:
            return None
        if self.target_keyword:
            for p in pages:
                if self.target_keyword in str(p.get("url", "")):
                    return str(p["webSocketDebuggerUrl"])
        return str(pages[0]["webSocketDebuggerUrl"])

    def _cdp_eval(self, ws: websocket.WebSocket, expression: str) -> Any:
        self._msg_id += 1
        req_id = self._msg_id
        ws.send(
            json.dumps(
                {
                    "id": req_id,
                    "method": "Runtime.evaluate",
                    "params": {"expression": expression, "returnByValue": True},
                }
            )
        )
        while True:
            raw = ws.recv()
            msg = json.loads(raw)
            if msg.get("id") == req_id:
                if "error" in msg:
                    raise WorkBuddyCDPError(f"CDP error: {msg['error']}")
                result = msg.get("result", {}).get("result", {})
                return result.get("value")

    def wait_until_ready(self) -> str:
        deadline = time.monotonic() + self.ready_timeout
        while time.monotonic() < deadline:
            ws_url = self._discover_ws_url()
            if ws_url:
                try:
                    ws = websocket.create_connection(ws_url, timeout=5)
                    try:
                        expr = f"Boolean(document.querySelector({json.dumps(self.input_selector)}))"
                        if self._cdp_eval(ws, expr):
                            return ws_url
                    finally:
                        ws.close()
                except Exception:
                    pass
            time.sleep(1.0)
        raise WorkBuddyCDPError(
            f"WorkBuddy CDP window not ready on {self.host}:{self.port} within {self.ready_timeout}s"
        )

    def dispatch_and_wait(self, task: Dict[str, Any]) -> str:
        ws_url = self.wait_until_ready()
        prompt = str(task["prompt"])
        timeout = float(task.get("timeout_seconds", 600))

        ws = websocket.create_connection(ws_url, timeout=15)
        try:
            # 记录发送前已有回复条数
            count_expr = f"document.querySelectorAll({json.dumps(self.response_selector)}).length"
            before_count = int(self._cdp_eval(ws, count_expr) or 0)

            # 注入文本并触发发送（兼容 textarea 与 contenteditable）
            inject_js = f"""
            (() => {{
              const el = document.querySelector({json.dumps(self.input_selector)});
              if (!el) return "NO_INPUT";
              el.focus();
              const text = {json.dumps(prompt)};
              if (el.tagName === "TEXTAREA" || el.tagName === "INPUT") {{
                const setter = Object.getOwnPropertyDescriptor(
                  Object.getPrototypeOf(el), "value"
                )?.set;
                if (setter) setter.call(el, text);
                else el.value = text;
                el.dispatchEvent(new Event("input", {{ bubbles: true }}));
              }} else {{
                el.innerText = text;
                el.dispatchEvent(new InputEvent("input", {{ bubbles: true, data: text }}));
              }}
              const btn = document.querySelector({json.dumps(self.send_selector)});
              if (btn && !btn.disabled) {{
                btn.click();
                return "CLICKED";
              }}
              el.dispatchEvent(new KeyboardEvent("keydown", {{ key: "Enter", code: "Enter", bubbles: true }}));
              return "ENTER_SENT";
            }})()
            """
            send_state = self._cdp_eval(ws, inject_js)
            if send_state == "NO_INPUT":
                raise WorkBuddyCDPError("Input element disappeared before sending")

            # 轮询新回复并等待内容在 stable_window 秒内不再变化且不在生成态
            deadline = time.monotonic() + timeout
            last_text = ""
            stable_since: Optional[float] = None

            read_js = f"""
            (() => {{
              const nodes = document.querySelectorAll({json.dumps(self.response_selector)});
              const generating = Boolean(document.querySelector({json.dumps(self.generating_selector)}));
              const latest = nodes.length > {before_count}
                ? (nodes[nodes.length - 1].innerText || "") : "";
              return {{ count: nodes.length, generating, latest }};
            }})()
            """

            while time.monotonic() < deadline:
                time.sleep(1.5)
                state = self._cdp_eval(ws, read_js) or {}
                generating = bool(state.get("generating", False))
                latest = str(state.get("latest", "")).strip()

                if latest and latest == last_text and not generating:
                    if stable_since is None:
                        stable_since = time.monotonic()
                    elif time.monotonic() - stable_since >= self.stable_window:
                        return latest
                else:
                    last_text = latest
                    stable_since = None

            raise WorkBuddyCDPError(f"WorkBuddy task {task['task_id']} timed out after {timeout}s")
        finally:
            ws.close()
