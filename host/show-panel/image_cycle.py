#!/usr/bin/env python3
"""Wall-clock image cycle for the TECHO5 thin panel.

At every full five minutes (00, 05, 10, ...) it renders one RSS card, uploads
it to the panel add-on as a JPEG, sends a full-screen canvas scene and opens
the page. One minute later it closes the page, so the clock comes back.

The Show stores no devices or content: the host renders the card and sends
only the current page.
"""
import asyncio
import base64
import json
import os
import re
import threading
import time
import urllib.request
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import aioesphomeapi
import mix

SHOW_IP = os.environ.get("ECHO_SHOW_IP", "")
KEY = Path(os.environ.get("ECHO_SHOW_KEY", ""))
PANEL = os.environ.get("ECHO_PANEL_URL", f"http://{SHOW_IP}:18090" if SHOW_IP else "")
EVENT_PORT = int(os.environ.get("ECHO_PANEL_EVENT_PORT", "18091"))
SECONDS = int(os.environ.get("ECHO_PANEL_SECONDS", "60"))
IMAGE_NAME = "card"
TMP = Path(os.environ.get("ECHO_PANEL_TMP", "/tmp/techo5-image-cycle"))
TMP.mkdir(parents=True, exist_ok=True)
DEVICE_HOLD = TMP / "device-hold"
# On/off lives outside /tmp so a reboot does not silently re-enable the cycle.
STATE = Path(os.environ.get("ECHO_IMAGES_STATE", Path.home()/".local/state/echo-show-news/images.state"))


def images_on():
    try:
        return STATE.read_text().strip().lower() == 'on'
    except FileNotFoundError:
        return True
    except (OSError, ValueError):
        return False


DEVICE_EVENT = os.environ.get("ECHO_DEVICE_EVENT", "http://127.0.0.1:18094/event")

latest_text = "Der Text kommt vom Host."
latest_scene = None
latest_title = "Textansicht"

# The one-minute timer pauses while the text page is open. It resumes with the
# remaining time after "Zurück zum Bild"; a forgotten text page is closed after
# MAX_TEXT_PAUSE so the next five-minute slot cannot be blocked forever.
text_open = threading.Event()
state_lock = threading.Lock()
deadline = 0.0
remaining = 0.0
pause_started = 0.0
MAX_TEXT_PAUSE = 600.0


def panel_post(path, obj):
    req = urllib.request.Request(
        PANEL + path,
        data=json.dumps(obj).encode(),
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.read()


def render_scene():
    return {
        "on": "page",
        "scene": {
            "type": "canvas",
            "image": IMAGE_NAME,
            "slots": [
                {
                    "id": "slot_text",
                    "box": [0.02, 0.09, 0.30, 0.18],
                    "block": {
                        "type": "button",
                        "id": "text",
                        "label": "Text lesen",
                        "icon": "mdi:text-box",
                    },
                }
            ],
        },
    }


def text_scene():
    return {
        "on": "page",
        "scene": {
            "type": "list",
            "sections": [
                {
                    "items": [
                        {
                            "type": "button",
                            "id": "back",
                            "label": "Zurück zum Bild",
                            "icon": "mdi:arrow-left",
                        },
                        {"type": "text", "text": latest_title[:900], "size": "title"},
                        *[
                            {"type": "text", "text": p[:900]}
                            for p in latest_text.split("\n\n")
                            if p.strip()
                        ],
                    ]
                }
            ],
        },
    }


def article_paragraphs(url):
    if not url:
        return []
    try:
        raw = mix.get(url).decode("utf-8", "replace")
    except Exception:
        return []
    out = []
    for m in re.finditer(r"<p[^>]*>(.*?)</p>", raw, re.S | re.I):
        t = mix.clean(m.group(1))
        low = t.lower()
        if (
            len(t) > 45
            and t not in out
            and not any(
                x in low
                for x in ("cookie", "datenschutz", "zustimmung", "newsletter", "abonnieren")
            )
        ):
            out.append(t)
        if len(out) >= 14:
            break
    return out


def pick_card():
    seen_path = mix.DIR / "seen.json"
    try:
        seen = set(json.loads(seen_path.read_text()))
    except Exception:
        seen = set()
    mix.SEEN = seen
    for _ in range(40):
        import random

        candidates = list(mix.SOURCES)
        random.shuffle(candidates)
        src = candidates[0]
        try:
            card = src()
        except Exception:
            continue
        key = card.get("key") or (card["label"] + "|" + card["title"])
        if key in seen:
            continue
        seen.add(key)
        seen_path.write_text(json.dumps(sorted(seen)), encoding="utf-8")
        return card
    seen.clear()
    src = random.choice(mix.SOURCES)
    card = src()
    seen.add(card.get("key") or card["title"])
    seen_path.write_text(json.dumps(sorted(seen)), encoding="utf-8")
    return card


def image_jpeg():
    from PIL import Image

    src = mix.DIR / "mix.png"
    dst = TMP / "card.jpg"
    im = Image.open(src).convert("RGB")
    for q in (86, 80, 74, 68, 62, 56):
        im.save(dst, quality=q, optimize=True)
        if dst.stat().st_size <= 256_000:
            break
    return dst.read_bytes()


async def addon_command(command):
    if not SHOW_IP or not os.environ.get("ECHO_SHOW_KEY"):
        raise SystemExit("ECHO_SHOW_IP und ECHO_SHOW_KEY müssen gesetzt sein")
    cli = aioesphomeapi.APIClient(
        SHOW_IP, 6053, None, noise_psk=KEY.read_text().strip()
    )
    await cli.connect(login=True)
    try:
        _, services = await cli.list_entities_services()
        svc = next(s for s in services if s.name == "addon_command")
        await cli.execute_service(
            svc, {"addon": "techo5-roompanel", "command": command, "args": ""}
        )
    finally:
        await cli.disconnect()


def publish(card):
    global latest_text, latest_scene, latest_title
    path = mix.render(card)
    data = image_jpeg()
    panel_post(
        "/image",
        {"name": IMAGE_NAME, "data": base64.b64encode(data).decode()},
    )
    scene = render_scene()
    latest_scene = scene
    latest_title = card.get("title") or "Textansicht"
    paras = article_paragraphs(card.get("link", ""))
    latest_text = "\n\n".join(
        ([card["text"]] if card.get("text") else []) + paras
    ) or "Kein Artikeltext verfügbar."
    panel_post("/scene", scene)
    print(datetime.now().isoformat(timespec="seconds"), card["label"], path, flush=True)


class EventHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        global deadline, remaining, pause_started
        token_path = os.environ.get("ECHO_PANEL_TOKEN_FILE")
        if token_path:
            import hmac
            expected = Path(token_path).read_bytes().strip()
            supplied = self.headers.get("X-Panel-Token", "").encode()
            if not expected or self.client_address[0] != SHOW_IP or not hmac.compare_digest(expected, supplied):
                return self.send_error(403)
        n = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(n)
        try:
            d = json.loads(body)
        except Exception:
            d = {}
        with open(TMP / "events.log", "a") as f:
            f.write(json.dumps(d) + "\n")
        try:
            eid = str(d.get("id") or "")
            forward = (
                d.get("type") == "touch" and (eid == "device_toggle" or eid.startswith("color_"))
            ) or (
                d.get("type") == "change" and eid in ("light", "dim", "setpoint")
            )
            if forward:
                req = urllib.request.Request(
                    DEVICE_EVENT,
                    data=json.dumps(d).encode(),
                    method="POST",
                    headers={"Content-Type": "application/json"},
                )
                urllib.request.urlopen(req, timeout=2).close()
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"ok")
                return
            if d.get("type") == "touch" and d.get("id") == "text":
                panel_post("/scene", text_scene())
                with state_lock:
                    if not text_open.is_set():
                        remaining = max(0.0, deadline - time.monotonic())
                        pause_started = time.monotonic()
                        text_open.set()
            elif d.get("type") == "touch" and d.get("id") == "back" and latest_scene:
                panel_post("/scene", latest_scene)
                with state_lock:
                    if text_open.is_set():
                        text_open.clear()
                        deadline = time.monotonic() + remaining
        except Exception as e:
            print("event scene failed:", e, flush=True)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *a):
        pass


