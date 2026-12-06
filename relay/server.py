"""One-device TECHO5 chat relay. Gateway owner token never leaves this host."""
import hmac,json,logging,pathlib,re,secrets,ssl,threading,time,urllib.request,urllib.error
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
CFG=pathlib.Path.home()/'.config/echo-dot-jarvis/proxy.json'
GATEWAY=pathlib.Path.home()/'.openclaw/openclaw.json'
LIMIT=256*1024
lock=threading.BoundedSemaphore(1)

def gateway_auth():
 c=json.loads(GATEWAY.read_text()); token=c['gateway']['auth']['token']
 if isinstance(token,dict):
  provider=c['secrets']['providers'][token['provider']]
  if token['source']!='file': raise RuntimeError('unsupported credential source')
  v=json.loads(pathlib.Path(provider['path']).expanduser().read_text())
  for bit in token['id'].strip('/').split('/'): v=v[bit]
  token=v
 ctx=ssl.create_default_context(cafile=c['gateway']['tls']['certPath'])
 return token,ctx


FAST_HOME=re.compile(r'^\s*(?:(?:schalte|schalt|mache|mach)\s+)?(?:den\s+|die\s+|das\s+)?[a-zäöüß0-9][a-zäöüß0-9 _-]{1,40}\s+(an|aus)\s*[.!]?\s*$',re.I)

def fast_home(text):
 """True for a bare on/off command, the only shape handled without the agent."""
 t=(text or '').strip()
 if not t or len(t)>60: return False
 low=' '+t.lower()+' '
 if ' und ' in low or ',' in t or '?' in t or ' dann ' in low: return False
 return bool(FAST_HOME.match(t))

def invoke_home(text):
 token,ctx=gateway_auth()
 body=json.dumps({'tool':'iobroker_alexa','args':{'text':text}}).encode()
 req=urllib.request.Request('https://127.0.0.1:18789/tools/invoke',data=body,
   headers={'Content-Type':'application/json','Authorization':'Bearer '+token})
 with urllib.request.urlopen(req,context=ctx,timeout=20) as r:
  d=json.load(r)
 return bool(d)

class Handler(BaseHTTPRequestHandler):
 def setup(self):
  super().setup();self.connection.settimeout(15)
 def log_message(self,fmt,*args): pass
 def reply(self,status,data):
  body=json.dumps(data).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
 def do_POST(self):
  cfg=json.loads(CFG.read_text())
  if self.path!='/v1/chat/completions': return self.reply(404,{'error':'not found'})
  if self.client_address[0] not in cfg['allowed_ips']: return self.reply(403,{'error':'client not allowed'})
  if not hmac.compare_digest(self.headers.get('Authorization',''),'Bearer '+cfg['device_token']): return self.reply(401,{'error':'unauthorized'})
  try:
   n=int(self.headers.get('Content-Length','0'))
   if not 0<n<=LIMIT: return self.reply(413,{'error':'body size'})
   data=json.loads(self.rfile.read(n));messages=data.get('messages')
   if not isinstance(messages,list) or not 1<=len(messages)<=100: raise ValueError('messages')
   if data.get('stream'): raise ValueError('streaming not supported')
   body={k:data[k] for k in ('messages','tools','tool_choice','temperature') if k in data}
   body.update(model='openclaw/voice',user='techo5-dot-G090LF1174460658',stream=False)
  except (ValueError,TypeError,AttributeError): return self.reply(400,{'error':'invalid request'})
  text=''
  for m in reversed(messages):
   if isinstance(m,dict) and m.get('role')=='user' and isinstance(m.get('content'),str):
    text=m['content'];break
  if fast_home(text):
   try:
    invoke_home(text)
    logging.info('fast home command accepted')
    return self.reply(200,{'id':'fast-home','object':'chat.completion','choices':[{'index':0,'message':{'role':'assistant','content':'Erledigt.'},'finish_reason':'stop'}]})
   except Exception:
    logging.warning('fast home command failed; falling back to the agent')
  if not lock.acquire(False): return self.reply(429,{'error':'voice turn already running'})
  start=time.monotonic();status=502
  try:
   token,ctx=gateway_auth()
   req=urllib.request.Request('https://127.0.0.1:18789/v1/chat/completions',data=json.dumps(body).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer '+token})
   with urllib.request.urlopen(req,context=ctx,timeout=110) as r:
    out=json.load(r);status=r.status
   self.reply(status,out)
  except urllib.error.HTTPError as e:
   status=e.code;self.reply(status,{'error':'upstream request failed','status':status})
  except (OSError,ValueError,KeyError):
   self.reply(502,{'error':'gateway unavailable or invalid response'})
  finally:
   lock.release();logging.info('voice request status=%s duration=%.1fs',status,time.monotonic()-start)

if __name__=='__main__':
 logging.basicConfig(level=logging.INFO,format='%(asctime)s %(message)s')
 cfg=json.loads(CFG.read_text());ThreadingHTTPServer((cfg['bind'],cfg['port']),Handler).serve_forever()
