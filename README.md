# Echo Dot 2 und Echo Show 5 → Jarvis (TECHO5, ohne Home Assistant)

Ziel: Echo Dot 2 oder Show 5 als **lokale Smart-Home-Sprachsteuerung nach dem
Alexa-Prinzip** – Weckwort, Geräte schalten, dimmen, Werte einstellen/abfragen und
Antworten hören. Die zentrale Geräteverwaltung läuft unter `http://127.0.0.1:8088/` am Host (im LAN nur bei geschützter Freigabe über `http://<HOST-IP>:8088/`).
Sie verbindet Sprechnamen und Gerätefähigkeiten mit Datenpunkten, unabhängig vom
Hersteller. Freie KI-Fragen kommen zusätzlich dazu.

Spracherkennung, Sprachausgabe und die Befehlsauflösung laufen lokal; das KI-Modell
kann extern laufen. Geräte selbst sind nur dann cloudfrei, wenn ihr Steuerweg lokal
ist. Amazon/Alexa und Home Assistant sind keine Pflicht; Home Assistant oder andere
Systeme können Gerätequellen sein. Der mitgelieferte Backend-Anschluss verwendet
ioBroker Simple API; ein direkter Anschluss anderer Systeme braucht einen Adapter.

> Dieses Repository dokumentiert einen real gebauten und getesteten Aufbau. Gerätespezifische
> Kennungen, Tokens und Schlüssel sind absichtlich **nicht** enthalten.

## Neu hier? Genau hier anfangen

**[Start hier: verbindliche Reihenfolge für eine KI ohne Vorwissen](docs/START-HERE.md)**

