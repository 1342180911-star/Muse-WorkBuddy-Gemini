import json
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


class BoardSync:
    """将调度状态实时追加到 JSONL，并可选推送到本地群聊看板 Webhook。"""

    def __init__(self, cfg: Dict[str, Any]) -> None:
        self.enabled = bool(cfg.get("board_sync", {}).get("enabled", True))
        self.events_file = Path(cfg["runtime_dirs"]["board_events"])
        self.webhook_url = str(cfg.get("board_sync", {}).get("webhook_url", "")).strip()
        self.webhook_timeout = float(
            cfg.get("board_sync", {}).get("webhook_timeout_seconds", 5)
        )
        self.events_file.parent.mkdir(parents=True, exist_ok=True)

    def emit(
        self,
        task_id: str,
        actor: str,
        event_type: str,
        title: str,
        snippet: str = "",
    ) -> None:
        if not self.enabled:
            return

        payload = {
            "event_id": f"evt_{task_id}_{event_type}_{int(datetime.now().timestamp())}",
            "timestamp": now_iso(),
            "task_id": task_id,
            "actor": actor,
            "event_type": event_type,
            "title": title,
            "snippet": snippet[:400],
        }
        line = json.dumps(payload, ensure_ascii=False)
        with self.events_file.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
            f.flush()

        if self.webhook_url:
            self._post_webhook(payload)

    def _post_webhook(self, payload: Dict[str, Any]) -> None:
        req = urllib.request.Request(
            self.webhook_url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.webhook_timeout):
                pass
        except (urllib.error.URLError, TimeoutError) as exc:
            print(f"[board_sync] webhook warning (non-fatal): {exc}")
