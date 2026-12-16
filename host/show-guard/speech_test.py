import os
import asyncio,subprocess,time,sys,ssl,pathlib
import guard
from wyoming.tts import Synthesize
from wyoming.audio import AudioStart,AudioStop,AudioChunk
from wyoming.event import async_read_event,async_write_event
async def speak(t):
 r,w=await asyncio.open_connection('127.0.0.1',10201);await async_write_event(Synthesize(text=t).event(),w);pcm=bytearray()
 while True:
  e=await asyncio.wait_for(async_read_event(r),10);assert e
  if AudioChunk.is_type(e.type):
   x=AudioChunk.from_event(e);pcm.extend(x.audio);rate=x.rate
  if AudioStop.is_type(e.type):break
 w.close();return subprocess.check_output(['ffmpeg','-loglevel','error','-f','s16le','-ar',str(rate),'-i','pipe:0','-ar','16000','-f','s16le','pipe:1'],input=pcm)[:160000].ljust(160000,b'\0')
async def main():
 samples=[await speak(t) for t in ['Schalte bitte das Licht im Testzimmer ein.','Der kleine Hund ist gestern mit seinem Besitzer durch die Stadt gegangen.']];key=pathlib.Path('client.secret').read_bytes().strip();ctx=ssl.create_default_context(cafile='server.crt');ctx.check_hostname='live' in sys.argv
 async def test(n):
  r,w=await asyncio.open_connection(host,port,ssl=ctx);w.write(key);await barrier.wait();start=time.monotonic();w.write(samples[n]);reply=await asyncio.wait_for(r.readexactly(1),2);w.close();print('client',n,reply,round(time.monotonic()-start,3));assert reply==answers[n]
 answers=[]
 for n,s in enumerate(samples):
  t=await guard.recognize(s);assert t;ans=guard.classify(t);print('baseline',n,len(t),ans);answers.append(ans[0]);assert n or ans[0]==b'K'
 async with await guard.serve('127.0.0.1',0) as srv:
  host,port=(os.environ['GUARD_HOST'],18447) if 'live' in sys.argv else srv.sockets[0].getsockname();
  for _ in range(3):
   barrier=asyncio.Barrier(2);await asyncio.gather(test(0),test(1))
asyncio.run(main())
