import json
from pathlib import Path
from typing import Any, Dict


ALLOWED_LOOPBACK_HOSTS = {"127.0.0.1", "localhost"}


def load_config(config_path: str | Path) -> Dict[str, Any]:
    path = Path(config_path).resolve()
    if not path.exists():
        raise FileNotFoundError(
            f"Config file not found: {path}. Copy config.example.json to config.local.json first."
        )

    with path.open("r", encoding="utf-8") as f:
        cfg: Dict[str, Any] = json.load(f)

    # 安全硬校验：CDP 严禁绑定非回环地址
    bind_host = str(cfg.get("coder_cdp", {}).get("bind_host", "127.0.0.1")).strip()
    if bind_host not in ALLOWED_LOOPBACK_HOSTS:
        raise ValueError(
            f"Security violation: coder_cdp.bind_host must be 127.0.0.1, got '{bind_host}'."
        )

    base_dir = path.parent
    runtime_dirs = cfg.setdefault("runtime_dirs", {})
    for key, rel in list(runtime_dirs.items()):
        p = Path(rel)
        if not p.is_absolute():
            p = (base_dir / p).resolve()
        runtime_dirs[key] = str(p)

    # 自动确保运行时目录存在
    for dir_key in ("root", "inbox", "pending_confirm", "outbox", "done", "failed", "logs"):
        Path(runtime_dirs[dir_key]).mkdir(parents=True, exist_ok=True)

    return cfg
