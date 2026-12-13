import time,asyncio
from probe import client,a
V=a.VoiceAssistantEventType
class Gate:
 def __init__(self):self.ready=False;self.start=None
 def update(self,state,now):
  if not self.ready:
   self.ready=True;return
  if state=='watch':
   self.start=now;return
  start,self.start=self.start,None
  if start is None:return
  age=now-start
  if state=='speech' and .20<age<5:return V.VOICE_ASSISTANT_STT_VAD_START
  if state=='quiet' and 4.65<age<5.35:return V.VOICE_ASSISTANT_RUN_END
async def run():
 c=client();gone=asyncio.Event()
 async def stop(*args,**kwargs):gone.set()
 await c.connect(login=True,on_stop=stop)
 try:
  entities,_=await c.list_entities_services()
  key,=[e.key for e in entities if e.object_id=='addon_jarvis_onset_signal']
  gate=Gate()
  def update(x):
   if x.key!=key:return
   event=gate.update(x.state,time.monotonic())
   print('onset',x.state,event.name if event is not None else '-',flush=True)
   if event is not None:c.send_voice_assistant_event(event,{})
  c.subscribe_states(update)
  await gone.wait()
 finally:await c.disconnect()
if __name__=='__main__':asyncio.run(run())
