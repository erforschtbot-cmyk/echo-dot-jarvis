# Das Gesamtsystem: Jarvis, Gateway und die Sprachgeräte

Dieses Dokument erklärt alle Teile, die zusammenspielen – nicht nur den Echo Dot. Wer das
Repo zum ersten Mal liest, soll danach wissen, welcher Dienst welche Aufgabe hat, wo er
läuft und wie die Geräte ihn erreichen.

## Überblick

```
                        ┌──────────────────────────────────────────────┐
                        │              Host (Linux-PC)                 │
                        │                                              │
  XiaoZhi-Boards ──────►│  jarvis-realtime-bridge  :8765 / OTA :8766  │
  (ESP32, Streaming)    │      │  (WebSocket, Opus, VAD)              │
                        │      │                                       │
                        │      ├─ lokale STT  (Wyoming, z. B. :10303)  │
                        │      ├─ lokale TTS  (Piper, satzweise)       │
                        │      └─ OpenClaw-Agent (Consult)             │
                        │                                              │
  Echo Dot/Show ────────────►│  echo-dot relay  :18791                      │
  (TECHO5, direkt)       │      ├─ Fast-Path → Smart-Home-Tool          │
                        │      └─ sonst → OpenClaw-Agent               │
                        │                     │                        │
                        │                     ▼                        │
                        │        OpenClaw Gateway :18789               │
                        │        (Agent, Tools, Sessions, Modelle)     │
                        └──────────────────────────────────────────────┘
```

Beide Wege können denselben Agenten nutzen. Transport und Turn-Steuerung unterscheiden
sich: XiaoZhi streamt Audio zur Bridge; Dot und Show puffern im konfigurierten direkten
TECHO5-Modus und senden anschließend PCM-Chunks über Wyoming. Keine normale Datei-Upload-API.

## Die Teile im Einzelnen

### 1. OpenClaw Gateway

* läuft auf dem Host als Dienst, in diesem Relay-Aufbau HTTPS/WSS auf Port **18789**
* führt Agenten-Turns aus: Modellaufruf, Werkzeuge, Sitzungen, Berechtigungen
* stellt zwei relevante HTTP-Schnittstellen bereit:
  * `POST /v1/chat/completions` – OpenAI-kompatibel, für Sprach-Backends
  * `POST /tools/invoke` – ein einzelnes Werkzeug direkt, ohne Agent (Fast-Path)
* Auth: Bearer-Token aus der Gateway-Konfiguration. Dieses Token ist **Owner-Zugriff** und
  gehört niemals auf ein Gerät.

Wichtig für Sprachgeräte: `POST /hooks/agent` mit `waitForCompletion` liefert nur einen
Status, **nicht** den Antworttext – als synchrones Sprach-Backend unbrauchbar. Deshalb der
Weg über `/v1/chat/completions`.

### 2. Jarvis-Bridge (für die XiaoZhi-Geräte)

Ein eigener kleiner Server auf dem Host:

* **Port 8765**: WebSocket für die Geräte (XiaoZhi-Protokoll: `hello`, `listen`, Binär-Opus)
* **Port 8766**: OTA-Endpunkt `POST /xiaozhi/ota/`; antwortet mit der WebSocket-URL und der
  Serverzeit
* nimmt Opus-Streams (16 kHz uplink, 24 kHz downlink, 60-ms-Frames) entgegen
* macht lokale Spracherkennung (Wyoming) und lokale Sprachausgabe (Piper, satzweise)
* hält pro Gerät eine Sitzung und eine dauerhafte Agent-Session
* startet den Agenten nur für Fragen, die wirklich einen brauchen

Die Geräte verbinden sich beim Boot und bleiben verbunden; ein Turn beginnt mit dem Wakeword.
Die Bridge erkennt das Satzende selbst (VAD) und schickt erst dann den Text weiter.

### 3. Die XiaoZhi-Geräte („die anderen")

ESP32-Boards mit XiaoZhi-Firmware (z. B. Waveshare ESP32-S3). Eigenschaften:

