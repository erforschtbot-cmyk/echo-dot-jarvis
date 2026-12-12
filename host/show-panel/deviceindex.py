"""One device index for every consumer: the device management view.

devices_export.py writes devices.json from panel.collect(), with the owner's
targets already applied. This module only reads it. If the file is missing,
unreadable or too old, callers keep their previous behaviour.
"""
import json
import os
import time

HERE = os.path.dirname(os.path.abspath(__file__))
FIXED = os.path.join(HERE, "geraete.json")
PATH = FIXED if os.path.exists(FIXED) else os.path.join(HERE, "devices.json")
MAX_AGE = 24 * 3600
_cache = {"stamp": None, "data": None}


def load():
    """Return {"name": entry, "id": entry} or None when unusable."""
    try:
        stamp = os.stat(PATH).st_mtime
    except OSError:
        return None
    if _cache["stamp"] == stamp:
        return _cache["data"]
    try:
        with open(PATH, encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, ValueError):
        return None
    if not isinstance(payload, dict) or not isinstance(payload.get("devices"), list):
        return None
    built = payload.get("builtAt") or 0
    if not built:
        return None
    if os.path.abspath(PATH) != os.path.abspath(FIXED) and time.time() - built > MAX_AGE:
        return None
    by_name, by_id = {}, {}
    for dev in payload["devices"]:
        name = (dev.get("name") or "").strip()
        caps = {k: v for k, v in (dev.get("caps") or {}).items() if v}
        if not name or not caps or dev.get("deleted"):
            continue
        entry = {"id": dev.get("id"), "name": name, "room": dev.get("room"),
                 "caps": caps, "broken": dev.get("broken") or []}
        by_name.setdefault(name.casefold(), entry)
        if entry["id"]:
            by_id[str(entry["id"])] = entry
    _cache.update(stamp=stamp, data={"by_name": by_name, "by_id": by_id})
    return _cache["data"]


def target(name, cap):
    index = load()
    if not index:
        return None
    entry = index["by_name"].get((name or "").casefold())
    return (entry["caps"].get(cap) if entry else None) or None