Voraussetzung: OpenClaw und ein Modell laufen. Erst Gerätequelle und Testgerät
klären, dann Gateway, Sprache und Gerätezuordnung ohne Flashen prüfen.
Erst danach den Echo einrichten und Sprache sowie reale Gerätewirkung abnehmen.
Die Dot-Schrittnummern unten sind Kapitel der Hardware-Referenz, kein zweiter
Ablauf. Bei Schritt 5 von START-HERE nur Kapitel 4–6 lesen, dann zurückkehren.
**[Pflichtliste für die Abnahme](docs/START-HERE.md#pflichtliste):** Alle zur vorhandenen Hardware gehörenden Funktionen einrichten und testen. Beim Show gehören Vollbildkarten alle fünf Minuten (60 Sekunden), Lesemodus, Touch, Geräteanzeigen und Erinnerungen dazu. Die Startseite führt jeweils zum
passenden Detailkapitel und nennt den Prüfpunkt vor dem nächsten Schritt.

Die folgenden Installationsabschnitte gelten **nur für Dot 2 / BISCUIT**.
Für **Show 5 Gen 1 / CHECKERS** ausschließlich die [Show-Anleitung](docs/echo-show-5.md)
verwenden. Andere Generationen sind hier kein abgenommener Installationsweg.

Weitere Referenzen: [Host-Dienste](docs/host-services.md), [Relay](relay/README.md),
[Geräteverwaltung](docs/smarthome-webui.md), [Show-Anzeige](docs/show-panel.md),
[KI-Übergabe](docs/ai-handoff.md), [Pflichtweg bei vorhandenen XiaoZhi-Geräten](docs/jarvis-complete-from-zero.md).

Dokumentationsprüfung: **2026-12-12**. [Befunde und Grenzen](docs/documentation-audit.md).

---

## Inhalt

1. [Was am Ende herauskommt](#1-was-am-ende-herauskommt)
2. [Voraussetzungen und woher alles kommt](#2-voraussetzungen-und-woher-alles-kommt)
3. [Begriffe](#3-begriffe)
4. [Schritt 1 – Gerät prüfen und entsperren](#4-schritt-1--gerät-prüfen-und-entsperren)
5. [Schritt 2 – Fire-OS-Basis in beide Slots](#5-schritt-2--fire-os-basis-in-beide-slots)
6. [Schritt 3 – TECHO5 installieren](#6-schritt-3--techo5-installieren)
7. [Schritt 4 – Sprachdienste auf dem Host](#7-schritt-4--sprachdienste-auf-dem-host)
8. [Schritt 5 – Relay zum OpenClaw-Gateway](#8-schritt-5--relay-zum-openclaw-gateway)
9. [Schritt 6 – Dot konfigurieren](#9-schritt-6--dot-konfigurieren)
10. [Schritt 7 – Prüfen (mit echten Messwerten)](#10-schritt-7--prüfen-mit-echten-messwerten)
11. [Rückwege und Wiederherstellung](#11-rückwege-und-wiederherstellung)
12. [Stolpersteine, die sicher auftreten](#12-stolpersteine-die-sicher-auftreten)
13. [Fork-Test Xiaozhi (Ergebnis)](#13-fork-test-xiaozhi-ergebnis)
14. [Das Gesamtsystem: Jarvis, Gateway und die Geräte](docs/ecosystem.md)
15. [Dateien in diesem Repo](#15-dateien-in-diesem-repo)

---

## 1. Was am Ende herauskommt

```
"Hey Jarvis"  (Wakeword auf dem Dot)
      │
      ▼
Echo Dot 2 ── gepuffertes PCM via Wyoming ──► Wyoming-STT auf dem Host (Parakeet, ~1 s)
                                                    │ Text
                                                    ▼
                                          Relay (Fast-Path oder Agent)
                                                    │
                          ┌─────────────────────────┴──────────────────────┐
                          ▼                                                ▼
             einfacher „… an/aus"-Befehl                        alles andere
             → lokaler Resolver                           → OpenClaw-Agent, ~3–4 s
                          └─────────────────────────┬──────────────────────┘
                                                    ▼
                                     Wyoming-TTS (Piper, de_DE-kerstin-low)
                                                    │ Audiodatei
                                                    ▼
                                             Dot-Lautsprecher
```

Gemessene Werte auf einem Echo Dot 2 (MT8163):

| Weg | Dauer bis Antwort |
|---|---|
| Lokaler Resolver im Relay (nur Teilstrecke) | **0,43–0,64 s** |
| Kurzantwort, gesamter direkter Pfad | Beispiele **~0,9–1,1 s** bis TTS bereit; plus Wiedergabestart |
| Freie Frage (Agent) | **3–4 s** |
| vor der Optimierung (Whisper medium) | 11,9 s |

Wichtig: Im hier konfigurierten **direkten Modus** puffert TECHO5 die Äußerung und
sendet sie nach Satzende als Wyoming-Audio-Chunks (kein gewöhnlicher Datei-Upload).
Das ist nicht der separate Realtime-Modus. Messgrenzen: [Messungen](docs/measurements.md).

---

## 2. Voraussetzungen und woher alles kommt

### Hardware

| Teil | Anforderung |
|---|---|
| Echo Dot | **2. Generation (2016)**, Modell `RS03QR`, Codename `biscuit` |
| Kabel | Micro-USB **mit Datenleitungen** (kein reines Ladekabel) |
| Netzteil | 9 V / 1,8 A; USB vom PC reicht zum Flashen |
| Host | Linux mit Python 3, `adb`, `fastboot`, `git`; 8 GB RAM empfohlen |

Generation prüfen: Modellnummer/FCC-ID auf dem Label, oder Stromversorgung – Micro-USB =
1./2. Gen, 15-V-Hohlstecker = 3. Gen, Kugelform = 4./5. Gen. Gegenprobe im Fastboot:
`fastboot getvar product` muss **`BISCUIT`** liefern.

### Software und Dateien (alle Quellen)

| Was | Woher |
|---|---|
| amonet-biscuit (Unlock, TWRP, `boot-root.zip`) | XDA-Thread: https://xdaforums.com/t/unlock-root-twrp-unbrick-amazon-echo-dot-2nd-gen-2016-biscuit.4761416/ (kostenloses Konto nötig). **Release-ZIP** nehmen, nicht das reine Git-Repo. |
| Fire OS 6.5.7.4 / NS6574 / Build 7623 | Datei `update-kindle-biscuit_puffin-NS6574_user_7623_0013121734532.bin`, im selben XDA-Thread verlinkt |
| TECHO5 Dot (Firmware + Installer) | https://github.com/HuskerMinion/techo5-dot – Release `dot-v1.0.91` |
| Deutsche TECHO5-Anleitung | https://github.com/chr-braun/techo5-dot-de |
| OpenClaw Gateway | lokale Installation, für diesen Relay HTTPS auf `127.0.0.1:18789`, OpenAI-kompatibler Endpunkt aktiviert |
| Wyoming-STT „Parakeet" | `sherpa-onnx` + Wyoming-Wrapper (siehe `docs/host-services.md`) |
| Wyoming-TTS „Piper" | `wyoming-piper`, Stimme `de_DE-kerstin-low.onnx` |

Der Unlock ist **nicht** Teil von TECHO5 und wird dort nicht mitgeliefert.

---

## 3. Begriffe

| Begriff | Bedeutung |
|---|---|
| **Fastboot** | Bootloader-Modus. Grünes Licht, Gerät heißt `BISCUIT`. |
| **TWRP** | Recovery-Umgebung. Weißes Licht, `adb devices` zeigt `recovery`. |
| **amonet** | Exploit, der den Bootloader entsperrt und TWRP installiert. |
| **Slot A/B** | Zwei Systemplätze. TECHO5 bootet abwechselnd; ein schlechter Slot fällt zurück. |
| **Wyoming** | Einfaches Protokoll für STT/TTS (JSON-Zeilen + Binäraudio). |
| **TECHO5** | Freie Firmware: Alpine Linux statt Fire OS, ESPHome-Sprachsatellit. |
| **Xiaozhi** | Anderes Sprachprotokoll (WebSocket-Stream) – der Dot kann es ab Werk **nicht**. |
| **Fast-Path** | Abkürzung im Relay: eindeutige An/Aus-Befehle ohne LLM. |

---

## 4. Schritt 1 – Gerät prüfen und entsperren

### 4.1 In den Fastboot-Modus

1. Micro-USB am PC einstecken, dabei **Action-Taste gedrückt halten**.
2. Licht wird **grün**.
3. Prüfen:

```bash
fastboot devices
fastboot getvar product          # muss BISCUIT sein
fastboot getvar unlock_status    # false = noch gesperrt
fastboot getvar lk_build_desc    # Bootloader-Build, z. B. a828f29-20210822_210511
```

`fastboot version` ist **nicht** die Fire-OS-Version. Leere Antworten bei `unlocked` oder
`version-bootloader` sind normal – nimm `unlock_status`.

### 4.2 Entsperren mit amonet

1. amonet-Release-ZIP entpacken.
2. Im Ordner `amonet/`: `./fastbrick.sh` (Linux/macOS) oder `fastbrick.bat` (Windows).
3. Skript findet das Gerät, fragt nach `YES`.
4. Es endet mit „Exploit most likely successful!" und bootet in **TWRP** (weißes Licht).

Prüfen:

```bash
adb devices          # G090... recovery
```

Zurück in TWRP später: USB abziehen, **Volume Up** halten, einstecken.

> **Nicht unterbrechen.** Das Gerät hängt nur an USB; ein Abbruch mitten im Flash kann es in
> den Preloader werfen. Der ist per amonet wieder erreichbar, aber es kostet Zeit.

---

## 5. Schritt 2 – Fire-OS-Basis in beide Slots

TECHO5 braucht **genau** diesen Build als Basis (Kernel- und WLAN-Treiber stammen daraus):

```
update-kindle-biscuit_puffin-NS6574_user_7623_0013121734532.bin
```

**Vor dem folgenden Wipe:** In TWRP ein vollständiges Backup der relevanten
System-/Boot-/Nutzerdaten erstellen, auf den Host außerhalb des Repos exportieren
und Prüfsummen prüfen. Backupumfang und Rückweg klären; bei fehlender Sicherung
stoppen. Das spätere Installer-Backup kommt für bereits gelöschte Nutzerdaten zu spät.
Andere USB-Geräte trennen oder adb/fastboot eindeutig mit `-s <SERIAL>` adressieren.
Wipe/Flash nur nach ausdrücklicher Freigabe.

In TWRP:

```bash
adb shell twrp wipe cache
adb shell twrp wipe data
adb push update-kindle-biscuit_puffin-NS6574_user_7623_0013121734532.bin /sdcard/update.zip
adb shell twrp install /sdcard/update.zip     # flasht in den inaktiven Slot
adb reboot recovery
adb shell twrp install /sdcard/update.zip     # jetzt den anderen Slot
```

Kontrolle (read-only mounten, nicht raten):

```bash
adb shell 'for s in a b; do mkdir -p /tmp/v$s; \
  mount -t ext4 -o ro /dev/block/platform/bootdevice/by-name/system_$s /tmp/v$s; \
  echo SLOT_$s; grep -E "^ro.build.version.name=" /tmp/v$s/system/build.prop; \
  umount /tmp/v$s; done'
```

Erwartet: **Fire OS 6.5.7.4 (NS6574/7623)** in beiden Slots.

Warnung „no selinux policy bundled" im Installationslog = falscher Build. Abbrechen.

---

## 6. Schritt 3 – TECHO5 installieren

```bash
git clone https://github.com/HuskerMinion/techo5-dot
cd techo5-dot
python3 tools/install-dot.py --release dot-v1.0.91 --dry-run     # prüft, sichert, lädt, baut – schreibt nichts
python3 tools/install-dot.py --release dot-v1.0.91
```

Sinnvolle Optionen:

```
--serial <adb-serial> --name "Jarvis Dot"
--wifi "<SSID>" --wifi-passphrase-file <datei>
--ssh-key ~/.ssh/id_ed25519.pub
--wake-words hey_jarvis,alexa
--release dot-v1.0.91
--backups <verzeichnis> --work <verzeichnis>
```

Was der Installer tut:

1. Sichert alle bootkritischen Partitionen nach `backups/<serial>/` (mit md5-Prüfung).
2. Lädt das signierte Release; das Manifest wird nur akzeptiert, wenn die Signatur stimmt.
3. Baut aus **deinem** Recovery-Backup ein Boot-Image (kein Amazon-Binary wird geladen).
4. Schreibt Image und Rootfs in Slot A.
5. Setzt Name, ESPHome-Key, WLAN und SSH-Key.
6. Rebootet und wartet auf „healthy".

Erwartete Logzeilen am Ende:

```
slot a, techo5-dot v1.0.91 (...), address 192.168.x.y, echod running
Done: <serial> is running TECHO5 Linux, healthy, and Home Assistant's API port answers ...
```

**Wichtig:** `--dry-run` zuerst. Es zeigt Backup, Release-Prüfung und Boot-Image-Größe, ohne
das Gerät zu verändern.

---

## 7. Schritt 4 – Sprachdienste auf dem Host

Der Dot braucht zwei Wyoming-Server. Beide laufen auf demselben Host wie das Gateway.

### 7.1 Spracherkennung (STT)

Empfohlen: **Parakeet** (sherpa-onnx, INT8). Messwerte für 3,1 s deutsches Audio:

| Engine | Dauer |
|---|---|
| Whisper medium | 6,5–10,7 s |
| Whisper small, Beam 1 | ~4 s |
| Canary | 2,2 s |
| **Parakeet** | **1,0 s** |

Beispiel-Unit (Pfade anpassen): siehe `docs/host-services.md`.

Prüfen:

```bash
ss -lnt | grep 10302
```

### 7.2 Sprachausgabe (TTS)

`wyoming-piper` mit der Stimme, die auch die anderen Geräte nutzen:

```bash
wyoming-piper --uri tcp://0.0.0.0:10201 \
  --data-dir /pfad/piper-voices --download-dir /pfad/piper-voices \
  --voice de_DE-kerstin-low --noise-scale 0.667 --length-scale 1.0
```

Die Stimme muss als `.onnx` + `.onnx.json` im Verzeichnis liegen.

### 7.3 Kurztest ohne Dot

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

---

## 8. Schritt 5 – Relay zum OpenClaw-Gateway

Warum ein Relay? Das Gateway spricht OpenAI-Chat, aber der Dot braucht einen festen,
abgesicherten Endpunkt; außerdem soll das **Owner-Token** niemals auf dem Gerät liegen.

Der Relay (`relay/server.py`):

* lauscht auf einem privaten Interface, z. B. `192.168.1.10:18791`
* akzeptiert **nur** `POST /v1/chat/completions`
* prüft Client-IP **und** ein eigenes Geräte-Token
* holt das Gateway-Token serverseitig aus der OpenClaw-Konfiguration
* setzt Modell und Session fest (`openclaw/voice`, `user=techo5-household`)
* **Fast-Path:** nach Wecker- und Erinnerungsprüfung gehen übrige Sätze an den lokalen Resolver `alexa-direct/smarthome_cli.py`
  – denselben, den die XiaoZhi-Geräte nutzen. Er schreibt die Geräte-Datenpunkte direkt
  (kein Agent; der Adapter kann einen Cloud-Weg benötigen) und liefert den gesprochenen Bestätigungstext.
  Nicht auflösbare Sätze gehen an `/v1/chat/completions`.
* Sonderregeln gehören in den Resolver, nicht in ein Frontend. Bei IR-/Cloud-
  Geräten kann ein Adapterbefehl statt eines direkten Zustandsschreibens nötig sein.
  HTTP 200 beweist weder einen gesendeten IR-Befehl noch die physische Wirkung.
* begrenzt Agenten-Turns auf einen gleichzeitig; der Fast-Path liegt außerhalb dieser Sperre

### 8.1 Konfiguration

`~/.config/echo-dot-jarvis/proxy.json` (Rechte 0600):

```json
{
  "bind": "192.168.1.10",
  "port": 18791,
  "allowed_ips": ["192.168.1.50"],
  "device_token": "<langes-zufallstoken>"
}
```

`allowed_ips` ist die Dot-IP. Bei DHCP: Adresse im Router festnageln oder hier nachziehen.

### 8.2 Starten

```bash
python3 relay/server.py
```

Als Dienst: `relay/echo-dot-jarvis-proxy.service` nach `~/.config/systemd/user/` kopieren,
`systemctl --user enable --now echo-dot-jarvis-proxy.service`.

### 8.3 Sicherheitsregeln

* Nur im privaten LAN oder Tailnet betreiben, **nie** ins Internet.
* Geräte-Token ≠ Gateway-Token. Das Gateway-Token bleibt auf dem Host.
* Keine Sprachinhalte loggen; nur Status und Dauer.
* Der Fast-Path führt **nur** eindeutige An/Aus-Sätze aus. Fragen, Konjunktionen
  („… und …"), Kommas oder Fragezeichen fallen bewusst an den Agenten.

---

## 9. Schritt 6 – Dot konfigurieren

Die Einstellungen liegen in `/data/misc/echolocal/state.json` **auf dem Dot**. Der Daemon
überschreibt die Datei – deshalb **nur mit Hold** ändern:

```bash
ssh root@<dot-ip>
touch /run/techo5/hold
killall echod
cp -a /data/misc/echolocal/state.json /data/misc/echolocal/state.json.bak
# ... Datei bearbeiten ...
rm -f /run/techo5/hold          # init startet den Daemon neu
```

Relevante Felder (nur Beispiel/gezielter Merge, niemals die ganze Gerätedatei ersetzen):

```json
{
  "brain": {
    "mode": "direct",
    "stt": "192.168.1.10:10302",
    "tts": "192.168.1.10:10201",
    "voice": "de_DE-kerstin-low",
    "language": "de",
    "llm": "http://192.168.1.10:18791/v1",
    "model": "openclaw/voice",
    "key": "<geraete-token>",
    "prompt": "Du bist Jarvis. Antworte kurz und auf Deutsch."
  },
  "wake": {
    "words": [
      { "id": "hey_jarvis", "threshold": 0.85, "tone": "chirp",
        "effect": "Twinkle", "delivery": "whole", "follow_up": 3, "follow_ups": 0,
        "buffer": 650, "max_listen": 15, "max_think": 90 }
    ]
  },
  "speaker": { "volume": 20 }
}
```

| Feld | Bedeutung |
|---|---|
| `mode: direct` | Sprache ohne Home Assistant |
| `stt` / `tts` | `host:port` der Wyoming-Server |
| `key` | Geräte-Token des Relays (nicht das Gateway-Token) |
| `threshold` | Wake-Empfindlichkeit, **0,85 = Standard**; höher = strenger |
| `tone` / `effect` | Rückmeldung: Chirp + Twinkle ist deutlich hörbar/sichtbar |
| `volume` | 0–30; über ~22 beginnt es bei kurzen Antworten zu clipping |

**Bevorzugt: Setup-Seite statt direktem Dateieingriff.** Beim Dot Action kurz halten,
bis der Ton kommt, sofort loslassen (langes Halten kann Bluetooth-Pairing aktivieren).
`http://<dot-ip>:8181/setup` öffnen, um Zugang bitten, am Dot kurz bestätigen.
Dort sind auch die `brain`-Felder einstellbar. „Nur per Datei“ war eine falsche
Einschränkung. Nach dem Speichern Werte zurücklesen und Seite wieder sperren.
Details der Session-Freigabe und Show-Unterschiede: [Show-Anleitung](docs/echo-show-5.md).

---

## 10. Schritt 7 – Prüfen (mit echten Messwerten)

### 10.1 Erreichbarkeit

```bash
ping -c2 <dot-ip>
nc -z <dot-ip> 6053 && echo API-ok
ssh root@<dot-ip> 'slotctl status'
```

Erwartet: `slot a: good — techo5-dot v1.0.91`, `active: a`.

### 10.2 Log des Dots

```bash
ssh root@<dot-ip> 'tail -n 30 /data/techo5-linux/echod.log'
```

Gesunde Zeilen:

```
wake words listening active=[hey_jarvis]
listening addr=[::]:6053 name=jarvis-dot
```

### 10.3 Ein echter Turn

Sprechen: eine harmlose Frage, z. B. „Hey Jarvis, wie spät ist es?"
Im Log die entsprechenden Stufen prüfen (Zeitwerte sind historische Beispiele):

```
heard slot=1 text="<erkannter Testsatz>"
direct turn answered heard_ms=412 thought_ms=493 spoken_ms=559
reply played via=whole ... underruns=0 clipped=0
turn ended was=replying slot=1 why=spoken
```

`heard_ms`, `thought_ms` und `spoken_ms` sind **kumulative** Zeitmarken.
Chat/Resolver-Dauer = `thought_ms - heard_ms`; TTS-Dauer = `spoken_ms - thought_ms`.
`spoken_ms` wird vor der Wiedergabe geloggt, nicht nach der letzten gesprochenen Silbe.

### 10.4 Relay-Log

```
fast home command accepted
voice request status=200 duration=2.5s
```

---

## 11. Rückwege und Wiederherstellung

Es gibt vier unabhängige Wege zurück:

1. **Slot-Rollback** (sofort, ohne PC):
   ```bash
   slotctl rollback     # aktuellen Slot als schlecht markieren, anderen booten
   slotctl switch a     # gezielt Slot A beim nächsten Start
   ```
2. **Neuinstallation** mit dem Installer (Gerät in TWRP oder laufend):
   ```bash
   python3 tools/install-dot.py --serial <serial> --release dot-v1.0.91
   ```
3. **Partitionsbackups** aus `backups/<serial>/` (Installer) bzw. das vollständige
   eMMC-Backup, das vor dem ersten Flash gezogen wurde.
4. **Fire OS zurück**: Anleitung „Going back to TWRP or Fire OS" im TECHO5-Repo; der
   Bootloader bleibt offen.

Vor jedem Eingriff gilt: Backup **mit Prüfsumme** anlegen und verifizieren, nicht nur kopieren.

---

## 12. Stolpersteine, die sicher auftreten

| Symptom | Ursache | Lösung |
|---|---|---|
| `scp` bricht ab: `sftp-server: not found` | Dropbear ohne SFTP | `ssh root@dot 'cat > /pfad' < datei` |
| `No space left on device` beim Kopieren | `/tmp` ist 32-MB-tmpfs | nach `/data` schreiben |
| SSH: `Permission denied (publickey)` nach eigenem Rootfs | Dateien als uid 1000 gepackt → `/root` gehört 1000, Dropbear verweigert | Eigentümer nur im entpackten Build-Baum korrigieren, niemals pauschal auf dem Host `/` chownen |
| Xiaozhi verbindet nicht | Host ohne Schema → Client nimmt HTTPS | `http://host:port` eintragen |
| Roter Blink nach dem Wakeword | zweites Wakeword während eines offenen Turns, oder Server schließt mit `silence_after_wake` | nur einmal wecken, Satz direkt sprechen |
| Stimme klingt verzerrt | Lautstärke 30/30, Pegel am Anschlag (`peak=32767`) | 18–20 einstellen |
| Wakeword reagiert schlecht | Schwelle zu hoch | 0,85 beibehalten; erst Logs/Position prüfen, nicht ungefragt senken |
| Er reagiert, antwortet aber nach Sekunden | Frage statt Kurzbefehl → Agent | erwartetes Verhalten; Fast-Path gilt nur für `… an/aus` |
| Nach Stromausfall im Rescue | fünf schlechte Boots | `techo5-retry` auf der USB-Konsole |

---

## 13. Fork-Test Xiaozhi (Ergebnis)

`asmsaifs/techo5` v1.7.11 (Fork des **Echo-Show-5**-Projekts) enthält:

* einen Xiaozhi-Client (WebSocket-Stream),
* „Assistant on wake word" (jedes Wakeword ein anderer Assistent),
* im Release einen **Dot-Daemon** `echod-arm-dot`.

Getestet wurde der Daemon in **Slot B** eines Dot 2:

| Prüfung | Ergebnis |
|---|---|
| Startet auf Dot-Hardware | ja |
| Xiaozhi verbindet zu `ws://<host>:8765` | ja |
| Ein vollständiger Turn | ja (Transkript + Antwort) |
| Zuverlässiges Turn-Taking | **nein** (leere Erkennung, vorzeitiges Ende, roter Blink) |
| Update-Kanal | **nein** (Manifest-Signatur passt nicht) |

Laut Projektdoku wurde das Feature auf dem **Echo Show** entwickelt und getestet, nicht auf
dem Dot. Der Dot-Build entsteht nur, weil beide denselben Quellcode nutzen.

**Fazit:** Für den Dot ist der Fork kein produktionsreifer Weg. Zurückgerollt auf das
offizielle TECHO5; Slot B bleibt als Experiment inaktiv.

---

## 15. Dateien in diesem Repo

| Datei | Inhalt |
|---|---|
| `README.md` | diese Anleitung |
| `relay/server.py` | Dot-Relay mit Fast-Path (keine Secrets, Token werden zur Laufzeit gelesen) |
| `relay/echo-dot-jarvis-proxy.service` | systemd-User-Unit |
| `config/proxy.example.json` | Beispiel für die Relay-Konfiguration |
| `config/state.example.json` | partielles Dot-Beispiel, Nachhören 3/0; kein Komplett-Backup |
| `docs/host-services.md` | Wyoming-STT/TTS als systemd-Units, Testbefehle |
| `docs/measurements.md` | Messaufbau und alle Zahlen |
| `docs/echo-show-5.md` | vollständiger CHECKERS-Installations- und Abnahmeweg |
| `docs/ai-handoff.md` | Einstieg und Grenzen für eine KI ohne Chatkontext |
| `docs/jarvis-complete-from-zero.md` | Echos + XiaoZhi + OpenClaw von leerem Host/Gerät |
| `docs/smarthome-webui.md` | Geräteverwaltung `:8088`, Echo-IDs, Räume und Gruppen |
| `docs/show-panel.md` | **aktueller** Vollbild-Weg: Thin-Client-Add-on, Canvas, 5-Minuten-Takt, Textseite |
| `host/show-panel/mix.py` | Quellen, Rendern und Zeit-Badge für den Bildzyklus |
| `host/show-panel/image_cycle.py` | Host-Dienst: 5-Minuten-Takt, Bild-Upload, Szene, Textseite |
| `host/show-panel/keepalive.py` | ESPHome-Verbindung gegen falschen „kein HA“-Hinweis |
| `host/show-panel/device_show.py` | fullscreen Gerätebedienfeld nach einem Schaltbefehl |
| `host/show-panel/echo-show-device.service` | systemd-User-Unit für das Gerätebedienfeld |
| `host/show-panel/smarthome-hook.md` | Hook im bestehenden `smarthome_cli.py` |
| `host/show-panel/addon/` | Go-Quellcode und Manifest des nativen Show-Add-ons |
| `host/show-panel/echo-show-image-cycle.service` | systemd-User-Unit für den Bildzyklus |
| `host/show-panel/echo-show-link-keepalive.service` | systemd-User-Unit für den Keepalive |
| `docs/show-mix.md` | älterer `notify_picture`/Browser-Weg, nur noch als Vergleich |
| `scripts/install-smarthome-panel.sh` | Echo-only-Installation des gepinnten Resolvers und Panels |
| `host/wyoming_parakeet.py` | verwendeter STT-Wrapper, ohne Transkripttext im Standardlog |
| `docs/ecosystem.md` | **Gesamtbild**: Gateway, Jarvis-Bridge, XiaoZhi-Geräte, Dot, Ports, Konfigurationsorte |

---

## Lizenz und Herkunft

Diese Dokumentation beschreibt einen privaten Aufbau. TECHO5, amonet und die Wyoming-Server
sind eigene Projekte ihrer Autoren; Lizenzen und Bedingungen dort beachten. Firmware-/Modell-Binaries und persönliche Backups werden hier nicht mitgeliefert.
Die verlinkten Upstream-Downloadquellen und deren Lizenz-/Sicherheitshinweise beachten.
