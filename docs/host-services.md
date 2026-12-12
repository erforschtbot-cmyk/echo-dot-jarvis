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
ExecStart=/pfad/venv/bin/python /pfad/wyoming_parakeet.py --uri tcp://0.0.0.0:10302 --model-dir /pfad/parakeet-modell --num-threads 4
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

## 5. Tatsächlicher Neuaufbau (nicht nur Beispiel-Units)

### Parakeet: Wrapper, Python-Pakete und Modell

Der früher nur erwähnte eigene Wrapper liegt jetzt unter
[`host/wyoming_parakeet.py`](../host/wyoming_parakeet.py). Er wurde aus dem verwendeten
Host-Aufbau übernommen; für die Veröffentlichung wurde nur die INFO-Ausgabe des
Transkripttexts durch dessen Zeichenanzahl ersetzt. Der laufende Host wurde dabei
**nicht geändert**. Er wartet auf `audio-stop`; keine laufenden Teiltranskripte.

Die gepinnten Paketversionen wurden aus der bestehenden venv ausgelesen. Für eine
andere Python-Version/Architektur vorher Wheel-Verfügbarkeit prüfen; ein frischer
Komplettaufbau wurde bei dieser Dokumentationspflege nicht neu installiert.

```bash
# Im Checkout dieses Repos:
python3 -m venv .venv-stt
.venv-stt/bin/python -m pip install -r host/requirements-parakeet.txt
.venv-stt/bin/python host/wyoming_parakeet.py --help
```

Geprüfte Modellquelle (INT8-Dateien):
https://huggingface.co/csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8

Zum Dokumentationszeitpunkt aufgelöster Revision-Pin:
`ed5d745623472f97cfc2e6c2916ee248798fc5a8`.
Lizenz/Attribution der Modellkarte und NVIDIA-Quelle beachten; wir verteilen keine
Gewichte. Etwa 670 MB für die vier Dateien, plus Arbeitsspeicher/venv.

```bash
MODEL_DIR="$HOME/.local/share/jarvis-parakeet-v3"
mkdir -p "$MODEL_DIR"
BASE='https://huggingface.co/csukuangfj/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8/resolve/ed5d745623472f97cfc2e6c2916ee248798fc5a8'
for file in encoder.int8.onnx decoder.int8.onnx joiner.int8.onnx tokens.txt; do
  curl --fail --location "$BASE/$file" --output "$MODEL_DIR/$file.part" || exit 1
  mv "$MODEL_DIR/$file.part" "$MODEL_DIR/$file"
done
# Für spätere Integritätskontrolle eigene Download-Prüfsummen festhalten:
(cd "$MODEL_DIR" && sha256sum encoder.int8.onnx decoder.int8.onnx joiner.int8.onnx tokens.txt > SHA256SUMS)
.venv-stt/bin/python host/wyoming_parakeet.py \
  --uri tcp://0.0.0.0:10302 --model-dir "$MODEL_DIR" --num-threads 4
```

Erwartet: Modell geladen, `Bereit auf tcp://0.0.0.0:10302`. Das ist erst ein
Startnachweis; danach mit einer deutschen Testaufnahme transkribieren.
Der zusätzliche Parameter `--vad-model /pfad/silero_vad.onnx` aktiviert ein zusätzliches
Silero-Gate. Das Modell ist nicht im Repo; im historischen Host aktiv, im Minimal-
Nachbau weggelassen. Quelle/Kompatibilität vorher bei sherpa-onnx prüfen:
https://k2-fsa.github.io/sherpa/onnx/vad/index.html

**Korrektur der Beispiel-Unit oben:** Der Wrapper verlangt `--model-dir`. Für den
neuen Checkout z. B. (Pfad anpassen):

```ini
ExecStart=%h/echo-dot-jarvis/.venv-stt/bin/python %h/echo-dot-jarvis/host/wyoming_parakeet.py --uri tcp://0.0.0.0:10302 --model-dir %h/.local/share/jarvis-parakeet-v3 --num-threads 4
```

Diesen Start erst nach dem erfolgreichen Vordergrundtest in eine Unit übernehmen.
Port nicht doppelt belegen. Bestehende Wyoming-Dienste anderer Geräte nicht ersetzen.
Der kleine Wrapper hat keine Authentifizierung und keine robuste Mehrbenutzer-
Ressourcenbegrenzung: nur vertrauenswürdiges LAN, konkurrierende Geräte separat testen.

### Piper von null

Verwendete Version: `wyoming-piper==2.2.2`. Upstream:
https://github.com/rhasspy/wyoming-piper

```bash
python3 -m venv .venv-tts
.venv-tts/bin/python -m pip install 'wyoming-piper==2.2.2'
mkdir -p "$HOME/.local/share/piper-voices"
.venv-tts/bin/wyoming-piper --uri tcp://0.0.0.0:10201 \
  --data-dir "$HOME/.local/share/piper-voices" \
  --download-dir "$HOME/.local/share/piper-voices" \
  --voice de_DE-kerstin-low --noise-scale 0.667 --length-scale 1.0
```

Der Downloader benötigt beim ersten Lauf Internet. Wenn die automatische
Bereitstellung scheitert, beide Dateien (`.onnx` und `.onnx.json`) aus dem
Stimmenverzeichnis beziehen, dessen Modellkarte/Lizenz beachten:
https://huggingface.co/rhasspy/piper-voices/tree/main/de/de_DE/kerstin/low
Danach TTS-Test oben; erst anschließend die Unit mit dem tatsächlichen venv-Pfad.

### Testaufnahme für den STT-Test erzeugen

Mit Einwilligung eine kurze harmlose WAV aufnehmen, z. B. „Wie spät ist es?“;
nicht automatisch ein dauerhaftes Mikrofon-Recording starten. Vorhandene WAV
für den obigen Test konvertieren (ffmpeg erforderlich):

```bash
ffmpeg -i meine-testaufnahme.wav -ar 16000 -ac 1 -f s16le /tmp/test.pcm
```

Das Transkript sollte zum gesprochenen Satz passen. Ein offener Port ist kein
Erkennungsnachweis. Aufnahme/Transkript nicht veröffentlichen; nach dem Test gemäß
der eigenen Aufbewahrungsregeln entfernen. STT, TTS und Relay laufen auf dem Host,
nicht auf Dot oder Show. Kein HA erforderlich.
