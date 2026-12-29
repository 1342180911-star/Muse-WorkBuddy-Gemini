import json
import subprocess
import time
import urllib.error
import urllib.request
from typing import Any, Dict


class StrategistBridgeError(RuntimeError):
    pass


class GeminiBridgeClient:
    """
    军师 AI（Gemini Desktop）桥接适配器。
    支持两种本机集成方式（均不绑定第三方源码，由 config.local.json 指定）：
    1. mode == "http": 对接本地中继 HTTP 服务（如 http://127.0.0.1:18492）
       - GET  /health
       - POST /submit   {"task_id", "message", "repo_url", "branch", "continue_from_task_id"}
       - GET  /result/<task_id> -> {"status": "running"|"completed"|"failed", "reply": "..."}
    2. mode == "cli": 调用本地桥接脚本，经 stdin 传入 JSON，stdout 返回 JSON {"status", "reply", "error"}
    """

    def __init__(self, cfg: Dict[str, Any]) -> None:
        bcfg = cfg["strategist_bridge"]
        self.mode = str(bcfg.get("mode", "cli")).lower()
        self.cli_command = list(bcfg.get("cli_command", []))
        self.http_base_url = str(bcfg.get("http_base_url", "http://127.0.0.1:18492")).rstrip("/")
        self.health_timeout = float(bcfg.get("health_timeout_seconds", 10))
        self.poll_interval = float(bcfg.get("task_poll_interval_seconds", 3.0))
        self.default_timeout = float(bcfg.get("default_timeout_seconds", 480))
        self.plain_text_suffix = str(cfg.get("dispatch", {}).get("force_plain_text_suffix", ""))

    def health_check(self) -> bool:
        if self.mode == "http":
            try:
                with urllib.request.urlopen(
                    f"{self.http_base_url}/health", timeout=self.health_timeout
                ) as resp:
                    return resp.status == 200
            except (urllib.error.URLError, TimeoutError):
                return False
        if self.mode == "cli":
            return len(self.cli_command) > 0
        return False

    def dispatch_and_wait(self, task: Dict[str, Any]) -> str:
        task_id = str(task["task_id"])
        prompt = str(task["prompt"])
        if self.plain_text_suffix and self.plain_text_suffix.strip() not in prompt:
            prompt = prompt + self.plain_text_suffix

        payload = {
            "task_id": task_id,
            "message": prompt,
            "repo_url": task.get("repo_url", ""),
            "branch": task.get("branch", ""),
            "continue_from_task_id": task.get("meta", {}).get("continue_from_task_id", ""),
        }
        timeout = float(task.get("timeout_seconds", self.default_timeout))

        if self.mode == "http":
            return self._run_http(task_id, payload, timeout)
        if self.mode == "cli":
            return self._run_cli(payload, timeout)
        raise StrategistBridgeError(f"Unsupported strategist_bridge.mode: {self.mode}")

    def _run_http(self, task_id: str, payload: Dict[str, Any], timeout: float) -> str:
        req = urllib.request.Request(
            f"{self.http_base_url}/submit",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                if resp.status >= 400:
                    raise StrategistBridgeError(f"Bridge submit HTTP {resp.status}")
        except (urllib.error.URLError, TimeoutError) as exc:
            raise StrategistBridgeError(f"Bridge submit failed: {exc}") from exc

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            time.sleep(self.poll_interval)
            try:
                with urllib.request.urlopen(
                    f"{self.http_base_url}/result/{task_id}", timeout=15
                ) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
                # 中继短暂抖动不立刻判死，继续在超时窗口内重查原 task_id
                continue

            status = str(data.get("status", "")).lower()
            if status == "completed":
                return str(data.get("reply", "")).strip()
            if status in ("failed", "not_submitted", "conversation_not_found"):
                raise StrategistBridgeError(
                    f"Bridge returned {status}: {data.get('error', data)}"
                )

        raise StrategistBridgeError(
            f"Strategist task {task_id} timed out after {timeout}s (check bridge before retrying)"
        )

    def _run_cli(self, payload: Dict[str, Any], timeout: float) -> str:
        if not self.cli_command:
            raise StrategistBridgeError("strategist_bridge.cli_command is empty")
        try:
            proc = subprocess.run(
                self.cli_command,
                input=json.dumps(payload, ensure_ascii=False),
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise StrategistBridgeError(f"Bridge CLI timed out after {timeout}s") from exc

        if proc.returncode != 0:
            raise StrategistBridgeError(
                f"Bridge CLI exited {proc.returncode}: {proc.stderr.strip()}"
            )

        try:
            data = json.loads(proc.stdout.strip())
        except json.JSONDecodeError as exc:
            raise StrategistBridgeError(
                f"Bridge CLI returned non-JSON output: {proc.stdout[:200]}"
            ) from exc

        if str(data.get("status", "")).lower() != "completed":
            raise StrategistBridgeError(f"Bridge CLI failed: {data}")
        return str(data.get("reply", "")).strip()