def serve_events():
    ThreadingHTTPServer((os.environ.get("ECHO_PANEL_BIND", "0.0.0.0"), EVENT_PORT), EventHandler).serve_forever()


def next_boundary(now, allow_current=True):
    n = now.replace(second=0, microsecond=0)
    # Starting a little after a boundary still shows that boundary's card.
    if allow_current and n.minute % 5 == 0 and now.second < SECONDS:
        return now
    add = (5 - n.minute % 5) % 5
    if add == 0:
        add = 5
    return n + timedelta(minutes=add)


async def main():
    global deadline, remaining, pause_started
    mix.DIR.mkdir(parents=True, exist_ok=True)
    threading.Thread(target=serve_events, daemon=True).start()
    print("image cycle ready; events on", EVENT_PORT, flush=True)
    while True:
        now = datetime.now()
        nxt = next_boundary(now)
        wait = (nxt - now).total_seconds()
        if wait > 0:
            await asyncio.sleep(wait)
        while DEVICE_HOLD.exists():
            await asyncio.sleep(1)
        if not images_on():
            print("image cycle off; skipping", flush=True)
            now = datetime.now()
            await asyncio.sleep(max(1, (next_boundary(now, allow_current=False) - now).total_seconds()))
            continue
        try:
            card = pick_card()
            publish(card)
            # Arm the timer before opening the page: a tap on "Text lesen"
            # during the opening command must pause it, not be cleared.
            with state_lock:
                text_open.clear()
                remaining = float(SECONDS)
                deadline = time.monotonic() + remaining
                pause_started = 0.0
            await addon_command("show")
            while True:
                with state_lock:
                    paused = text_open.is_set() or DEVICE_HOLD.exists()
                    left = deadline - time.monotonic()
                    pause_len = time.monotonic() - pause_started if paused else 0.0
                if paused:
                    if pause_len >= MAX_TEXT_PAUSE:
                        break
                    await asyncio.sleep(0.5)
                    continue
                if left <= 0:
                    break
                await asyncio.sleep(min(0.5, left))
            await addon_command("close")
        except Exception as e:
            print("cycle failed:", e, flush=True)
            try:
                await addon_command("close")
            except Exception:
                pass
        # If publishing took a little, wait for the next boundary rather than drift.
        now = datetime.now()
        # Never re-enter the same 5-minute slot after a failed or fast cycle.
        await asyncio.sleep(max(1, (next_boundary(now, allow_current=False) - now).total_seconds()))


if __name__ == "__main__":
    asyncio.run(main())
