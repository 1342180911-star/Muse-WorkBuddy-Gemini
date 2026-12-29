import argparse
import json
import os
import re
import shutil
import time
import traceback
from pathlib import Path
from typing import Any, Dict

from board_sync import BoardSync, now_iso
from config_loader import load_config
from gemini_bridge_client import GeminiBridgeClient
from wb_cdp_client import WorkBuddyCDPClient


TASK_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def atomic_write_json(target_path: Path, data: Dict[str, Any]) -> None:
    tmp_path = target_path.with_suffix(target_path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp_path, target_path)


class TrioDispatcher:
    def __init__(self, cfg: Dict[str, Any]) -> None:
        self.cfg = cfg
        rdirs = cfg["runtime_dirs"]
        self.inbox = Path(rdirs["inbox"])
        self.pending = Path(rdirs["pending_confirm"])
        self.outbox = Path(rdirs["outbox"])
        self.done = Path(rdirs["done"])
        self.failed = Path(rdirs["failed"])

        self.poll_interval = float(cfg["dispatch"].get("poll_interval_seconds", 1.0))
        self.default_confirm = bool(cfg["dispatch"].get("require_double_confirm", True))
        self.roles = cfg["roles"]

        self.board = BoardSync(cfg)
        self.strategist = GeminiBridgeClient(cfg)
        self.coder = WorkBuddyCDPClient(cfg)

    def _actor_label(self, target: str) -> str:
        if target == "strategist":
            return self.roles.get("strategist_name", "Strategist")
        if target == "coder":
            return self.roles.get("coder_name", "Coder")
        return self.roles.get("coordinator_name", "Coordinator")

    def _load_task(self, path: Path) -> Dict[str, Any]:
        with path.open("r", encoding="utf-8") as f:
            task = json.load(f)
        task_id = str(task.get("task_id", "")).strip()
        if not TASK_ID_RE.match(task_id):
            raise ValueError(f"Invalid task_id in {path.name}: '{task_id}'")
        if task.get("target") not in ("strategist", "coder"):
            raise ValueError(f"Invalid target in {path.name}: '{task.get('target')}'")
        if not str(task.get("prompt", "")).strip():
            raise ValueError(f"Empty prompt in {path.name}")
        return task

    def _process_inbox(self) -> None:
        for file_path in sorted(self.inbox.glob("*.json")):
            try:
                task = self._load_task(file_path)
            except Exception as exc:
                print(f"[dispatcher] invalid inbox task {file_path.name}: {exc}")
                shutil.move(str(file_path), str(self.failed / file_path.name))
                continue

            task_id = task["task_id"]
            title = str(task.get("title", task_id))
            need_confirm = bool(task.get("require_confirm", self.default_confirm))

            self.board.emit(task_id, self.roles["coordinator_name"], "queued", title)

            if need_confirm:
                dst = self.pending / f"{task_id}.json"
                shutil.move(str(file_path), str(dst))
                self.board.emit(
                    task_id,
                    self.roles["coordinator_name"],
                    "awaiting_confirm",
                    title,
                    f"Waiting for confirmation file: {task_id}.confirm",
                )
                print(f"[dispatcher] {task_id} moved to pending_confirm (awaiting .confirm)")
            else:
                self._execute_task(file_path, task)

    def _process_pending(self) -> None:
        for task_file in sorted(self.pending.glob("*.json")):
            task_id = task_file.stem
            confirm_flag = self.pending / f"{task_id}.confirm"
            cancel_flag = self.pending / f"{task_id}.cancel"

            if cancel_flag.exists():
                cancel_flag.unlink(missing_ok=True)
                task = self._load_task(task_file)
                shutil.move(str(task_file), str(self.failed / task_file.name))
                self.board.emit(
                    task_id,
                    self.roles["coordinator_name"],
                    "cancelled",
                    str(task.get("title", task_id)),
                    "Cancelled by user before dispatch.",
                )
                print(f"[dispatcher] {task_id} cancelled")
                continue

            if confirm_flag.exists():
                confirm_flag.unlink(missing_ok=True)
                task = self._load_task(task_file)
                self.board.emit(
                    task_id,
                    self.roles["coordinator_name"],
                    "confirmed",
                    str(task.get("title", task_id)),
                )
                self._execute_task(task_file, task)

    def _execute_task(self, task_file: Path, task: Dict[str, Any]) -> None:
        task_id = task["task_id"]
        target = task["target"]
        actor = self._actor_label(target)
        title = str(task.get("title", task_id))
        started_iso = now_iso()
        t0 = time.monotonic()

        self.board.emit(task_id, actor, "dispatched", title)
        print(f"[dispatcher] dispatching {task_id} -> {actor}")

        status = "completed"
        reply_text = ""
        error_msg = ""

        try:
            if target == "strategist":
                reply_text = self.strategist.dispatch_and_wait(task)
            else:
                reply_text = self.coder.dispatch_and_wait(task)

            # 防卡片/空正文静默成功
            if len(reply_text.strip()) < 20:
                status = "failed"
                error_msg = (
                    "Reply text suspiciously short (<20 chars). Possible card/HTML/SVG "
                    "artifact or truncated capture."
                )
        except Exception as exc:
            status = "failed"
            error_msg = f"{exc}\n{traceback.format_exc(limit=3)}"

        duration = round(time.monotonic() - t0, 2)
        receipt = {
            "task_id": task_id,
            "target": target,
            "status": status,
            "started_at": started_iso,
            "completed_at": now_iso(),
            "duration_seconds": duration,
            "summary": reply_text[:200],
            "reply_text": reply_text,
            "error": error_msg,
        }

        receipt_path = self.outbox / f"{task_id}.receipt.json"
        atomic_write_json(receipt_path, receipt)

        dest_dir = self.done if status == "completed" else self.failed
        shutil.move(str(task_file), str(dest_dir / task_file.name))

        self.board.emit(
            task_id,
            actor,
            status,
            title,
            reply_text[:400] if status == "completed" else error_msg[:400],
        )
        print(f"[dispatcher] {task_id} finished: {status} ({duration}s) -> {receipt_path.name}")

    def run_forever(self) -> None:
        print("[dispatcher] Muse-WorkBuddy-Gemini Dispatcher started. Watching inbox & pending_confirm...")
        while True:
            self._process_inbox()
            self._process_pending()
            time.sleep(self.poll_interval)


def main() -> None:
    parser = argparse.ArgumentParser(description="Muse-WorkBuddy-Gemini file queue orchestrator")
    parser.add_argument("--config", default="config.local.json", help="Path to local config JSON")
    args = parser.parse_args()

    cfg = load_config(args.config)
    dispatcher = TrioDispatcher(cfg)
    dispatcher.run_forever()


if __name__ == "__main__":
    main()
