"""Per-device TECHO5 chat relay. Gateway owner token never leaves this host.

Fast path: the same local smart-home resolver the XiaoZhi devices use
(`alexa-direct/smarthome_cli.py`). It writes device datapoints directly, with no
Alexa round trip and no agent. Unresolved requests go to the agent unless execution is uncertain.
"""
import hmac, json, logging, os, pathlib, re, ssl, subprocess, threading, time
from datetime import datetime, timedelta
import urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CFG = pathlib.Path.home() / '.config/echo-dot-jarvis/proxy.json'
GATEWAY = pathlib.Path.home() / '.openclaw/openclaw.json'
LAT = pathlib.Path.home() / '.local/state/echo-dot-relay/latency.jsonl'
LIMIT = 256 * 1024
lock = threading.BoundedSemaphore(1)

SMARTHOME_DIR = os.environ.get(
    'JARVIS_SMARTHOME_DIR', str(pathlib.Path.home() / '.local/share/alexa-direct'))
SMARTHOME_CLI = os.path.join(SMARTHOME_DIR, 'smarthome_cli.py')
SMARTHOME_PY = os.environ.get(
    'JARVIS_SMARTHOME_PY',
    str(pathlib.Path.home() / '.local/share/jarvis-realtime-bridge/.venv/bin/python'))


def lat(ev, **kw):
    """Append one timestamped stage to the latency log. Never logs speech text."""
    try:
        LAT.parent.mkdir(parents=True, exist_ok=True)
        rec = {'t': round(time.time(), 6), 'ev': ev}
        rec.update(kw)
        with open(LAT, 'a') as f:
            f.write(json.dumps(rec) + '\n')
    except Exception:
        pass


ALARM_WORDS = re.compile(r"\b(?:wecker|alarm)\b", re.IGNORECASE)
ALARM_TIME = re.compile(r"(?:um\s*)?(?<!\d)(\d{1,2})(?::(\d{2}))?\s*(?:uhr)?", re.IGNORECASE)
ALARM_PENDING = {}
ALARM_LOCK = threading.Lock()


def alarm_tool(args):
    return {'id': 'local-alarm', 'object': 'chat.completion',
            'choices': [{'index': 0,
                         'message': {'role': 'assistant', 'content': '',
                                     'tool_calls': [{'id': 'call_alarm_1',
                                                     'type': 'function',
                                                     'function': {'name': 'set_alarm',
                                                                  'arguments': json.dumps(args, ensure_ascii=False)}}]},
                         'finish_reason': 'tool_calls'}]}


def local_alarm(text, client):
    """Handle an alarm sentence locally, including the 1-3/12 ambiguity."""
    if not text:
        return None
    low = text.casefold()
    # A short answer to the previous clarification need not contain "Wecker".
    with ALARM_LOCK:
        pending = ALARM_PENDING.get(client)
        if pending:
            if 'abbrechen' in low or 'doch nicht' in low:
                ALARM_PENDING.pop(client, None)
                return 'completion', 'Okay, ich stelle keinen Wecker.'
            if 'nacht' in low or 'morgens' in low or 'früh' in low or 'frueh' in low:
                hour = pending[0]
                ALARM_PENDING.pop(client, None)
                return 'tool', alarm_tool({'time': f'{hour:02d}:{pending[1]:02d}', 'days': 'once', 'label': 'Wecker'})
            if 'mittag' in low or 'nachmittag' in low:
                hour = pending[0] + 12 if pending[0] < 12 else pending[0]
                ALARM_PENDING.pop(client, None)
                return 'tool', alarm_tool({'time': f'{hour:02d}:{pending[1]:02d}', 'days': 'once', 'label': 'Wecker'})
            mt = ALARM_TIME.search(text)
            if mt:
                h = int(mt.group(1)); m = int(mt.group(2) or 0)
                ALARM_PENDING.pop(client, None)
                return 'tool', alarm_tool({'time': f'{h:02d}:{m:02d}', 'days': 'once', 'label': 'Wecker'})
            ALARM_PENDING.pop(client, None)
    if not ALARM_WORDS.search(text):
        return None
    duration = re.search(r"\bin\s+(\d+)\s*(stunden?|std|minuten?|min)\b", low)
    if duration and 'um' not in low:
        n = int(duration.group(1))
        unit = duration.group(2)
        delta = timedelta(hours=n) if unit.startswith(('stunde', 'std')) else timedelta(minutes=n)
        target = datetime.now() + delta
        if target.date() <= datetime.now().date() or target.date() == datetime.now().date() + timedelta(days=1):
            return 'tool', alarm_tool({'time': target.strftime('%H:%M'), 'days': 'once', 'label': 'Wecker'})
    mt = ALARM_TIME.search(text)
    if not mt:
        return None
    h, m = int(mt.group(1)), int(mt.group(2) or 0)
    if h > 23 or m > 59:
        return None
    period = ('pm' if any(x in low for x in ('abend', 'nachmittag')) else
              'am' if any(x in low for x in ('nacht', 'morgens', 'früh', 'frueh')) else '')
    if period == 'pm' and h < 12: h += 12
    elif period == 'am' and h == 12: h = 0
    if not period and (1 <= h <= 3 or h == 12):
        with ALARM_LOCK:
            ALARM_PENDING[client] = (h, m)
        return 'completion', f'Meinst du {h} Uhr nachts oder {h + 12} Uhr?'
    return 'tool', alarm_tool({'time': f'{h:02d}:{m:02d}', 'days': 'once', 'label': 'Wecker'})


