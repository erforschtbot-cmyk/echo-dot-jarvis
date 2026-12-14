"""Extend only pristine copies from the installer's pinned resolver revision."""
from hashlib import sha256
from pathlib import Path
import sys

HASHES = {'control.py': '7b5dd1dfc57b984ca347b9e1d4038b0bb2944d54643a2d44b211bab4d3ebc467',
          'smarthome_cli.py': '5386ac92383b0edf61c5aa7c0b0933bf0873b2606407c6cf17ff3afcc359d910'}


def prepare(root):
    files = {}
    for name, digest in HASHES.items():
        data = (root/name).read_bytes()
        if sha256(data).hexdigest() != digest:
            raise SystemExit(f'Unexpected resolver version: {name}; inspect before merging')
        files[name] = data.decode()
    control = files['control.py']
    i = control.index('    # 2b) Teilname:')
    files['control.py'] = control[:i] + '''    # Split compound names from STT; read-only, unique matches only.
    if len(orte) > 1:
        joined = ''.join(orte)
        candidates = [d for d in geraete if d['key'].replace(' ', '') == joined]
        if len(candidates) == 1:
            dev = candidates[0]
            return _temperatur_antwort(text, dev, _passender_raum(dev, raum))
        if candidates:
            return {'ok': False, 'query': True, 'reason': 'mehrdeutig',
                    'utterance': text, 'candidates': [d['name'] for d in candidates]}

''' + control[i:]
    cli = files['smarthome_cli.py']
    cli = cli.replace('        import control', """        from pathlib import Path
        endpoint = Path.home()/'.local/share/echo-jarvis-smarthome/api-url'
        if endpoint.exists() and not os.getenv('IOBROKER_SIMPLE_API'):
            os.environ.setdefault('JARVIS_IOBROKER_URL', endpoint.read_text().strip())
        import control""", 1)
    i = cli.index('    print(json.dumps(out,')
    files['smarthome_cli.py'] = cli[:i] + '''    # Notify once, synchronously, before this short-lived process exits.
    import urllib.request
    url = os.environ.get('DEVICE_DISPLAY_URL', 'http://127.0.0.1:18094/show')
    fresh = (not result.get('stale') and out.get('datapoint')
             and type(out.get('value')) in (int, float))
    if (url and not dry and out.get('ok') and out.get('device')
            and not out.get('group') and (not out.get('query') or fresh)):
        try:
            req = urllib.request.Request(url, data=json.dumps(out).encode(),
                                         headers={'Content-Type': 'application/json'})
            urllib.request.urlopen(req, timeout=1.5).close()
        except Exception as exc:
            print('Display unavailable:', type(exc).__name__, file=sys.stderr)
''' + cli[i:]
    # A sentence kept its lead-in ("Ich schalte das Licht an", "Haltet das Licht aus"):
    # without a word list the group path refused it as an unknown thing and the answer
    # became "which light?". Only the words of a plain on/off/dim sentence pass; any
    # other noun still blocks the group.
    old_gate = """    gruppe = groups.fuer_assistent(assistant)
    if not gruppe:
        return None
"""
    new_gate = old_gate + """    _erlaubt = {
        "schalte", "schalt", "mach", "mache", "stelle", "stell", "dreh", "drehe",
        "bitte", "mal", "doch", "den", "die", "das", "der", "dem", "ein", "eine",
        "einen", "an", "aus", "ab", "alles", "alle", "licht", "lichter", "lampe",
        "lampen", "beleuchtung", "steckdose", "steckdosen", "hier", "prozent",
        "hell", "dunkel", "heller", "dunkler", "warm", "kalt", "maximum",
        "minimum", "auf", "zu", "und", "im", "in", "es", "jetzt", "grad",
        "graden", "deckenlicht", "raumlicht", "ich", "du", "wir", "ihr",
        "haltet", "halte", "halt", "kann", "kannst", "koenntest", "moechte",
        "möchte", "will", "willst", "soll", "sollst", "einmal", "kurz",
        "schnell", "nun", "denn", "auch", "anmachen", "ausmachen", "machen",
        "anmache", "ausmache", "einschalten", "ausschalten", "anbekommen",
        "ausbekommen",
    }
    _sauber = str(text).lower().translate(str.maketrans(".,!?;:", "      ")).replace("%", " ")
    _rest = [w for w in _sauber.split() if w not in _erlaubt and not w.isdigit()]
    if _rest:
        return None
"""
    if new_gate not in control:
        if old_gate not in control:
            raise SystemExit('Unexpected resolver: the group gate changed; inspect before merging')
        control = control.replace(old_gate, new_gate, 1)

    # The template matcher reads a leading verb as an area now and then
    # ("Ich schalte ..." -> floor "Ich schalte"). Only a name that is really a device
    # or a room may stop the group.
    old_name = """        if erkannt_name.get(\"name\") or erkannt_name.get(\"area\"):
            return None"""
    new_name = """        bezeichner = erkannt_name.get(\"name\") or erkannt_name.get(\"area\")
        if bezeichner:
            try:
                bekannt = bool(resolver.room_in(bezeichner)) or bool(
                    resolver.match_devices(bezeichner, local_devices()))
            except Exception:
                bekannt = True
            if bekannt:
                return None"""
    if new_name not in control:
        if old_name not in control:
            raise SystemExit('Unexpected resolver: the name check changed; inspect before merging')
        control = control.replace(old_name, new_name, 1)

    # A room group that holds one device is that device: report it by name, with the
    # datapoint and the value it was given, so the page and the answer name the light
    # that was switched instead of the room it sits in. Groups of several devices keep
    # reporting the group.
    old_return = '''    return {"group_name": gruppe["name"], "assignments": aufgaben,
            "device": gruppe["name"], "room": None,
            "action": intent.action or "set",
            "targets": len(aufgaben)}'''
    new_return = '''    if len(ziele) == 1:
        name, caps = ziele[0]
        dp = caps.get("onoff")
        wert = next((v for d, v in aufgaben if dp and d == dp), None)
        return {"group_name": gruppe["name"], "assignments": aufgaben,
                "device": name, "room": None,
                "action": intent.action or "set",
                "targets": len(aufgaben),
                "datapoint": dp, "value": wert}

''' + old_return
    if new_return not in control:
        if old_return not in control:
            raise SystemExit('Unexpected resolver: the group reply changed; inspect before merging')
        control = control.replace(old_return, new_return, 1)

    old_result = '''        result = {"ok": True, "utterance": text,
                  "room": None, "device": gbatch["device"],
                  "group_name": gbatch["group_name"],
                  "action": gbatch["action"],
                  "targets": gbatch["targets"]}'''
    new_result = old_result + '''
        if gbatch.get("datapoint"):
            result["datapoint"] = gbatch["datapoint"]
            result["value"] = gbatch.get("value")'''
    if new_result not in control:
        if old_result not in control:
            raise SystemExit('Unexpected resolver: the group result changed; inspect before merging')
        control = control.replace(old_result, new_result, 1)
    files['control.py'] = control

    for name, source in files.items():
        compile(source, name, 'exec')
    for name, source in files.items():
        (root/name).write_text(source, encoding='utf-8')


if __name__ == '__main__':
    prepare(Path(sys.argv[1]))
