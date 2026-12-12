# Echo-Direktweg: Architektur und Zuständigkeiten

> **Nur Echo-Direktbetrieb – OpenClaw nicht patchen.** Keine Programmdateien von
> OpenClaw ändern, keine XiaoZhi-Firmware, Bridge oder Patch-Skripte installieren.
> Auch bei weiteren Sprachgeräten bleibt der Echo-Weg unabhängig. Nur die reguläre
> Gateway-API und unterstützte Konfiguration für den Agenten `voice` verwenden.
> Fehlt eine Schnittstelle, anhalten und den Blocker melden, nicht den Code ändern.

[Einrichtung und Abnahme](START-HERE.md) · [Geräteverwaltung](smarthome-webui.md) · [Show-Panel](show-panel.md)

Dot und Show senden Audio an Parakeet. Der Echo übergibt den erkannten Text
an das lokale Relay. Dieses prüft Zeitbefehle und lokale Geräteziele, bevor es
freie Fragen über `POST /v1/chat/completions` an den Gateway-Agenten `voice`
sendet. Die Antwort wird mit Piper gesprochen. Das Gateway-Token bleibt am Host;
der Echo bekommt nur das Geräte-Token. Die Geräteverwaltung nutzt einen eigenen Dienst.

## Ports und Zuständigkeiten

| Port | Dienst | Wer spricht damit |
|---|---|---|
| 18789 | OpenClaw Gateway | lokales Echo-Relay |
| 8088 | Geräteverwaltung | Browser und Show-Gerätedienst |
| 18791 | Echo-Relay | Dot und Show |
| 10302 | Wyoming STT (Parakeet) | Dot und Show |
| 10201 | Wyoming TTS (Piper, kerstin) | Dot und Show |
| 6053 | ESPHome-API des Echos | Steuerung/Diagnose (verschlüsselt) |
| 22 | SSH am jeweiligen Echo, wenn mit Public Key eingerichtet | Administration |
| 8181 | Setup-Webseite am jeweiligen Echo | Browser mit physischer Freigabe |

## Wo was konfiguriert wird

| Was | Wo | Geheim? |
|---|---|---|
| Gateway-Token, Modelle, Agenten | `~/.openclaw/openclaw.json` (+ Secret-Store) | ja |
| Relay-Adresse, Geräte-Token | `~/.config/echo-dot-jarvis/proxy.json` | ja |
| Show-Spracheinstellungen | `/data/misc/techo5/state.json` auf dem Show | Geräte-Token |
| Dot-Spracheinstellungen | `/data/misc/echolocal/state.json` auf dem Dot | Geräte-Token |
| Dot-WLAN, SSH-Schlüssel | `/data/techo5-linux/`, `/data/misc/echolocal/ssh/` | ja |

## Der Fast-Path – warum er existiert

Der lokale Resolver bearbeitet eindeutige Gerätebefehle ohne Modell:

1. Relay → `alexa-direct/smarthome_cli.py` → passender Datenpunkt/Adapter.
2. Bestätigtes Ergebnis → kurzer gesprochener Antworttext.
3. Gemeinsame Sonderregeln gehören in `control.py`, nicht in einzelne Frontends.
4. IR-/Cloud-Aktoren können einen speziellen Adapterbefehl brauchen. Ein direktes
   Zustandsschreiben oder HTTP 200 beweist keine reale Wirkung.
5. Nicht aufgelöste Sätze gehen an den Agenten; dessen Werkzeuge separat einrichten.

Die Agentensperre des Relays (HTTP 429) ersetzt keine Nearest-Abstimmung.
Sie verhindert insbesondere nicht zuverlässig doppelte lokale Schaltvorgänge.
Siehe [Relay](../relay/README.md).

## Show 5 und Realtime: nicht verwechseln

[Die CHECKERS-Anleitung](echo-show-5.md) beschreibt TECHO5 v1.6.72 aus TWRP,
Standalone-Setup, Freigabe der Webseite und die Abnahme. Show und Dot nutzen hier
**denselben direkten** STT/Relay/TTS-Weg.

Die alternative TECHO5-Seite „Realtime voice“ ist ein anderer Modus. Sie erwartet
Provider-kompatibles Audio-WebSocket-Protokoll (oder einen passenden Relay).
Eine `wss://`-OpenClaw-Gateway-Adresse allein ist damit nicht automatisch kompatibel.
`wss` beschreibt nur verschlüsselte WebSockets, nicht die Events/Authentifizierung.
Dieses Repo implementiert **keinen** Realtime-Audio-Proxy.

Wakeword/VAD laufen am Gerät; das Transkript im beschriebenen direkten Aufbau
kommt vom Host-STT. Ein schnell erscheinender Text beweist kein lokales STT.
Nachhören verändert nur das Verhalten **nach** der Antwort, nicht den Audio-
Transport oder die Rechenzeit davor. Nearest-Nachweis: [Show, Abschnitt 9](echo-show-5.md#9-wakeword-nachhören-und-mehrere-geräte).

Beim Host-STT/TTS bleibt Audio im LAN. An einen externen Modellanbieter können
Text und Werkzeugergebnisse gehen. Lokale Erkennung ist deshalb nicht gleichbedeutend
mit einem vollständig cloudfreien Smart-Home-System.
