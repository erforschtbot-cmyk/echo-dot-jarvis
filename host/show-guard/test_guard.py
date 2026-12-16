import asyncio
import ssl
import time
from pathlib import Path
from unittest.mock import patch
import guard

PCM = bytes(160000)
TV = "Der kleine Hund ist gestern mit seinem Besitzer durch die Stadt gegangen."
COMMAND = "Schalte bitte das Licht ein."


async def main():
    key = Path("client.secret").read_bytes().strip()
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.load_verify_locations("server.crt")
    async with await guard.serve("127.0.0.1", 0) as server:
        port = server.sockets[0].getsockname()[1]

        async def client(barrier, expected, auth=key):
            r, w = await asyncio.open_connection("127.0.0.1", port, ssl=ctx)
            try:
                w.write(auth)
                if auth != key:
                    assert not await asyncio.wait_for(r.read(1), 2)
                    return
                for answer in expected:
                    await barrier.wait()
                    start = time.monotonic()
                    w.write(PCM)
                    assert await asyncio.wait_for(r.readexactly(1), 2) == bytes([answer])
                    print(round((time.monotonic()-start)*1000, 2), "ms")
            finally:
                w.close()

        await client(None, b"", bytes(64))
        completed = []
        real = guard.recognize

        async def checked(data):
            result = await real(data)
            assert result == ""
            completed.append(True)
            return result

        with patch.object(guard, "recognize", checked):
            barrier = asyncio.Barrier(2)
            await asyncio.gather(client(barrier, b"KKK"), client(barrier, b"KKK"))
            assert len(completed) == 6

        async def late(data):
            await asyncio.sleep(3)
            return TV

        with patch.object(guard, "recognize", late):
            await client(asyncio.Barrier(1), b"K")
        with patch.object(guard, "recognize", side_effect=[OSError(), TV, COMMAND]):
            await client(asyncio.Barrier(1), b"KXK")
        print("PASS")


asyncio.run(main())
