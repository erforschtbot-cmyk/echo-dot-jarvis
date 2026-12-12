"""TECHO5 Tessera transport and legacy single-light mapping."""
import hashlib, asyncio, os, json, secrets, colorsys, urllib.request, urllib.parse, time, re, threading
from pathlib import Path
import aioesphomeapi as api
NAME = os.getenv('TESSERA_LIGHT_NAME', '').strip()
TARGETS = {k: os.getenv('TESSERA_' + k.upper(), '').strip() for k in ('onoff', 'brightness', 'color')}
identity = hashlib.sha256(json.dumps([NAME, TARGETS], sort_keys=True).encode()).hexdigest()[:12]
ENTITY = 'light.echo_' + identity
REV = 'ec41' + identity
mutex = threading.Lock()

def matches(result, devices):
    """Require both a local allowlist and an exact match in the :8088 catalog."""
    if not NAME or not all(TARGETS.values()) or len(set(TARGETS.values())) != 3:
        return False
    if result.get('device') != NAME or result.get('datapoint') not in TARGETS.values() or (not result.get('ok')) or result.get('query') or result.get('dry_run'):
        return False
    rows = [x for x in devices if x.get('name') == NAME and (not x.get('broken')) and (not x.get('deleted'))]
    return len(rows) == 1 and all(((rows[0].get('capTargets') or {}).get(k) == v for k, v in TARGETS.items()))

def io(k, v=None):
    url = os.getenv('IOBROKER_URL', 'http://127.0.0.1:8087').rstrip('/')
    path = '/get/' + urllib.parse.quote(TARGETS[k], safe='') if v is None else '/set/' + urllib.parse.quote(TARGETS[k], safe='') + '?' + urllib.parse.urlencode({'value': str(v).lower() if type(v) == bool else v})
    with urllib.request.urlopen(url + path, timeout=3) as r:
        res = json.load(r)
    if v is None:
        return res['val']

def state():
    on, b, c = [io(k) for k in ('onoff', 'brightness', 'color')]
    if type(on) != bool or type(b) not in (int, float) or (not 0 <= b <= 100):
        raise ValueError('invalid lamp state')
    a = dict(friendly_name=NAME, brightness=round(b * 2.55), supported_color_modes=['hs', 'color_temp'], min_color_temp_kelvin=2200, max_color_temp_kelvin=6500)
    if re.fullmatch('#[a-fA-F0-9]{6}', str(c)):
        h, s, _ = colorsys.rgb_to_hsv(*(i / 255 for i in bytes.fromhex(c[1:])))
        a['hs_color'] = [round(h * 360), round(s * 100)]
    return dict(op='state', i=0, entity=ENTITY, name=NAME, state='on' if on else 'off', a=a)

def decode(e, entity=None):
    """Parse literal JSON only; never evaluate templates."""
    if e.data.get('entity_id') != (entity or ENTITY) or e.is_event:
        return
    if e.service == 'light.toggle':
        return ('toggle', None)
    if e.service == 'light.turn_off':
        return ('onoff', False)
    if e.service != 'light.turn_on':
        return
    for k in ('brightness_pct', 'hs_color', 'color_temp_kelvin'):
        if k not in e.data_template:
            continue
        s = e.data_template[k].strip()
        if not (s.startswith('{{') and s.endswith('}}')):
            return
        v = json.loads(s[2:-2])
        num = lambda x: type(x) in (float, int)
        if k == 'brightness_pct' and num(v) and (0 < v <= 100):
            return ('brightness', max(1, round(v)))
        if k == 'hs_color' and isinstance(v, list) and (len(v) == 2) and all(map(num, v)) and (0 <= v[0] <= 360) and (0 <= v[1] <= 100):
            rgb = colorsys.hsv_to_rgb(v[0] / 360, v[1] / 100, 1)
            return ('color', '#%02X%02X%02X' % tuple((round(x * 255) for x in rgb)))
        if k == 'color_temp_kelvin' and num(v) and (2200 <= v <= 6500):
            f = (v - 2200) / 4300
            return ('color', '#FF%02X%02X' % (round(157 + 98 * f), round(55 + 200 * f)))
        return
    if not e.data_template:
        return ('onoff', True)

def change(cmd):
    k, v = cmd
    on = io('onoff')
    if type(on) != bool:
        raise ValueError('invalid switch state')
    if k == 'toggle':
        k, v = ('onoff', not on)
    if k != 'onoff' and (not on):
        io('onoff', True)
    io(k, v)
    time.sleep(0.25)
    print('Tessera touch', k, v, 'readback', io(k), flush=True)

