"""One-device TECHO5 chat relay. Gateway owner token never leaves this host.

Fast path: the same local smart-home resolver the XiaoZhi devices use
(`alexa-direct/smarthome_cli.py`). It writes device datapoints directly, with no
Alexa round trip and no agent. Anything it cannot resolve goes to the agent.
"""
import hmac, json, logging, os, pathlib, ssl, subprocess, threading, time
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


def local_smarthome(text, assistant=None):
    """Resolve and execute a command with the shared local resolver.

    Returns (spoken_text, result) when it succeeded, else (None, result|None).
    """
    if not text or len(text) > 500:
        return None, None
    env = dict(os.environ)
    env['PYTHONPATH'] = SMARTHOME_DIR
    # Optional stable assistant id for room/group commands such as "Licht an".
    # The id is configured per client IP in proxy.json; no network address is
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
        if self.client_address[0] not in cfg['allowed_ips']:
            return self.reply(403, {'error': 'client not allowed'})
        if not hmac.compare_digest(self.headers.get('Authorization', ''),
                                   'Bearer ' + cfg['device_token']):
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

        assistant = (cfg.get('devices') or {}).get(self.client_address[0])
        spoken, _ = local_smarthome(text, assistant=assistant)
        if spoken:
            logging.info('local smart-home command answered')
            return self.reply(200, self.completion(spoken))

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
