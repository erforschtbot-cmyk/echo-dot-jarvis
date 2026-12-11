#!/usr/bin/env python3
"""Hold one ESPHome API connection to the Show.

TECHO5 shows "KEIN HOME ASSISTANT" when an ESPHome API client it has seen
disconnects. The image service connects only every few minutes; this small
service keeps one connection open so that status pill stays quiet.
"""
import asyncio, os, pathlib
import aioesphomeapi

SHOW = os.environ.get("ECHO_SHOW_IP", "")
KEY = pathlib.Path(os.environ.get("ECHO_SHOW_KEY", ""))

async def main():
    if not SHOW or not os.environ.get("ECHO_SHOW_KEY"):
        raise SystemExit("ECHO_SHOW_IP und ECHO_SHOW_KEY müssen gesetzt sein")
    while True:
        try:
            cli = aioesphomeapi.APIClient(SHOW, 6053, None, noise_psk=KEY.read_text().strip())
            await cli.connect(login=True)
            print("connected", flush=True)
            while True:
                await asyncio.sleep(30)
                # A cheap request keeps the link honest; it raises if it dropped.
                await cli.list_entities_services()
        except Exception as e:
            print("reconnect:", e, flush=True)
            await asyncio.sleep(5)
        finally:
            try:
                await cli.disconnect()
            except Exception:
                pass

asyncio.run(main())