def gateway_auth():
    c = json.loads(GATEWAY.read_text())
    token = c['gateway']['auth']['token']
    if isinstance(token, dict):
        provider = c['secrets']['providers'][token['provider']]
        if token['source'] != 'file':
            raise RuntimeError('unsupported credential source')
        v = json.loads(pathlib.Path(provider['path']).expanduser().read_text())
        for bit in token['id'].strip('/').split('/'):
            v = v[bit]
        token = v
    ctx = ssl.create_default_context(cafile=c['gateway']['tls']['certPath'])
    return token, ctx


REMINDER_RE = re.compile(
    r"^\s*(?:bitte\s+)?(?:erinnere|erinner)\s+mich\s+"
    r"(?:in\s+(?P<num>\d+)\s*(?P<unit>minuten?|min|stunden?|std|stunde)|"
    r"um\s+(?P<clock>\d{1,2}(?::\d{2})?))\s*"
    r"(?:an\s+)?(?P<label>.+?)\s*[.!?]?$",
    re.IGNORECASE,
)


def local_reminder(text):
    """Set a TECHO5 reminder for simple German sentences.

    The direct voice model has alarm and timer tools but no reminder tool. This
    host-side fast path fills that gap without Home Assistant.
    """
    m = REMINDER_RE.match(text or "")
    if not m:
        return None, None
    label = (m.group("label") or "").strip(" .!?")
    if not label:
        return None, None
    if m.group("num"):
        num = int(m.group("num"))
        unit_raw = (m.group("unit") or "").lower()
        if unit_raw.startswith(("stunde", "std")):
            time_text = f"in {num} hour" + ("" if num == 1 else "s")
            spoken_time = f"in {num} Stunde" + ("" if num == 1 else "n")
        else:
            time_text = f"in {num} minute" + ("" if num == 1 else "s")
            spoken_time = f"in {num} Minute" + ("" if num == 1 else "n")
    else:
        clock = m.group("clock") or ""
        if ":" not in clock:
            clock += ":00"
        hh, mm = clock.split(":", 1)
        clock = f"{int(hh):02d}:{int(mm):02d}"
        time_text = clock
        spoken_time = f"um {clock}"
    try:
        req = urllib.request.Request(
            "http://127.0.0.1:18094/reminder",
            data=json.dumps({"time": time_text, "label": label}).encode(),
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=8) as r:
            if r.status != 200:
                return None, None
        return f"Erinnerung {spoken_time}: {label}.", {"ok": True, "time": time_text, "label": label}
    except Exception:
        return None, None


def silence_enabled(cfg, assistant):
    ids = cfg.get('silent_show_ids')
    return isinstance(ids, list) and assistant in ids and assistant in cfg.get('device_tokens', {})


def silence_reply(out):
    choices = out.get('choices') if isinstance(out, dict) else None
    if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
        return False
    msg = choices[0].get('message')
    if not isinstance(msg, dict) or msg.get('role') != 'assistant':
        return False
    if msg.get('tool_calls') is not None or msg.get('function_call') is not None:
        return False
    text = msg.get('content')
    if not isinstance(text, str) or re.sub(r'[^\w]+', ' ', text.casefold()).strip() not in (
            'still', 'ich bin still', 'ich schweige', 'nichts zu sagen'):
        return False
    msg['content'] = ''
    return True


