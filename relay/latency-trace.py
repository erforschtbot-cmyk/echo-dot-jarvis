#!/usr/bin/env python3
"""Live-Latenzmessung für den Echo Dot (TECHO5) und das Relay.

Startet zwei Leser:
  * das Daemon-Log des Dots über SSH (Zeitstempel sind Uptime des Daemons)
  * die Relay-Latenzdatei (~/.local/state/echo-dot-relay/latency.jsonl)

Beide werden auf Wanduhr-Zeit umgerechnet und in Reihenfolge ausgegeben. Strg+C
zeigt die Deltas des letzten Turns.

Aufruf:  python3 latency-trace.py <dot-ip>
"""
import json
import re
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

if len(sys.argv) != 2:
    raise SystemExit('Usage: python3 latency-trace.py <dot-ip>')
DOT = sys.argv[1]
KEY = str(Path.home() / '.ssh/echo_dot_ed25519')
LAT = Path.home() / '.local/state/echo-dot-relay/latency.jsonl'
SSH = ['ssh', '-i', KEY, '-o', 'IdentitiesOnly=yes', '-o', 'ConnectTimeout=6', f'root@{DOT}']

events = []
lock = threading.Lock()
stop = threading.Event()


def daemon_start_epoch():
    """Wanduhr-Startzeit des echod-Prozesses, aus /proc."""
    out = subprocess.run(SSH + ['pidof echod'], capture_output=True, text=True).stdout.strip()
    if not out:
        return None
    pid = out.split()[0]
    raw = subprocess.run(
        SSH + [f'cat /proc/{pid}/stat; grep btime /proc/stat; getconf CLK_TCK'],
        capture_output=True, text=True).stdout
    stat_line, btime_line, hz_line = raw.strip().splitlines()
    fields = stat_line.rsplit(')', 1)[1].split()
    starttime = int(fields[19])          # Feld 22 insgesamt
    btime = int(btime_line.split()[1])
    hz = int(hz_line.strip())
    return btime + starttime / hz


def add(t, src, text, **kw):
    with lock:
        events.append({'t': t, 'src': src, 'text': text, **kw})


ECHO = re.compile(r'^[IWED] \[\s*([0-9.]+)\] (.*)$')


def read_dot(start_epoch):
    p = subprocess.Popen(SSH + ['tail', '-n', '0', '-F', '/data/techo5-linux/echod.log'],
                         stdout=subprocess.PIPE, text=True, bufsize=1)
    for line in p.stdout:
        if stop.is_set():
            break
        m = ECHO.match(line.rstrip('\n'))
        if not m:
            continue
        t = start_epoch + float(m.group(1))
        msg = m.group(2)
        if any(k in msg for k in ('end of speech heard here', 'sent audio', 'heard slot',
                                  'direct turn answered', 'reply played', 'turn ended',
                                  'listening turn', 'wake detected')):
            add(t, 'DOT', msg)


def read_relay():
    LAT.parent.mkdir(parents=True, exist_ok=True)
    LAT.touch()
    p = subprocess.Popen(['tail', '-n', '0', '-F', str(LAT)],
                         stdout=subprocess.PIPE, text=True, bufsize=1)
    for line in p.stdout:
        if stop.is_set():
            break
        try:
            d = json.loads(line)
        except Exception:
            continue
        extra = {k: v for k, v in d.items() if k not in ('t', 'ev')}
        add(d['t'], 'RELAY', d['ev'], **extra)


def fmt(t):
    return datetime.fromtimestamp(t).strftime('%H:%M:%S.%f')[:-3]


def main():
    start = daemon_start_epoch()
    if not start:
        sys.exit('echod läuft nicht oder ist per SSH nicht erreichbar')
    print(f'Dot {DOT}, Daemon-Start {fmt(start)}. Strg+C beendet und zeigt die Deltas.\n')
    threading.Thread(target=read_dot, args=(start,), daemon=True).start()
    threading.Thread(target=read_relay, daemon=True).start()
    seen = 0
    try:
        while True:
            time.sleep(0.2)
            with lock:
                new = events[seen:]
                seen = len(events)
            for e in new:
                extra = ' '.join(f'{k}={v}' for k, v in e.items() if k not in ('t', 'src', 'text'))
                print(f"{fmt(e['t'])}  {e['src']:<5} {e['text']} {extra}".rstrip())
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        with lock:
            ev = sorted(events, key=lambda x: x['t'])[-40:]
        marks = {}
        for e in ev:
            if 'end of speech heard here' in e['text']:
                marks['satzende'] = e['t']
            elif e['text'] == 'request':
                marks.setdefault('relay_anfrage', e['t'])
            elif e['text'] == 'tool_start':
                marks['tool_start'] = e['t']
            elif e['text'] == 'tool_end':
                marks['tool_end'] = e['t']
            elif e['text'] == 'reply':
                marks['antwort_raus'] = e['t']
            elif e['text'].startswith('heard slot'):
                marks['erkannt'] = e['t']
            elif e['text'].startswith('direct turn answered'):
                marks['antwort_fertig'] = e['t']
            elif e['text'].startswith('reply played'):
                marks['wiedergabe_fertig'] = e['t']
        if len(marks) < 2:
            print('\nKeine vollständige Messung erfasst.')
        print('\n--- Deltas (ms) ---')
        keys = ['satzende', 'relay_anfrage', 'tool_start', 'tool_end', 'antwort_raus',
                'erkannt', 'antwort_fertig', 'wiedergabe_fertig']
        base = marks.get('satzende') or min(marks.values())
        for k in keys:
            if k in marks:
                print(f'{k:<18} +{(marks[k]-base)*1000:8.1f}')
        if 'satzende' in marks and 'tool_start' in marks:
            print(f'{"Befehl raus":<18} +{(marks["tool_start"]-base)*1000:8.1f}')
        if 'satzende' in marks and 'antwort_raus' in marks:
            print(f'{"Antwort bereit":<18} +{(marks["antwort_raus"]-base)*1000:8.1f}')


if __name__ == '__main__':
    main()
