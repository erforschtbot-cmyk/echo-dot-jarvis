import asyncio,pathlib,aioesphomeapi as a
def client():
 import os
 key=pathlib.Path(os.environ['SHOW_KEY_FILE']).expanduser()
 return a.APIClient(os.environ['SHOW_HOST'],6053,None,noise_psk=key.read_text().strip())
async def main():
 c=client();await c.connect(login=True)
 e,_=await c.list_entities_services()
 keys={x.key:x.object_id for x in e if x.object_id.endswith('onset_signal') or x.object_id in ('addon_listening','max_listen_1','follow_up_1')}
 print(keys)
 c.subscribe_states(lambda x: print(keys[x.key],x.state) if x.key in keys else None)
 await asyncio.sleep(2);await c.disconnect()
if __name__=='__main__':asyncio.run(main())
