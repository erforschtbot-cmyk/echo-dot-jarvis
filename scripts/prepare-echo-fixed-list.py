#!/usr/bin/env python3
"""Patch the pinned resolver into "the device management is the list" mode.

Run after scripts/prepare-echo-resolver.py on the same directory. Refuses any
file whose hash is not the pinned revision.
"""
from hashlib import sha256
from pathlib import Path
import sys

PATCHES = Path(__file__).resolve().parent / "echo-patches"
HASHES = {
    # pristine, and after prepare-echo-resolver.py has already run
    "control.py": {"7b5dd1dfc57b984ca347b9e1d4038b0bb2944d54643a2d44b211bab4d3ebc467",
                   "62116b2ca26402fe6237ea4dc10cc951b4feeb9b387c19179e02c8739dda456f"},
    "panel.py": {"995fb9ce5aacbcd6abc492b1b2d00cab9e3ef037d00370d24bacb3e29fe219b4"},
    "hassil_router.py": {"06e2b6376057264e74fb27b08239188491facb29baeb51a56ce6a1be0e8be85e"},
}


def body(name):
    return (PATCHES / (name[:-3] + ".txt")).read_text(encoding="utf-8")


def cut(text, start, end):
    i = text.index(start)
    j = text.index(end, i)
    return text[:i] + j * "" + text[j:], i, j


def insert_before(text, anchor, block):
    if text.count(anchor) < 1:
        raise SystemExit(f"anchor missing: {anchor[:60]!r}")
    return text.replace(anchor, block + anchor, 1)


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise SystemExit(f"expected exactly one occurrence: {old[:60]!r}")
    return text.replace(old, new, 1)


def patch_control(text):
    text = replace_once(text, "from __future__ import annotations\n\nimport argparse",
                        "from __future__ import annotations\n\nimport re\nimport argparse")
    start = text.index("def name_zu_datenpunkt(")
    end = text.index("def local_devices():", start)
    text = text[:start] + body("control_managed_name.py") + text[end:]
    start = text.index("def local_devices():")
    end = text.index("def temperature_devices():")
    text = text[:start] + body("control_local_devices.py") + text[end:]
    head, tail = text.split("def local_target(", 1)
    anchor = "    key = localmap.normalize(device_name)\n"
    if tail.count(anchor) < 1:
        raise SystemExit("local_target anchor missing")
    tail = tail.replace(anchor, body("control_local_target.py") + anchor, 1)
    text = head + "def local_target(" + tail
    text = insert_before(text, "    # Gerätename im Satz? Dann ist das Gerät gemeint, nicht die Gruppe.",
                         body("control_group_guard.py"))
    text = insert_before(text, "def handle(text, dry_run=False, assistant=None):",
                         body("control_switch_question.py"))
    text = replace_once(text, "    # Temperaturfrage zuerst:",
                        "    status = switch_question(text)\n"
                        "    if status is not None:\n"
                        "        return status\n\n"
                        "    # Temperaturfrage zuerst:")
    return text


def patch_panel(text):
    head = "from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer\n"
    text = replace_once(
        text, head,
        head + "\nimport subprocess\n\n\n"
        + body("panel_export_view.py").rstrip("\n") + "\n")
    text = insert_before(text, "def collect():",
                         body("panel_suggest.py") + body("panel_fixed_view.py"))
    text = replace_once(text, "                devices = collect()\n",
                        "                devices, master = fixed_view(collect())\n")
    text = replace_once(text, '                    "devices": devices,\n',
                        '                    "devices": devices,\n'
                        '                    "fixed": master is not None,\n'
                        '                    "vorschlaege": suggestions(),\n')
    text = insert_before(text, '            if path == "/api/test":',
                         '''            if path == "/api/adopt":
                try:
                    found = adopt(str(body.get("name") or ""))
                except (OSError, ValueError) as exc:
                    self._json(400, {"ok": False, "error": str(exc)})
                    return
                self._json(200, {"ok": True, "device": found.get("name")})
                return
''')
    text = insert_before(text, "async function load() {",
                         '''let VORSCHLAEGE = [];

async function adoptSuggestion(btn) {
  const name = btn.getAttribute("data-name");
  try {
    await post("/api/adopt", {name});
    toast("\u201e" + name + "\u201c \u00fcbernommen", "ok");
    await load();
  } catch (e) {
    toast("Nicht \u00fcbernommen: " + e.message, "bad");
  }
}

''')
    text = replace_once(text, "    DATA = data.devices || [];\n",
                        "    DATA = data.devices || [];\n    VORSCHLAEGE = data.vorschlaege || [];\n")
    neu = '''  const neu = VORSCHLAEGE.length
    ? '<div class="roomgroup"><div class="roomhead">Neu in ioBroker <span class="n">'
      + VORSCHLAEGE.length + '</span></div><table><thead><tr><th>Sprechname</th>'
      + '<th>Raum</th><th>Datenpunkt</th><th></th></tr></thead><tbody>'
      + VORSCHLAEGE.map(v => '<tr><td>' + esc(v.name || '') + '</td><td>'
        + esc(v.room || '') + '</td><td class="dp">'
        + esc(Object.values(v.caps || {})[0] || '') + '</td><td>'
        + '<button data-name="' + esc(v.name || '') + '" onclick="adoptSuggestion(this)">'
        + 'Übernehmen</button></td></tr>').join('')
      + '</tbody></table></div>'
    : '';
'''
    text = replace_once(text,
        '  document.getElementById("rooms").innerHTML = order.map(room => {',
        neu + '  document.getElementById("rooms").innerHTML = neu + order.map(room => {')
    for anchor in ('                overrides.set_name(body.get("id"), body.get("name"))\n',
                   '                overrides.set_room(body.get("id"), body.get("room"))\n',
                   '                saved = overrides.save_batch(changes)\n',
                   '                overrides.set_deleted(body.get("id"), bool(body.get("deleted")))\n'):
        text = replace_once(text, anchor, anchor + "                export_view()\n")
    text = replace_once(text,
        '                overrides.set_target(body.get("id"), body.get("datapoint"),\n'
        '                                     body.get("cap") or "")\n',
        '                overrides.set_target(body.get("id"), body.get("datapoint"),\n'
        '                                     body.get("cap") or "")\n'
        '                export_view()\n')
    return text


def patch_hassil(text):
    text = insert_before(text, "    import catalog\n    import localmap\n",
                         body("hassil_geraete.py"))
    text = insert_before(text, "    vorgabe = overrides.target_for(name, _ident_fuer(name), cap=cap)\n",
                         body("hassil_target.py"))
    return text


def main(root):
    root = Path(root)
    for name, digests in HASHES.items():
        path = root / name
        if not path.exists():
            raise SystemExit(f"missing {name}")
        data = path.read_text(encoding="utf-8")
        if sha256(data.encode()).hexdigest() not in digests:
            raise SystemExit(f"unexpected revision of {name}; review before patching")
        patched = {"control.py": patch_control, "panel.py": patch_panel,
                   "hassil_router.py": patch_hassil}[name](data)
        compile(patched, name, "exec")
        path.write_text(patched, encoding="utf-8")
        print(f"patched {name}")


if __name__ == "__main__":
    main(sys.argv[1])
