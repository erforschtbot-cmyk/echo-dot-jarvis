import os,asyncio,time,sys,pathlib,aioesphomeapi as a
V=a.VoiceAssistantEventType
fields=['follow_up_1','max_listen_1','max_think_1','microphone_end_of_speech_pause']
prefix='addon_jarvis_onset_'
def parse(s):
 w,l,t,p,b=s.split(',')
 vals=[int(w),int(l),int(t),float(p)]
 if not(2<=vals[0]<=30 and 5<=vals[1]<=60 and 5<=vals[2]<=300 and .6<=vals[3]<=2 and b in ('true','false')):raise ValueError()
 return vals,b=='true'
def fresh(v,turn,age):
 parts=v.split(':')
 return bool(turn and len(parts)==3 and parts[:2]==['background',turn] and parts[2].isdecimal() and len(parts[2])<=5 and 4.7<age<62 and abs(age-int(parts[2])/1000)<.45)
async def run():
 name=sys.argv[1]
 host,key=os.environ['ECHO_SHOW_IP'],os.environ['ECHO_SHOW_KEY']
 c=a.APIClient(host,6053,None,noise_psk=(pathlib.Path.home()/key).read_text().strip())
 gone=asyncio.Event()
 async def stop(*args,**kwargs):gone.set()
 await c.connect(login=True,on_stop=stop)
 try:
  es,_=await c.list_entities_services()
  keys={e.object_id:e.key for e in es}
  bykey={keys[n]:n for n in fields+[prefix+'times',prefix+'signal','addon_listening']}
  current={};watch=None;turn=None;speech=False;wait=5;enabled=False;change=asyncio.Event()
  def update(x):
   nonlocal watch,speech,turn
   n=bykey.get(x.key)
   if not n:return
   first=n not in current
   current[n]=v=x.state
   if n==prefix+'times':change.set()
   if n!=prefix+'signal' or first or not enabled:return
   now=time.monotonic()
   if v.startswith('watch:'):turn=v[6:];watch=now;speech=False;return
   if watch is None:return
   age=now-watch
   if speech and fresh(v,turn,age):
    c.send_voice_assistant_event(V.VOICE_ASSISTANT_RUN_END,{})
    print('background cancel')
   if v!='speech' or speech:watch=None
   if speech:return
   event=None
   if v=='speech' and .2<age<wait:speech=True;event=V.VOICE_ASSISTANT_STT_VAD_START
   if v=='quiet' and wait-.35<age<wait+.35:event=V.VOICE_ASSISTANT_RUN_END
   if event is not None:
    c.send_voice_assistant_event(event,{})
    print(name,event.name)
  c.subscribe_states(update)
  async def sync():
   nonlocal enabled,wait,watch
   while True:
    await change.wait();change.clear();await asyncio.sleep(.6)
    vals,on=parse(current[prefix+'times'])
    for k,v in zip(fields,vals):
     if abs(current[k]-v)>.01:c.number_command(keys[k],v)
    await asyncio.sleep(.8)
    if any(abs(current[k]-v)>.01 for k,v in zip(fields,vals)):raise RuntimeError('readback failed')
    wait=vals[0];enabled=on;watch=None
    print(name,'verified',vals,on,'mic',current.get('addon_listening'))
  tasks=[asyncio.create_task(sync()),asyncio.create_task(gone.wait())]
  done,_=await asyncio.wait(tasks,return_when=asyncio.FIRST_COMPLETED)
  for t in done:t.result()
 finally:await c.disconnect()
asyncio.run(run())
