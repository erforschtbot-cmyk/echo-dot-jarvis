#!/usr/bin/env python3
"""Initialize an empty owner-managed list, never replace an existing one."""
import json
from pathlib import Path
import time

target = Path(__file__).with_name('geraete.json')
try:
    with target.open('x', encoding='utf-8') as handle:
        json.dump({'version': 1, 'builtAt': int(time.time()), 'devices': []}, handle)
except FileExistsError:
    data = json.loads(target.read_text(encoding='utf-8'))
    if not isinstance(data, dict) or not isinstance(data.get('devices'), list) or not data.get('builtAt'):
        raise SystemExit('Invalid geraete.json; refusing to overwrite it')
