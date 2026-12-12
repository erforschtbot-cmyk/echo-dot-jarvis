#!/usr/bin/env python3
"""One-time: take today's verified view as the fixed device list."""
import json
import os
import time

import devices_export

data = devices_export.collect()
entries = []
for dev in data["devices"]:
    if dev["deleted"]:
        continue
    entries.append({
        "id": dev["id"],
        "name": dev["name"],
        "room": dev["room"],
        "caps": dev["caps"],
        "broken": dev["broken"],
    })
payload = {"version": 1, "builtAt": int(time.time()), "devices": entries}
target = os.path.join(os.path.dirname(os.path.abspath(__file__)), "geraete.json")
tmp = target + ".tmp"
with open(tmp, "w", encoding="utf-8") as handle:
    json.dump(payload, handle, ensure_ascii=False, indent=1)
os.replace(tmp, target)
print(f"geraete.json: {len(entries)} Geräte übernommen")