* Wakeword auf dem Gerät
* kontinuierlicher Audio-Stream zum Host (kein Datei-Upload)
* Konfiguration über die Bridge bzw. das Gerät selbst (Server-URL, Token)
* Audio-Transport im Stream; ob STT Teilresultate liefert, hängt vom Server ab
  (Streaming-Transport allein macht einen Offline-Erkenner nicht zum Streaming-STT)

Sie brauchen **keine** Änderung, wenn ein Echo Dot ergänzt wird: der Dot nutzt einen anderen
Port und einen anderen Weg.

### 4. Echo Dot 2 und Echo Show 5 (dieses Projekt)

* TECHO5-Firmware, ESPHome-Sprachsatellit, **kein** XiaoZhi-Client
* Wakeword auf dem Gerät
* puffert den Satz und schickt PCM-Chunks nach Satzende an Wyoming-STT
* schickt den erkannten Text an das Relay (`:18791`), das wie ein OpenAI-Server aussieht
* spielt die Antwort als Datei über Wyoming-TTS ab

Der Dot kann die Bridge **nicht** direkt benutzen: die spricht XiaoZhi-WebSocket, der Dot
spricht ESPHome/Wyoming. Ein Fork mit XiaoZhi-Client existiert, ist aber auf dem Echo Show
entwickelt und auf dem Dot nicht zuverlässig (siehe Abschnitt „Fork-Test" im Haupt-README).

## Ports und Zuständigkeiten

| Port | Dienst | Wer spricht damit |
|---|---|---|
| 18789 | OpenClaw Gateway | Relay, Bridge (intern), Steuerung |
| 8765 | Jarvis-Bridge WebSocket | XiaoZhi-Geräte |
| 8766 | Jarvis-Bridge OTA | XiaoZhi-Geräte (Server-Discovery) |
| 18791 | Echo-Relay | Dot und Show |
| 10302 | Wyoming STT (Parakeet) | Dot und Show |
| 10201 | Wyoming TTS (Piper, kerstin) | Dot und Show |
| 6053 | ESPHome-API des Dots | Steuerung/Diagnose (verschlüsselt) |
| 22 | SSH am jeweiligen Echo, wenn mit Public Key eingerichtet | Administration |
| 8181 | Setup-Webseite am jeweiligen Echo | Browser mit physischer Freigabe |

## Wo was konfiguriert wird

| Was | Wo | Geheim? |
|---|---|---|
| Gateway-Token, Modelle, Agenten | `~/.openclaw/openclaw.json` (+ Secret-Store) | ja |
| Relay-Adresse, Geräte-Token | `~/.config/echo-dot-jarvis/proxy.json` | ja |
| Bridge-Parameter (Modell, Stimmen, Ports) | systemd-Unit der Bridge | teils |
| Show-Spracheinstellungen | `/data/misc/techo5/state.json` auf dem Show | Geräte-Token |
| Dot-Spracheinstellungen | `/data/misc/echolocal/state.json` auf dem Dot | Geräte-Token |
| Dot-WLAN, SSH-Schlüssel | `/data/techo5-linux/`, `/data/misc/echolocal/ssh/` | ja |

## Der Fast-Path – warum er existiert

Ein Agenten-Turn kostet 3–4 s (Modell, Werkzeuge, Antwort). Für „Schalte den Monitor aus"
ist das unnötig. Deshalb:

1. Das Relay gibt den Satz an `alexa-direct/smarthome_cli.py` – denselben Resolver, den die
   XiaoZhi-Geräte nutzen.
2. Der Resolver schreibt die Geräte-Datenpunkte direkt (kein Alexa-Umweg, kein Modell).
3. Antwort: sein Bestätigungstext („Monitor geschaltet."), den der Dot sofort spricht.
4. Regeln, die über das reine Schalten hinausgehen (z. B. die Monitor-Zusatzszene), liegen
   in `control.py` und wirken dadurch auf **jedem** Sprachweg gleich.
5. IR-Geräte (Monitor) lassen sich nicht über `powerState` schalten – dort geht ein
   Alexa-Sprachbefehl (`Commands.textCommand`) raus, danach die Szene.
6. Passt er nicht (Frage, „und", Komma, Fragezeichen), geht alles normal an den Agenten.

Der historische Aufbau nutzt denselben lokalen Resolver für beide Wege. Dessen
hausabhängige Gerätezuordnung ist nicht in diesem Repo enthalten. Der Relay ist
keine Geräte-Arbitrierung; seine Agent-Sperre gibt dem zweiten Turn 429. Das ist
im Test der Grund, warum bei zwei Echos nur eines antwortet – nicht TECHO5-`nearest`. Details und
Grenzen stehen in [relay/README.md](../relay/README.md).

## Was „alles weiß" bedeutet – Checkliste für Neueinrichter

1. Welches Gerät bin ich? (Dot: `biscuit`, XiaoZhi: ESP32)
2. Welches Protokoll spricht es? (ESPHome/Wyoming vs. XiaoZhi-WebSocket)
3. Welcher Host-Dienst nimmt es an? (Relay :18791 vs. Bridge :8765)
4. Wo kommt Sprache rein und raus? (Wyoming-STT/TTS)
5. Wo endet der Text? (Gateway :18789, Agent `voice`)
6. Wie kommt man zurück? (Slots, Backups, Neuinstallation)

Wer diese sechs Punkte beantworten kann, kann das System betreiben und erweitern.

## Show 5 und Realtime: nicht verwechseln

[Die CHECKERS-Anleitung](echo-show-5.md) beschreibt TECHO5 v1.6.72 aus TWRP,
Standalone-Setup, Freigabe der Webseite und die Abnahme. Show und Dot nutzen hier
**denselben direkten** STT/Relay/TTS-Weg, nicht den XiaoZhi-Fork.

Die optionale TECHO5-Seite „Realtime voice“ ist ein anderer Modus. Sie erwartet
Provider-kompatibles Audio-WebSocket-Protokoll (oder einen passenden Relay).
Eine `wss://`-OpenClaw-Gateway-Adresse allein ist damit nicht automatisch kompatibel.
`wss` beschreibt nur verschlüsselte WebSockets, nicht die Events/Authentifizierung.
Dieses Repo implementiert **keinen** Realtime-Audio-Proxy.

Wakeword/VAD laufen am Gerät; das Transkript im beschriebenen direkten Aufbau
kommt vom Host-STT. Ein schnell erscheinender Text beweist kein lokales STT.
Nachhören 3/0 verändert nur das Fenster **nach** der Antwort, nicht den Audio-
Transport oder die Rechenzeit davor. Nearest-Nachweis: [Show, Abschnitt 9](echo-show-5.md#9-wakeword-nachhören-und-mehrere-geräte).

Beim Host-STT/TTS bleibt Audio im LAN. An einen externen Modellanbieter können
Text und Werkzeugergebnisse gehen. Lokale Erkennung ist deshalb nicht gleichbedeutend
mit einem vollständig cloudfreien Smart-Home-System.

## Von null bauen und die Geräteverwaltung

Die bisherige Systemübersicht erklärte den Betrieb, aber nicht vollständig, wie
eine neue KI Host, Echo-only-Webseite und andere Jarvis-Geräte aufbaut. Der
verbindende Einstieg ist jetzt [Jarvis von null](jarvis-complete-from-zero.md).

Die Verwaltung unter `http://<HOST>:8088/` ist ein separater Python-Dienst,
kein Teil des OpenClaw Control UI. Für reine Echo-Systeme installiert
[`scripts/install-smarthome-panel.sh`](../scripts/install-smarthome-panel.sh)
nur Resolver und Panel aus einem gepinnten kanonischen XiaoZhi-Stand. Für echte
XiaoZhi-Geräte bleiben Firmware, Bridge und versionsgebundene OpenClaw-Integration
im [kanonischen Repo](https://github.com/erforschtbot-cmyk/xiaozhi-openclaw-local-voice),
damit nicht zwei Firmwarekopien auseinanderlaufen.

Echo- und XiaoZhi-Assistenten können dieselbe Gruppen-/Raumkonfiguration nutzen.
Dafür muss der Echo-Relay eine stabile ID aus `proxy.json.devices` als
`OPENCLAW_VOICE_DEVICE_ID` an den Resolver geben. Die Webseite verwaltet diese
Zuordnung; Mikrofon-Arbitration bleibt davon getrennt.
