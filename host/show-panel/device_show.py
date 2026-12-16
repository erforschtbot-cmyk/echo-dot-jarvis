#!/usr/bin/env python3
"""Full-screen device page on the TECHO5 thin client.

The voice resolver posts the successful switch result here. This service looks
the device up in the device web UI's /api/devices, derives its kind and room,
reads its current state from ioBroker, and sends a native full-screen scene to
the Show. The page stays for DEVICE_SECONDS, then the clock comes back.

No browser and no Home Assistant. The Show stores only the current scene.
"""
import asyncio
import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import aioesphomeapi

SHOW_IP = os.environ.get("ECHO_SHOW_IP", "")
KEY = Path(os.environ.get("ECHO_SHOW_KEY", ""))
PANEL = os.environ.get("ECHO_PANEL_URL", f"http://{SHOW_IP}:18090" if SHOW_IP else "")
DEVICE_API = os.environ.get("ECHO_DEVICE_API", "http://127.0.0.1:8088/api/devices")
PORT = int(os.environ.get("ECHO_DEVICE_EVENT_PORT", "18094"))
SECONDS = int(os.environ.get("ECHO_DEVICE_SECONDS", "60"))
HOLD = Path(os.environ.get("ECHO_PANEL_TMP", "/tmp/techo5-image-cycle")) / "device-hold"

devices = []
devices_ready = threading.Event()
current_result = None
lock = threading.Lock()
generation = 0



