#!/usr/bin/env python3
"""Refresh the fixed device list without changing which devices it contains.

The list in geraete.json is the only truth: it never grows on its own and
never loses an entry because ioBroker or Alexa changed. A refresh only
applies the owner's edits from the device management (name, room, datapoint)
and records newly discovered devices as suggestions.
"""
import json
import os
import pathlib
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
MASTER = HERE / "geraete.json"
SUGGEST = HERE / "geraete-vorschlaege.json"


def discover():
    import panel
    found = {}
    for dev in panel.collect():
        name = (dev.get("name") or "").strip()
        caps = {k: v for k, v in (dev.get("capTargets") or {}).items() if v}
        if name and caps and not dev.get("deleted"):
            found.setdefault(name.casefold(), {
                "id": dev.get("id"), "name": name, "room": dev.get("room"),
                "caps": caps, "broken": list(dev.get("broken") or []),
            })
    return found


def load_master():
    try:
        with open(MASTER, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and isinstance(data.get("devices"), list) else None


def apply_owner(entry):
    """Owner edits from the device management win; nothing else changes."""
    import overrides
    name = entry.get("name") or ""
    ident = entry.get("id")
    changes = 0
    for cap, dp in list((entry.get("caps") or {}).items()):
        custom = overrides.target_for(ident, name, cap=cap)
        if custom and custom.get("datapoint") and custom["datapoint"] != dp:
            entry["caps"][cap] = custom["datapoint"]
            changes += 1
    renamed = overrides.load().get("names", {}).get(str(ident)) if ident else None
    if renamed and renamed != name:
        entry["name"] = renamed
        changes += 1
    room = overrides.load().get("rooms", {}).get(str(ident)) if ident else None
    if room is not None and room != entry.get("room"):
        entry["room"] = room
        changes += 1
    return changes


def refresh():
    master = load_master()
    if master is None:
        return None, None
    found = discover()
    known = {str(e.get("id") or e.get("name")).casefold() for e in master["devices"]}
    known_names = {(e.get("name") or "").casefold() for e in master["devices"]}
    changed = 0
    for entry in master["devices"]:
        changed += apply_owner(entry)
        hit = found.get((entry.get("name") or "").casefold())
        entry["present"] = bool(hit)
    suggestions = []
    for key, dev in found.items():
        if key in known_names or str(dev.get("id") or "").casefold() in known:
            continue
        suggestions.append({"id": dev["id"], "name": dev["name"], "room": dev["room"],
                            "caps": dev["caps"]})
    master["builtAt"] = int(time.time())
    if changed:
        master["editedAt"] = int(time.time())
    return master, suggestions


def _write(path, payload):
    fd, tmp = tempfile.mkstemp(dir=str(HERE), prefix="." + path.stem + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False)
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


if __name__ == "__main__":
    master, suggestions = refresh()
    if master is None:
        raise SystemExit("geraete.json fehlt oder ist unlesbar; nichts geändert")
    _write(MASTER, master)
    _write(SUGGEST, {"builtAt": master["builtAt"], "devices": suggestions})
    print(f"geraete.json: {len(master['devices'])} Geräte, {len(suggestions)} Vorschläge")
