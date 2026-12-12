#!/usr/bin/env python3
"""Offline checks only. Does not install, contact devices, or publish anything."""
import ast
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PATHS = [ROOT / 'README.md', ROOT / '.gitignore']
for folder in ('config', 'docs', 'host', 'relay', 'scripts', 'tools'):
    PATHS += [p for p in (ROOT / folder).rglob('*')
              if p.is_file() and p.suffix in ('.md', '.json', '.py', '.sh', '.txt', '.service')
              and '__pycache__' not in p.parts]
errors = []
for path in sorted(PATHS):
    text = path.read_text()
    name = str(path.relative_to(ROOT))
    if path.suffix == '.py':
        ast.parse(text, filename=name)
    if path.suffix == '.sh':
        checked = subprocess.run(['bash', '-n', str(path)], capture_output=True, text=True)
        if checked.returncode:
            errors.append(f'{name}: bash -n failed: {checked.stderr.strip()}')
    if path.suffix == '.json':
        json.loads(text)
    if path.suffix == '.md':
        if sum(line.startswith('```') for line in text.splitlines()) % 2:
            errors.append(f'{name}: unbalanced code fences')
        for link in re.findall(r'\]\(([^ )]+)\)', text):
            target = link.split('#')[0]
            if target and '://' not in target and not (path.parent / target).exists():
                errors.append(f'{name}: missing local target {target}')
    # Heuristic only; not a substitute for reviewing every published file.
    if re.search(r'G09[0-9A-Z]{10,}|192\.168\.68\.|-----BEGIN (?:OPENSSH |RSA |EC )?PRIVATE KEY-----', text):
        errors.append(f'{name}: possible private identifier/key')
if errors:
    raise SystemExit('\n'.join(errors))
print(f'PASS: {len(PATHS)} files; Python syntax, JSON, fences, local link targets, identifier heuristics')
print('Not checked: external URL availability, firmware/device behavior, full secret detection.')