def panel_post(path, obj):
    req = urllib.request.Request(
        PANEL + path,
        data=json.dumps(obj).encode(),
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        print("panel_post", path, e.code, e.read().decode("utf-8", "replace")[:500], flush=True)
        raise


def get_plain(target):
    if not target:
        return None
    base = os.environ.get("IOBROKER_URL", "http://127.0.0.1:8087")
    u = base.rstrip("/") + "/getPlainValue/" + urllib.parse.quote(target, safe="")
    try:
        with urllib.request.urlopen(u, timeout=5) as r:
            text = r.read().decode("utf-8", "replace").strip().strip('"')
    except Exception:
        return None
    low = text.lower()
    if low in ("true", "on", "1"):
        return True
    if low in ("false", "off", "0"):
        return False
    try:
        return float(text)
    except ValueError:
        return text


def load_devices():
    global devices
    while True:
        try:
            with urllib.request.urlopen(DEVICE_API, timeout=45) as r:
                data = json.loads(r.read().decode("utf-8"))
            devices = data.get("devices") or []
            devices_ready.set()
            print("devices loaded:", len(devices), flush=True)
            return
        except Exception as e:
            print("device API:", e, flush=True)
            time.sleep(10)


def find_device(name):
    want = (name or "").strip().casefold()
    if not want:
        return None
    for dev in devices:
        if (dev.get("name") or "").strip().casefold() == want:
            return dev
    for dev in devices:
        n = (dev.get("name") or "").strip().casefold()
        if want in n or n in want:
            return dev
    return None


def kind_of(dev, name):
    n = (name or "").casefold()
    caps = set(dev.get("caps") or [])
    if any(x in n for x in ("monitor", "fernseher", " tv", "tv ")):
        return "TV / Monitor", "mdi:television"
    if "brightness" in caps or "color" in caps or any(
        x in n for x in ("licht", "lampe", "strahler", "beleuchtung")
    ):
        return "Licht", "mdi:lightbulb"
    if "setpoint" in caps:
        return "Thermostat", "mdi:thermometer"
    if "temperature" in caps and "onoff" not in caps:
        return "Temperatursensor", "mdi:thermometer"
    if "position" in caps or any(x in n for x in ("rollo", "jalousie", "markise")):
        return "Rollladen", "mdi:blinds"
    if any(x in n for x in ("steckdose", "schalter")):
        return "Steckdose / Schalter", "mdi:power-socket-de"
    if any(x in n for x in ("ventilator", "lüfter", "luefter")):
        return "Ventilator", "mdi:fan"
    return "Gerät", "mdi:devices"


def status_text(value):
    if value is True:
        return "AN"
    if value is False:
        return "AUS"
    if isinstance(value, (int, float)):
        return f"{value:g}"
    if isinstance(value, str) and value:
        return value[:40]
    return "—"


COLORS = [
    ("color_warm", "Warm", "#FFD8A8"),
    ("color_neutral", "Neutral", "#FFFFFF"),
    ("color_cool", "Kalt", "#CFE8FF"),
    ("color_red", "Rot", "#FF0000"),
    ("color_yellow", "Gelb", "#FFFF00"),
    ("color_blue", "Blau", "#0066FF"),
]


def get_common(target):
    if not target:
        return {}
    base = os.environ.get("IOBROKER_URL", "http://127.0.0.1:8087")
    u = (base.rstrip("/") + "/get/" + urllib.parse.quote(target, safe="") + "/")
    try:
        with urllib.request.urlopen(u, timeout=5) as r:
            data = json.loads(r.read().decode("utf-8", "replace") or "{}")
        return (data or {}).get("common") or {}
    except Exception:
        return {}


def number_range(target, default_low=10.0, default_high=30.0):
    common = get_common(target)
    low, high = common.get("min"), common.get("max")
    try:
        low = float(low) if low is not None else default_low
        high = float(high) if high is not None else default_high
    except (TypeError, ValueError):
        low, high = default_low, default_high
    if high <= low:
        low, high = default_low, default_high
    return low, high


def set_plain(target, value):
    if not target:
        return
    base = os.environ.get("IOBROKER_URL", "http://127.0.0.1:8087")
    val = str(value).lower() if isinstance(value, bool) else str(value)
    u = (base.rstrip("/") + "/set/" + urllib.parse.quote(target, safe="")
         + "?value=" + urllib.parse.quote(val, safe=""))
    try:
        with urllib.request.urlopen(u, timeout=6) as r:
            r.read()
    except Exception as e:
        print("set failed:", target, e, flush=True)


def current_value(result, dev, cap):
    caps = dev.get("capTargets") or {}
    target = caps.get(cap)
    if not target:
        return None
    value = get_plain(target)
    key = {"onoff": "value", "brightness": "brightness", "setpoint": "setpoint"}.get(cap)
    if key and key in result:
        return result[key]
    return value


def scene_for(result):
    name = str(result.get("device") or result.get("name") or "Gerät")
    dev = find_device(name) or {}
    caps = dev.get("capTargets") or {}
    capset = set(dev.get("caps") or [])
    room = dev.get("room") or result.get("room") or ""
    kind, icon = kind_of(dev, name)
    value = current_value(result, dev, "onoff")
    if isinstance(result.get("value"), bool):
        value = result["value"]
    on = value is True
    children = [
        {"type": "text", "text": name, "size": "huge"},
        {"type": "text", "text": f"{kind} · {room or 'Raum unbekannt'}", "size": "body"},
    ]
    if "brightness" in capset:
        brightness = current_value(result, dev, "brightness")
        if isinstance(brightness, bool) or not isinstance(brightness, (int, float)):
            brightness = result.get("brightness", 0)
        if isinstance(brightness, bool) or not isinstance(brightness, (int, float)):
            brightness = 0
        children.append({
            "type": "card",
            "accent": "accent",
            "children": [
                {"type": "toggle", "id": "light", "label": "Licht", "on": on},
                {"type": "stepper", "id": "dim", "label": "Helligkeit",
                 "value": brightness, "min": 0, "max": 100, "step": 5, "unit": "%"},
            ],
        })
        if "color" in capset or "colortemp" in capset:
            children.append({
                "type": "row",
                "spacing": "small",
                "children": [
                    {"type": "chip", "id": cid, "label": label, "icon": "mdi:palette"}
                    for cid, label, _ in COLORS
                ],
            })
    elif "setpoint" in capset:
        target = caps.get("setpoint")
        low, high = number_range(target, 0.0, 100.0)
        setpoint = current_value(result, dev, "setpoint")
        if isinstance(setpoint, bool) or not isinstance(setpoint, (int, float)):
            setpoint = result.get("setpoint", low)
        if isinstance(setpoint, bool) or not isinstance(setpoint, (int, float)):
            setpoint = low
        setpoint = max(low, min(high, float(setpoint)))
        children.append({
            "type": "card",
            "accent": "accent",
            "children": [
                {"type": "toggle", "id": "light", "label": "Ein/Aus", "on": on},
                {"type": "stepper", "id": "setpoint", "label": "Sollwert",
                 "value": setpoint, "min": low, "max": high, "step": 0.5, "unit": "°C"},
            ],
        })
        actual = get_plain(caps.get("temperature"))
        if isinstance(actual, (int, float)) and not isinstance(actual, bool):
            children[-1]["children"].append(
                {"type": "text", "text": f"Ist: {float(actual):g} °C", "size": "body"}
            )
    elif "temperature" in capset and "onoff" not in capset:
        actual = get_plain(caps.get("temperature"))
        children.append({
            "type": "card",
            "accent": "accent",
            "children": [
                {"type": "text", "text": f"Ist: {status_text(actual)} °C", "size": "title"},
            ],
        })
    elif "onoff" in capset or "powerState" in capset:
        children.append({
            "type": "card",
            "accent": "accent",
            "children": [
                {"type": "toggle", "id": "light", "label": "Ein/Aus", "on": on},
                {"type": "text", "text": f"Status: {'AN' if on else 'AUS'}", "size": "title"},
            ],
        })
    else:
        children.append({
            "type": "card",
            "accent": "accent",
            "children": [
                {"type": "button", "id": "device_toggle",
                 "label": "Ausschalten" if on else "Einschalten", "icon": icon},
                {"type": "text", "text": f"Status: {status_text(value)}", "size": "title"},
            ],
        })
    children.append({"type": "button", "id": "close", "label": "Schließen", "icon": "mdi:close"})
    return {"on": "page", "scene": {"type": "column", "spacing": "normal", "children": children}}


async def set_reminder(time_text, label):
    cli = aioesphomeapi.APIClient(SHOW_IP, 6053, None, noise_psk=KEY.read_text().strip())
    await cli.connect(login=True)
    try:
        _, services = await cli.list_entities_services()
        svc = next(s for s in services if s.name == "reminder_set")
        await cli.execute_service(svc, {
            "time": time_text,
            "days": "once",
            "label": label,
            "ring_on": "",
        })
    finally:
        await cli.disconnect()


async def command(name):
    cli = aioesphomeapi.APIClient(SHOW_IP, 6053, None, noise_psk=KEY.read_text().strip())
    await cli.connect(login=True)
    try:
        _, services = await cli.list_entities_services()
        svc = next(s for s in services if s.name == "addon_command")
        await cli.execute_service(
            svc, {"addon": "techo5-roompanel", "command": name, "args": ""}
        )
    finally:
        await cli.disconnect()


def toggle():
    global current_result
    result = current_result
    if not isinstance(result, dict) or not result.get("device"):
        return
    name = str(result["device"])
    try:
        # Ask the normal resolver to switch the device. Keep the display hook
        # out of this child call; this page is already showing.
        cli = os.path.expanduser("~/.local/share/alexa-direct/smarthome_cli.py")
        env = {**os.environ, "DEVICE_DISPLAY_URL": ""}
        subprocess.run(
            [sys.executable, cli, f"{name} {'aus' if result.get('value') is True else 'an'}"],
            env=env, timeout=20, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except Exception as e:
        print("toggle failed:", e, flush=True)
    value = not (result.get("value") is True)
    current_result = {**result, "value": value}
    try:
        panel_post("/scene", scene_for(current_result))
    except Exception as e:
        print("toggle scene failed:", e, flush=True)


def show(result):
    global generation, current_result
    print("show:", json.dumps(result, ensure_ascii=False)[:500], flush=True)
    if not SHOW_IP or not os.environ.get("ECHO_SHOW_KEY"):
        print("ECHO_SHOW_IP/ECHO_SHOW_KEY missing", flush=True)
        return
    # The device API takes a while on first start; do not fall back to the
    # generic on/off page just because the cache is still loading.
    devices_ready.wait(timeout=35)
    # The card is not what the person is looking at yet: the device plays its own turn
    # animation first. Opening it a moment later costs nothing and lets the state that
    # the adapter reports be the one it shows. Only this card waits; the switch and the
    # spoken answer have already happened.
    try:
        time.sleep(float(os.environ.get('ECHO_DEVICE_CARD_DELAY', '1.5')))
    except ValueError:
        time.sleep(1.5)
    import tess_devices
    view = tess_devices.select(result, devices)
    if result.get('query') and not view:return
    current_result = None if view else dict(result)
    with lock:
        generation += 1
        my = generation
    HOLD.parent.mkdir(parents=True, exist_ok=True)
    HOLD.write_text(str(time.time()), encoding="utf-8")
    native = False
    try:
        import tess_light
        if view or tess_light.matches(result, devices):
            try:
                asyncio.run(tess_light.run(lambda: generation == my, SECONDS, view))
                native = True
                return
            except Exception as exc:
                print('Tessera fallback:', repr(exc), flush=True)
                if generation != my or result.get('query'):
                    native = True
                    return
                current_result = dict(result)
        scene = scene_for(result)
        panel_post("/scene", scene)
        asyncio.run(command("show"))
        time.sleep(SECONDS)
    except Exception as e:
        print("device show failed:", e, flush=True)
    finally:
        with lock:
            current = generation == my
        try:
            if current and not native:
                asyncio.run(command("close"))
        except Exception:
            pass
        try:
            if current:
                HOLD.unlink()
        except OSError:
            pass


def apply_event(event):
    global current_result
    result = current_result
    if not isinstance(result, dict):
        return
    name = str(result.get("device") or event.get("device") or "")
    dev = find_device(name) or {}
    caps = dev.get("capTargets") or {}
    eid = event.get("id")
    etype = event.get("type")
    value = event.get("value")
    if etype == "change" and eid in ("light", "setpoint"):
        target = caps.get("onoff") if eid == "light" else caps.get("setpoint")
        if isinstance(value, bool) or isinstance(value, (int, float)):
            set_plain(target, value)
            result["value" if eid == "light" else "setpoint"] = value
    elif etype == "change" and eid == "dim":
        if isinstance(value, (int, float)):
            set_plain(caps.get("brightness"), value)
            result["brightness"] = value
    elif etype == "touch" and str(eid).startswith("color_"):
        for cid, _, color in COLORS:
            if cid == eid:
                set_plain(caps.get("color"), color)
                result["color"] = color
                break
    elif etype == "touch" and eid == "device_toggle":
        toggle()
        return
    else:
        return
    current_result = result
    try:
        panel_post("/scene", scene_for(result))
    except Exception as e:
        print("event scene failed:", e, flush=True)


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        try:
            result = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            result = {}
        if self.path == "/event":
            threading.Thread(target=apply_event, args=(result,), daemon=True).start()
        elif self.path == "/reminder":
            try:
                asyncio.run(set_reminder(str(result.get("time") or ""), str(result.get("label") or "")))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"ok":true}')
            except Exception as e:
                print("reminder failed:", e, flush=True)
                self.send_response(400)
                self.end_headers()
                self.wfile.write(str(e).encode())
            return
        elif self.path == "/show":
            threading.Thread(target=show, args=(result,), daemon=True).start()
        else:
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def do_GET(self):
        self.send_response(200 if self.path == "/health" else 404)
        self.end_headers()
        self.wfile.write(b'{"ok":true}' if self.path == "/health" else b"")

    def log_message(self, *a):
        pass


def main():
    HOLD.parent.mkdir(parents=True, exist_ok=True)
    try:
        HOLD.unlink()
    except OSError:
        pass
    threading.Thread(target=load_devices, daemon=True).start()
    print("device display ready; API", DEVICE_API, "port", PORT, flush=True)
    ThreadingHTTPServer((os.environ.get("ECHO_DEVICE_BIND", "0.0.0.0"), PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