def route_home(messages, result, assistant):
    """No second attempt after a possible write. Never replay a model reply."""
    if (not result or result.get('ok') or result.get('failed') or result.get('datapoint')
            or str(result.get('reason') or '').startswith('fehler:')):
        return None
    import urllib.parse
    device = ' ' + urllib.parse.quote(assistant, safe='') if assistant else ''
    rule = f"""Für diesen Echo-Turn: Die lokale Erkennung konnte den Satz nicht auflösen.
Nur für unmittelbare Smart-Home-Gerätebefehle und Gerätefragen, auch Messwerte:
Verwende via exec ausschließlich ~/.local/share/echo-jarvis-smarthome/echo-home
mit Argumenten lookup SUCHWORT für eine lesende Suche oder local SATZ{device} für den Auftrag.
Ersetze SUCHWORT bzw. SATZ durch EIN vollständig URL-kodiertes Argument (Leerzeichen %20).
Suche zuerst mit lookup nach dem gehörten Gerätenamen ohne Schaltwörter. Berücksichtige
Hörfehler, getrennte Wörter und ähnliche Aussprache. Nur bei eindeutigem Treffer aus der
Geräteverwaltung direkt local mit dem vollständigen korrigierten Satz aufrufen, nicht nur
mit dem Namen. Aktion, Raum und Wert beibehalten. Sonst nachfragen, keine Ersatzgruppe.
Beispiele: Wie ist die Temperatur von GERÄT? Schalte GERÄT aus. GERÄT auf 40 Prozent.
GERÄT auf gelb. Stelle GERÄT auf 22 Grad. Fragen niemals in Schreibbefehle umdeuten.
Nur einmal local ausführen. Kein direkter ioBroker-, HTTP- oder Alexa-Ersatzweg.
Nur aus aktuellem answer/confirmation antworten. Bei Fehler oder Timeout nicht wiederholen,
keinen Erfolg behaupten. Andere Anliegen und native Echo-Werkzeuge bleiben unverändert."""
    return [*messages[:-1], {'role': 'system', 'content': rule}, messages[-1]]


IMAGES = pathlib.Path.home() / '.local/state/echo-show-news/images.state'
IMAGE_NOUN = r'(?:bilder(?:zyklus)?|bildanzeige|fotozyklus)'
IMAGES_RE = re.compile(
    rf'(?:bitte )?(?:(?:schalte?|mache?|stelle?|nimm) )?(?:(?:die|den|das) )?{IMAGE_NOUN} '
    r'(?:bitte )?(aus|ab|an|ein|einschalten|ausschalten|deaktivieren|aktivieren|stoppen)'
    r'(?: bitte)?(?: machen| schalten)?')
IMAGE_QUERY = re.compile(
    rf'(?:(?:sind|ist) )?(?:(?:die|der) )?{IMAGE_NOUN}(?: (?:an|aus|aktiv|eingeschaltet|ausgeschaltet))?')


def local_images(text):
    """Change only scheduled images, never the Show touch event service."""
    import tempfile
    phrase = ' '.join((text or '').lower().split()).rstrip('.!?')
    match = IMAGES_RE.fullmatch(phrase)
    if not match and not IMAGE_QUERY.fullmatch(phrase):
        return None, None
    try:
        try:
            value = IMAGES.read_text().strip().lower()
        except FileNotFoundError:
            value = 'on'
        if not match:
            if value not in ('on', 'off'):
                raise ValueError('invalid image state')
            on = value == 'on'
            return ('Die Bildanzeige ist an.' if on else 'Die Bildanzeige ist aus.'), {'ok': True, 'images': on}
        want = match[1] in ('an', 'ein', 'einschalten', 'aktivieren')
        IMAGES.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile('w', dir=IMAGES.parent, delete=False) as tmp:
            tmp.write('on\n' if want else 'off\n')
        os.replace(tmp.name, IMAGES)
        return ('Bildanzeige eingeschaltet.' if want else 'Bildanzeige ausgeschaltet.'), {'ok': True, 'images': want}
    except (OSError, ValueError):
        return 'Die Bildeinstellung ist nicht verfügbar.', {'ok': False}


def local_smarthome(text, assistant=None):
    """Resolve and execute a command with the shared local resolver.

    Returns (spoken_text, result) when it succeeded, else (None, result|None).
    """
    if not text or len(text) > 500:
        return None, None
    env = dict(os.environ)
    env['PYTHONPATH'] = SMARTHOME_DIR
    # Optional stable assistant id for room/group commands such as "Licht an".
    # The id is configured by token in proxy.json; no network address is
    # exposed to the resolver as an identity by accident.
    if assistant:
        env['OPENCLAW_VOICE_DEVICE_ID'] = assistant
    started = time.time()
    lat('local_start')
    try:
        raw = subprocess.run([SMARTHOME_PY, SMARTHOME_CLI, text], capture_output=True,
                             text=True, timeout=8, env=env).stdout.strip()
    except Exception as exc:
        lat('local_error', err=type(exc).__name__)
        return None, None
    finally:
        lat('local_end', seconds=round(time.time() - started, 3))
    line = raw.splitlines()[-1] if raw else ''
    try:
        result = json.loads(line)
    except Exception:
        return None, None
    if not isinstance(result, dict):
        return None, None
    if result.get('ok') is True:
        spoken = result.get('confirmation') or result.get('answer')
        if spoken:
            return spoken, result
    return None, result


