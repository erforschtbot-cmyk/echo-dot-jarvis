import asyncio,sys,os
# Use the installed Dot receiver unchanged. Retry only connection failures.
async def wait(host,port):
 delay=4
 while True:
  try:
   _,writer=await asyncio.wait_for(asyncio.open_connection(host,port),4)
   writer.close();await writer.wait_closed();return
  except (OSError,asyncio.TimeoutError):
   if delay==4:print('Dot offline; waiting with capped backoff',flush=True)
   await asyncio.sleep(delay);delay=min(60,delay*2)
if __name__=='__main__':
 asyncio.run(wait(sys.argv[1],6053))
 os.execv(sys.executable,[sys.executable,"-Bu","receiver.py","dot"])
