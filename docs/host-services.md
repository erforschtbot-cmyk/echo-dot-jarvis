# Host-Dienste: Wyoming STT und TTS

Beide Dienste laufen auf demselben Host wie das OpenClaw-Gateway. Sie sind unabhängig von
Home Assistant. Unten stehen lauffähige systemd-User-Units; Pfade müssen angepasst werden.

## 1. Spracherkennung: Parakeet (sherpa-onnx)

Warum Parakeet: gemessen 1,0 s für 3,1 s deutsches Audio, deutlich schneller als Whisper
(6,5–10,7 s) bei guter Erkennung. Details in `measurements.md`.

Das Paket `wyoming-parakeet` (eigenes Python-Projekt) startet einen Wyoming-Server auf
Port 10302. Das Modell ist NVIDIA Parakeet TDT 0.6B v3 (INT8, sherpa-onnx) und unterstützt
mehrere europäische Sprachen inklusive Deutsch.

`~/.config/systemd/user/wyoming-parakeet.service`:

```ini
[Unit]
Description=Wyoming Parakeet STT
After=network-online.target

[Service]
Type=simple
ExecStart=/pfad/venv/bin/python /pfad/wyoming_parakeet.py --uri tcp://0.0.0.0:10302
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
```

```bash
systemctl --user daemon-reload
systemctl --user enable --now wyoming-parakeet.service
ss -lnt | grep 10302
```

### Alternative: Whisper (langsamer, aber überall verfügbar)

```ini
ExecStart=/pfad/venv/bin/wyoming-faster-whisper --uri tcp://0.0.0.0:10300 \
  --data-dir /pfad/models --download-dir /pfad/models \
  --model medium --language de --device cpu --compute-type int8 --beam-size 5
```

Für Geschwindigkeit: `--model small --beam-size 1` (ca. 4 s statt 6–11 s).

## 2. Sprachausgabe: Piper

```ini
[Unit]
Description=Wyoming Piper TTS (de_DE-kerstin-low)
After=network-online.target

[Service]
Type=simple
ExecStart=/pfad/venv/bin/wyoming-piper --uri tcp://0.0.0.0:10201 \
  --data-dir /pfad/piper-voices --download-dir /pfad/piper-voices \
  --voice de_DE-kerstin-low --noise-scale 0.667 --length-scale 1.0
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
```

Stimmen liegen als `de_DE-kerstin-low.onnx` und `.onnx.json` im Datenverzeichnis.

## 3. Funktionstest ohne Dot

### TTS

```bash
python3 - <<'PY'
import socket,json
s=socket.create_connection(('127.0.0.1',10201),timeout=10); f=s.makefile('rb')
s.sendall(json.dumps({'type':'synthesize','data':{'text':'Hallo, ich bin Jarvis.'}}).encode()+b'\n')
n=0
while True:
    h=json.loads(f.readline())
    if h.get('data_length'): f.read(h['data_length'])
    if h.get('payload_length'): n+=len(f.read(h['payload_length']))
    if h['type']=='audio-stop': break
print('TTS ok,',n,'Bytes')
PY
```

### STT

Erwartet eine 16-kHz-16-bit-Mono-PCM-Datei:

```bash
python3 - <<'PY'
import socket,json,pathlib
pcm=pathlib.Path('/tmp/test.pcm').read_bytes()
s=socket.create_connection(('127.0.0.1',10302),timeout=60); f=s.makefile('rb')
def send(t,d=None,payload=b''):
    h={'type':t}
    if d: h['data']=d
    if payload: h['payload_length']=len(payload)
    s.sendall(json.dumps(h).encode()+b'\n'+payload)
send('transcribe',{'language':'de'})
send('audio-start',{'rate':16000,'width':2,'channels':1})
for i in range(0,len(pcm),3200):
    send('audio-chunk',{'rate':16000,'width':2,'channels':1},pcm[i:i+3200])
send('audio-stop')
while True:
    h=json.loads(f.readline()); d=h.get('data',{})
    if h.get('data_length'): d.update(json.loads(f.read(h['data_length'])))
    if h.get('payload_length'): f.read(h['payload_length'])
    if h['type']=='transcript': print('STT:',d.get('text')); break
PY
```

## 4. Ports

| Dienst | Port | Zweck |
|---|---|---|
| Parakeet STT | 10302 | Dot-Spracherkennung |
| Piper TTS | 10201 | Dot-Sprachausgabe |
| Relay | 18791 | OpenAI-kompatibler Chat-Endpunkt für den Dot |
| Gateway | 18789 | OpenClaw (intern) |