async def run(active, seconds, view=None):
    while not mutex.acquire(False):
        if not active():
            return
        await asyncio.sleep(0.1)
    try:
        await session(active, seconds, view)
    finally:
        mutex.release()

async def session(active, seconds, view=None):
    c = api.APIClient(os.environ['ECHO_SHOW_IP'], 6053, None, noise_psk=Path(os.environ['ECHO_SHOW_KEY']).read_text().strip())
    await c.connect(login=True)
    try:
        _, services = await c.list_entities_services()
        srv = {s.name: s for s in services}
        q = asyncio.Queue(32)

        def receive(e):
            try:
                cmd = view.decode(e) if view else decode(e)
                if cmd and active() and (not q.full()):
                    print('Tessera received', cmd, flush=True)
                    q.put_nowait(cmd)
            except Exception as ex:
                print('Tessera ignored', type(ex).__name__, flush=True)

        async def send(m):
            a = await c.execute_service(srv['screen_message'], {'message': json.dumps(m, separators=(',', ':'))}, return_response=True, timeout=5)
            if not a.success:
                raise RuntimeError('screen_message')
            return json.loads(a.response_data)
        h = await send(dict(v=2, op='hello', request=secrets.token_hex(8)))
        seq = 0
        tiles = await asyncio.to_thread(view.tiles) if view else [await asyncio.to_thread(state)]
        rev = 'ec52' + hashlib.sha256(json.dumps([(t['entity'],t['name']) for t in tiles]).encode()).hexdigest()[:12] if view else REV
        title = view.name if view else NAME
        owned = {rev, ''}
        if view:
            owned.update(view.cfg.get('previous_revisions', []))
            previous = Path.home()/'.local/state/echo-show-panel'/('layout-' + hashlib.sha256(os.environ['ECHO_SHOW_IP'].encode()).hexdigest()[:12])
            if previous.exists():owned.add(previous.read_text().strip())
        if h.get('rev') not in owned:
            raise RuntimeError('foreign layout')

        async def push(m):
            nonlocal seq
            seq += 1
            a = await send(dict(m, v=2, session=h['session'], rev=rev, seq=seq))
            if a.get('seq') != seq or a.get('session') != h['session'] or a.get('status') not in ('Synced', 'Loading tiles'):
                raise RuntimeError(str(a.get('status')))
            if m['op'] in ('commit', 'state') and a.get('rev') != rev:
                raise RuntimeError('rev')
        if not active():return
        if h.get('rev') != rev:
            await push(dict(op='begin', title=title, pages=1, tiles=len(tiles), home=0, grid=[2,2],clock_24h=True))
            await push(dict(op='page',p=0,id='home',title=title,items=[]))
            for i,tile in enumerate(tiles):
                wide=len(tiles)<=2
                await push(dict(tile,op='tile',slot=i*2 if wide else i,o={'size':'wide' if wide else 'single'}))
            await push(dict(op='commit'))
            if view:
                previous.parent.mkdir(parents=True,exist_ok=True)
                previous.write_text(rev)
        else:
            for tile in tiles:await push(tile)
        if not active():
            return
        # TECHO5 broadcasts actions only to clients subscribed to states too.
        c.subscribe_service_calls(receive)
        ready = asyncio.Event()
        c.subscribe_states(lambda _: ready.set())
        await asyncio.wait_for(ready.wait(), 5)
        print('Tessera state subscription ready', flush=True)
        await c.execute_service(srv['dashboard_show_view'], {'path': '', 'mode': 'tessera'})
        print('Tessera active', [t['entity'].split('.')[0] for t in tiles], flush=True)
        end = time.monotonic() + seconds
        try:
            while active() and time.monotonic() < end:
                try:
                    cmd = await asyncio.wait_for(q.get(), 0.25)
                except asyncio.TimeoutError:
                    continue
                if cmd[0] == 'color':
                    await asyncio.sleep(0.13)
                    while not q.empty() and q._queue[0][0] == 'color':
                        cmd = q.get_nowait()
                if not active() or time.monotonic() >= end:
                    break
                await asyncio.to_thread(view.change if view else change, cmd)
                fresh = await asyncio.to_thread(view.tiles) if view else [await asyncio.to_thread(state)]
                if [t['entity'] for t in fresh]!=[t['entity'] for t in tiles]:raise RuntimeError('device capabilities changed')
                for tile in fresh:await push(tile)
        finally:
            await c.execute_service(srv['dashboard_hide'], {})
    finally:
        await c.disconnect()
