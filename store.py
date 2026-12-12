"""Saves voices and generation history as plain JSON files in the data folder."""
import json
import shutil
import threading
import time
import re
import uuid
from pathlib import Path
from urllib.parse import quote

from . import config

_lock = threading.Lock()
HISTORY_FILE = config.DATA / "history.json"


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


def _read(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _write(path: Path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def url_for(path: Path) -> str:
    rel = Path(path).resolve().relative_to(config.DATA.resolve())
    return "/data/" + quote(rel.as_posix())


def safe_name(name: str, fallback: str = "file") -> str:
    """Keep letters (any language), digits, spaces, dots, dashes and underscores."""
    cleaned = re.sub(r"[^\w .-]+", "", name, flags=re.UNICODE).strip(" .")
    return cleaned[:80] or fallback


# ---------------------------------------------------------------- voices
def voice_dir(voice_id: str) -> Path:
    return config.VOICES_DIR / voice_id


def list_voices() -> list[dict]:
    voices = []
    for d in config.VOICES_DIR.iterdir():
        meta = _read(d / "voice.json", None) if d.is_dir() else None
        if meta:
            voices.append(_public_voice(meta))
    voices.sort(key=lambda v: v.get("created", 0), reverse=True)
    return voices


def _public_voice(meta: dict) -> dict:
    d = voice_dir(meta["id"])
    out = dict(meta)
    preview = d / "preview.mp3"
    if not preview.exists():
        preview = d / "preview.wav"
    out["preview_url"] = url_for(preview) if preview.exists() else None
    return out


def get_voice(voice_id: str) -> dict | None:
    return _read(voice_dir(voice_id) / "voice.json", None)


def save_voice(meta: dict):
    d = voice_dir(meta["id"])
    d.mkdir(parents=True, exist_ok=True)
    meta.setdefault("created", time.time())
    _write(d / "voice.json", meta)
    return _public_voice(meta)


def update_voice(voice_id: str, **changes) -> dict | None:
    meta = get_voice(voice_id)
    if not meta:
        return None
    for k, v in changes.items():
        if v is not None:
            meta[k] = v
    _write(voice_dir(voice_id) / "voice.json", meta)
    return _public_voice(meta)


def delete_voice(voice_id: str) -> bool:
    d = voice_dir(voice_id)
    if d.exists():
        shutil.rmtree(d)
        return True
    return False


# ---------------------------------------------------------------- history
def list_history() -> list[dict]:
    return _read(HISTORY_FILE, [])


def add_history(item: dict) -> dict:
    with _lock:
        items = list_history()
        item.setdefault("created", time.time())
        items.insert(0, item)
        _write(HISTORY_FILE, items)
    return item


def delete_history(item_id: str) -> bool:
    with _lock:
        items = list_history()
        keep = [i for i in items if i["id"] != item_id]
        gone = [i for i in items if i["id"] == item_id]
        _write(HISTORY_FILE, keep)
    for item in gone:
        if item.get("kind") != "speech":
            continue  # dubs and transcripts keep their files in their own folders
        for key in ("wav", "mp3"):
            if item.get(key):
                from urllib.parse import unquote
                p = config.DATA / unquote(item[key].removeprefix("/data/"))
                p.unlink(missing_ok=True)
    return bool(gone)