def identify_device(cfg, authorization):
    """Only a unique per-device bearer token establishes the assistant ID."""
    tokens = cfg.get('device_tokens')
    if not isinstance(tokens, dict) or not authorization.isascii():
        return None
    seen = set()
    matched = None
    for device, token in tokens.items():
        if (not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:-]{0,95}', device)
                or not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9_-]{43,128}', token)
                or token in seen):
            return None
        seen.add(token)
        if hmac.compare_digest(authorization, 'Bearer ' + token):
            matched = device
    return matched


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def log_message(self, fmt, *args):
        pass

    def reply(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        lat('reply', status=status)

    def completion(self, text):
        return {'id': 'local-home', 'object': 'chat.completion',
                'choices': [{'index': 0,
                             'message': {'role': 'assistant', 'content': text},
                             'finish_reason': 'stop'}]}

    def do_POST(self):
        cfg = json.loads(CFG.read_text())
        if self.path != '/v1/chat/completions':
            return self.reply(404, {'error': 'not found'})
        headers = self.headers.get_all('Authorization', [])
        assistant = identify_device(cfg, headers[0]) if len(headers) == 1 else None
        if assistant is None:
            return self.reply(401, {'error': 'unauthorized'})
        try:
            n = int(self.headers.get('Content-Length', '0'))
            if not 0 < n <= LIMIT:
                return self.reply(413, {'error': 'body size'})
            data = json.loads(self.rfile.read(n))
            messages = data.get('messages')
            if not isinstance(messages, list) or not 1 <= len(messages) <= 100:
                raise ValueError('messages')
            if data.get('stream'):
                raise ValueError('streaming not supported')
            body = {k: data[k] for k in ('messages', 'tools', 'tool_choice', 'temperature')
                    if k in data}
            body.update(model='openclaw/voice', user='techo5-household', stream=False)
        except (ValueError, TypeError, AttributeError):
            return self.reply(400, {'error': 'invalid request'})

        lat('request')
        text = ''
        for m in reversed(messages):
            if isinstance(m, dict) and m.get('role') == 'user' and isinstance(m.get('content'), str):
                text = m['content']
                break

        alarm = local_alarm(text, assistant)
        if alarm:
            kind, payload = alarm
            logging.info('local alarm %s', kind)
            if kind == 'completion':
                return self.reply(200, self.completion(payload))
            return self.reply(200, payload)

        spoken, _ = local_images(text)
        if spoken:
            logging.info('local image cycle answered')
            return self.reply(200, self.completion(spoken))

        spoken, _ = local_reminder(text)
        if spoken:
            logging.info('local reminder answered')
            return self.reply(200, self.completion(spoken))

        spoken, result = local_smarthome(text, assistant=assistant)
        if spoken:
            logging.info('local smart-home command answered')
            return self.reply(200, self.completion(spoken))

        if (text and len(text) <= 500 and isinstance(messages[-1], dict)
                and messages[-1].get('role') == 'user'):
            body['messages'] = route_home(messages, result, assistant)
            if body['messages'] is None:
                return self.reply(200, self.completion(
                    'Der Gerätestatus ist unklar. Ich wiederhole den Auftrag nicht.'))

        quiet = silence_enabled(cfg, assistant)
        if quiet and isinstance(messages[-1], dict) and messages[-1].get('role') == 'user':
            body['messages'].insert(len(body['messages']) - 1, {
                'role': 'system', 'content': 'Du sprichst über einen Echo Show. Wenn der Beitrag '
                'kein Auftrag und keine Frage ist und du nichts zu sagen hast, antworte exakt '
                'mit Still. Dann endet das Nachhören ohne Sprachausgabe.'})
        if not lock.acquire(False):
            return self.reply(429, {'error': 'voice turn already running'})
        lat('agent_start')
        start = time.monotonic()
        status = 502
        try:
            token, ctx = gateway_auth()
            req = urllib.request.Request(
                'https://127.0.0.1:18789/v1/chat/completions',
                data=json.dumps(body).encode(),
                headers={'Content-Type': 'application/json',
                         'Authorization': 'Bearer ' + token})
            with urllib.request.urlopen(req, context=ctx, timeout=110) as r:
                out = json.load(r)
                status = r.status
            lat('agent_done')
            if quiet and status == 200 and silence_reply(out):
                lat('show_silent_end')
            self.reply(status, out)
        except urllib.error.HTTPError as e:
            status = e.code
            self.reply(status, {'error': 'upstream request failed', 'status': status})
        except (OSError, ValueError, KeyError):
            self.reply(502, {'error': 'gateway unavailable or invalid response'})
        finally:
            lock.release()
            logging.info('voice request status=%s duration=%.1fs', status, time.monotonic() - start)


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(message)s')
    cfg = json.loads(CFG.read_text())
    ThreadingHTTPServer((cfg['bind'], cfg['port']), Handler).serve_forever()
