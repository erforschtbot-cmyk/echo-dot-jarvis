import os
"""Shared Wyoming guard; run from show-tvguard with the Wyoming venv."""
import asyncio
import hmac
from pathlib import Path
import re
import ssl

from wyoming.asr import Transcribe, Transcript
from wyoming.audio import AudioStart, AudioChunk, AudioStop
from wyoming.event import async_read_event, async_write_event

BUDGET = 1.5
FORMAT = dict(rate=16000, width=2, channels=1)

# Preserve the original language rules.
def reject(text):
 s=' '.join(re.findall('[a-zäöüß]+',text.lower()))
 if re.match(r"^(ist|hat|war|kann|soll|darf|wird|sind|haben|geht|kommt) ",s):return False
 if len(s.split())<10 or '?' in text:return False
 if re.search(r'\b(jarvis|javis|hey|du|dir|dich|dein\w*|bitte|ich|mir|mein\w*|wir|uns|mal|kannst|könntest|wer|wie|wo\w*|warum|wann|was|welch\w*|wieso|wie\w*|ob|schalt\w*|mach\w*|stell\w*|licht|lampe|timer|weck\w*|erinner\w*|temperatur|sag\w*|erklär\w*|erzähl\w*|spiel\w*|öffne|starte|stop\w*|suche|prüfe|zeige?|gib|brauche|möchte|frage|problem|hilfe|an|aus)\b',s):return False
 return bool(re.search(r'^(?:(?:und|aber|also|dann|gestern|heute|da|damals|jetzt|ja|denn|deshalb|danach|später) )*(?:er|sie|es|das|der|die|ein|eine|man|im|in|am|ist er|ist sie|hat|hatte|war)\b',s) and re.search(r'\b(war|waren|hatte|hatten|wurde|wurden|hat|haben|ist|sind|sagte|ging|kam|gingen|konnte|musste|wollte|kommt|geht|gibt|berichtet|sagt|sieht|steht)\b',s))

def classify(text):
    protected=bool('?' in text or re.search(r'\b(jarvis|javis|hey|du|dir|dich|bitte|ich|mir|mein\w*|kannst|könntest|wer|wie|wo|warum|wann|was|welch\w*|wieso|schalt\w*|mach\w*|stell\w*|licht|lampe|timer|weck\w*|erinner\w*|temperatur|erklär\w*|erzähl\w*|spiel\w*|öffne|starte|stop\w*|suche|prüfe|zeige?|gib|brauche|möchte|frage|hilfe|sag|monitor|lautstärke|wetter)\b',text.lower()) or re.match(r'^(ist|hat|war|kann|soll|darf|wird|sind|haben|geht|kommt)\b',text.strip().lower()))
    return (b'X' if not protected and reject(text) else b'K', protected)


async def recognize(data):
    reader, writer = await asyncio.open_connection("127.0.0.1", 10302)
    try:
        for msg in (Transcribe(language="de"), AudioStart(**FORMAT),
                    AudioChunk(audio=data, **FORMAT), AudioStop()):
            await async_write_event(msg.event(), writer)
        event = await async_read_event(reader)
        if event is None or not Transcript.is_type(event.type):
            raise ValueError
        text = Transcript.from_event(event).text
        if not isinstance(text, str):
            raise ValueError
        return text
    finally:
        writer.close()


async def decide(data):
    deadline = asyncio.get_running_loop().time() + BUDGET
    try:
        async with asyncio.timeout_at(deadline):
            result = classify(await recognize(data))
            if asyncio.get_running_loop().time() < deadline:
                return result
    except Exception:
        pass
    return b'K', False


async def handle(reader, writer, secret):
    try:
        async with asyncio.timeout(8):
            if not hmac.compare_digest(await reader.readexactly(64), secret):
                return
        for _ in range(12):
            async with asyncio.timeout(8):
                data = await reader.readexactly(160000)
            answer, protected = await decide(data)
            writer.write(answer)
            await writer.drain()
            if protected:
                return
    except (OSError, EOFError, ValueError, RuntimeError):
        pass
    finally:
        writer.close()


async def serve(host, port):
    secret = Path("client.secret").read_bytes().strip()
    if len(secret) != 64:
        raise ValueError("Invalid key length")
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain("server.crt", "server.key")
    return await asyncio.start_server(
        lambda r, w: handle(r, w, secret), host, port,
        ssl=ctx, ssl_handshake_timeout=2, ssl_shutdown_timeout=1)


async def main():
    async with await serve(os.environ['GUARD_BIND'], 18447) as server:
        print("ready")
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
