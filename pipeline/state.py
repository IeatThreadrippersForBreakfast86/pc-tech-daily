"""Persistent state: which topics were used and which videos were uploaded."""
import json
import os
from pathlib import Path

from .config import STATE_FILE


def load_state(path=STATE_FILE):
    p = Path(path)
    if not p.exists():
        return {"topics_used": [], "uploads": {}}
    data = json.loads(p.read_text(encoding="utf-8"))
    data.setdefault("topics_used", [])
    data.setdefault("uploads", {})
    return data


def save_state(state, path=STATE_FILE):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, p)
