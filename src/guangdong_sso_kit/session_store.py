"""Atomic chmod-600 browser session state persistence (preserves session-only cookies)."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any


def atomic_write_json(path: Path, data: Any, *, mode: int = 0o600) -> None:
    """Atomically write JSON via same-directory temp file + os.replace with restricted permissions."""
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(path.parent, 0o700)
    except OSError:
        pass
    tmp = path.parent / f".{path.name}.{os.getpid()}.tmp"
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        os.chmod(tmp, mode)
    except OSError:
        pass
    tmp.replace(path)


def save_browser_state(state_path: Path, browser_context: Any, landing_url: str = "") -> Path:
    """Persist Playwright cookies (including expires=-1 session cookies) and landing URL."""
    cookies = browser_context.cookies()
    payload = {
        "saved_at": int(time.time()),
        "landing_url": landing_url,
        "cookies": cookies,
    }
    atomic_write_json(state_path, payload, mode=0o600)
    return state_path


def restore_browser_state(state_path: Path, browser_context: Any) -> str:
    """Restore persisted cookies into a fresh Playwright context and return saved landing URL."""
    if not state_path.is_file():
        return ""
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
    except Exception:
        return ""
    cookies = data.get("cookies") if isinstance(data, dict) else None
    if isinstance(cookies, list) and cookies:
        try:
            browser_context.add_cookies(cookies)
        except Exception:
            pass
    return str(data.get("landing_url") or "") if isinstance(data, dict) else ""
