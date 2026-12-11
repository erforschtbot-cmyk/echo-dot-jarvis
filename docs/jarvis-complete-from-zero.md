# Das komplette Jarvis-System von null: Echos, XiaoZhi-Geräte und OpenClaw

Stand: **11. Dezember 2026**. Dieses Kapitel ist der gemeinsame Einstieg für
eine KI, die keinen früheren Chat und keinen bestehenden Host kennt.

## 1. Erst entscheiden: Was soll gebaut werden?

| Ziel | Benötigte Teile | Einstieg |
|---|---|---|
| Nur Echo Dot/Show als Jarvis | OpenClaw, STT, TTS, Echo-Relay; optional Resolver + Geräteverwaltung | dieses Repo, danach [Echo-only-Webseite](smarthome-webui.md) |
| Echos plus XiaoZhi-Waveshare-Geräte | alles oben plus XiaoZhi-Firmware, Bridge `:8765/:8766` und deren OpenClaw-Integration | zusätzlich das [kanonische XiaoZhi-Repo](https://github.com/erforschtbot-cmyk/xiaozhi-openclaw-local-voice) |
| Nur Fragen/Gespräche, kein Smart Home | Resolver, ioBroker und `:8088` entfallen | Echo-Relay bzw. XiaoZhi-Bridge direkt zu OpenClaw |
| Smart Home ohne ioBroker | eigener Katalog- und Schreibadapter nötig | nicht durch vorhandene Skripte fertig implementiert |

**Wichtig:** Die Webseite auf Port `8088` ist keine eingebaute OpenClaw-Seite.
Sie ist `local-smarthome/panel.py`, ein eigener Dienst auf demselben Linux-Host.
OpenClaw stellt Modell, Agent und Werkzeuge bereit; die Seite verwaltet Namen,
Räume, Datenpunktziele und Gruppen des lokalen Smart-Home-Resolvers.

## 2. Gemeinsame Architektur

```text
                              Linux-/OpenClaw-Host
Echo Dot/Show --STT :10302--> Text --HTTP :18791--> Echo-Relay ----┐
      ^                         |                                  |
      +------- TTS :10201 <-----+                                  v
                                                           OpenClaw :18789
XiaoZhi ESP32 --Opus WS :8765--> XiaoZhi-Bridge -------------------+
              OTA/Discovery :8766        |
                                           +--> lokaler Resolver --> ioBroker
Browser ---------------- HTTP :8088 ------------^ Namen/Räume/Gruppen
```

- **Echos:** TECHO5 puffert einen Satz, Wyoming-STT macht Text, Relay wählt
  Resolver oder OpenClaw, Wyoming-TTS liefert die Antwort.
- **XiaoZhi:** eigene ESP32-Firmware streamt Audio zur Bridge; die Bridge spricht
  mit OpenClaw und optional demselben Resolver.
- **Geräteverwaltung:** verändert die Konfiguration des Resolvers, nicht die
  Firmware und nicht OpenClaws Agentenliste.
- **Echo-Nearest:** TECHO5-Hauswort entscheidet zwischen Echos bereits vor dem
  Turn. Das ist unabhängig von XiaoZhi-Arbitration, Relay-Sperre und Gruppen.

Details/Ports: [Gesamtsystem](ecosystem.md).

## 3. Gemeinsame Betreiberangaben – niemals aus einem Beispiel kopieren

Eine KI muss vor dem Aufbau ermitteln oder einmal knapp fragen:

1. LAN-IP des OpenClaw-Hosts, erreichbar aus dem Geräte-WLAN.
2. OpenClaw-Version, Installationsart, Gateway-Port/TLS und eingerichteter
   Modellanbieter; keine Version ungefragt ändern.
3. Soll der Agent `voice` heißen, und welche Werkzeuge darf er nutzen?
4. ioBroker Simple-API-Adresse (`http[s]://HOST:PORT`) oder ausdrücklich kein
   Smart Home.
5. Zielhardware: Echo-Modell/Board oder XiaoZhi-Board `4b`/`audio`.
6. WLAN; Zugangsdaten nur im vorgesehenen interaktiven/sicheren Weg.
7. Namen/Räume und stabile Assistenten-IDs. Keine MAC/Seriennummer eines
   Referenzhauses übernehmen.
8. Welche realen Schalt-Tests erlaubt sind; Zustand danach wiederherstellen.

`127.0.0.1` bedeutet jeweils den Rechner/Container des aufrufenden Prozesses;
`0.0.0.0` ist nur eine Bind-Adresse. Private IPs in Dokumentation sind Beispiele.

## 4. OpenClaw-Grundlage

Der Echo-Weg erwartet einen funktionierenden OpenAI-kompatiblen Chat-Endpunkt
auf dem Gateway und einen Agenten `voice`; der Relay in diesem Repo spricht in
diesem Aufbau TLS zu `https://127.0.0.1:18789/v1/chat/completions`.
Siehe aktuelle OpenClaw-Dokumentation:
https://docs.openclaw.ai/gateway/openai-http-api

Vor dem Gerätebau belegen:

```bash
openclaw --version
openclaw gateway status
ss -ltn | grep 18789
```

Provider/Agent mit den Werkzeugen der **installierten OpenClaw-Version**
einrichten. Keine fremde `openclaw.json`, `secrets.json`, Zertifikate oder
Tokens kopieren. Der Echo-Relay hält das Gateway-Token auf dem Host; auf dem
Echo liegt nur ein eigenes Geräte-Token.

Der XiaoZhi-Referenzaufbau enthält versionsgebundene Änderungen an einer
OpenClaw-Distribution. Der kanonische, öffentlich gepinnte Stand
`229ee277e72afb49c76491af8b133a611deb0a5b` dokumentiert und prüft
**OpenClaw 2026.11.2**. Er ist nicht automatisch mit 2026.12.x oder später
kompatibel. Auf einer anderen Version die Patch-Prüfung abbrechen und gegen
diese Version neu portieren/testen; nie Hashprüfungen umgehen. Der Echo-
Direktweg benötigt diese XiaoZhi-Patches nicht.

## 5. Weg A – nur Echos, vollständig

1. Echo identifizieren, entsperren und TECHO5 installieren:
   [Dot 2](../README.md) oder [Show 5 Gen 1](echo-show-5.md).
2. Host-STT/TTS aus [Host-Dienste](host-services.md) installieren und jeweils
   separat testen.
3. Relay aus [relay/README.md](../relay/README.md) installieren. Für jedes
   Echo feste DHCP-IP, eigene `allowed_ips`-Zeile und stabile ID unter
   `devices` eintragen.
4. Optional Smart-Home-Resolver/Webseite nach
   [Geräteverwaltung für Echos](smarthome-webui.md) installieren.
5. In TECHO5 direkter Modus: STT `HOST:10302`, TTS `HOST:10201`, Stimme,
   Relay `http://HOST:18791/v1`, Modell `openclaw/voice`, Geräte-Token.
6. Gleiches TECHO5-Hauswort auf Echos in Hörweite, dann die Entscheidung in
   beiden Logs verifizieren. Ohne Hauswort können beide denselben Befehl senden.
7. Harmlose Frage, Dry-Run, dann einen freigegebenen realen Schalt-Test; echten
   Zustand prüfen und zurücksetzen.

### Echo-IDs für Räume/Gruppen

Beispiel – nur selbst gewählte IDs, keine Secrets:

```json
// ~/.config/echo-dot-jarvis/proxy.json (Ausschnitt)
{
  "allowed_ips": ["192.168.1.50", "192.168.1.51"],
  "devices": {
    "192.168.1.50": "echo-dot-office",
    "192.168.1.51": "echo-show-office"
  }
}
```

```json
// ~/.local/share/jarvis-realtime-bridge/room-map.json
{
  "rooms": {
    "echo-dot-office": "Arbeitszimmer",
    "echo-show-office": "Arbeitszimmer"
  }
}
```

Der Relay setzt diese ID als `OPENCLAW_VOICE_DEVICE_ID` nur für den Resolver.
Dadurch kann die Webseite beide Echos einer Gruppe zuordnen und „Licht an“
ohne Gerätenamen auflösen. Fehlt die Zuordnung, funktionieren benannte Befehle
weiterhin; raumlose Gruppenbefehle nicht.

## 6. Weg B – andere Jarvis-/XiaoZhi-Geräte bauen

Die Firmware- und Bridge-Quellen bleiben bewusst im kanonischen Repo, damit es
keine zwei auseinanderlaufenden Kopien gibt:

```bash
git clone https://github.com/erforschtbot-cmyk/xiaozhi-openclaw-local-voice.git
cd xiaozhi-openclaw-local-voice
git checkout 229ee277e72afb49c76491af8b133a611deb0a5b
sha256sum -c CHECKSUMS.sha256
python3 scripts/check-new-host.py
```

Dann **in dieser Reihenfolge** lesen/ausführen:

1. `docs/00-START-HIER.md` – Architektur, Pins, leerer Flash vs. App-Update.
2. `docs/14-KI-NEUAUFBAU-CHECKLISTE.md` – Betreiberfragen und vollständige Kette.
3. `docs/01-HOST-INSTALLATION.md` – Bridge, lokale Sprache, Dienste, Webseite.
4. `docs/02-FIRMWARE.md` und Boardkapitel – Firmware bauen/flashen.
5. `docs/03-OPENCLAW-PATCH.md` – nur für exakt unterstützte Version anwenden.
6. `docs/04-TESTPLAN.md` – echter Audio-, Raum- und Werkzeugtest.
7. `docs/16-WEBOBERFLAECHE.md` – Namen, Räume, Gruppen und Dry-Run.
8. `docs/18-ANDERE-HOSTS.md` – andere Benutzer, IPs, Container/Gateway-Grenzen.

Hardware im dokumentierten Projekt:

- Waveshare ESP32-S3 Smart 86 Box / Touch LCD 4B,
- Waveshare ESP32-S3 Audio Board / AI Smart Speaker.

Das ist ESP-IDF, nicht Arduino. Buildskripte klonen den gepinnten XiaoZhi-
Upstream, wenden Board-Patches an und bauen im Container. Auf leerem 16-MB-
Flash braucht man das **boardrichtige Vollimage** ab Offset `0x0`; ein App-Image
ab `0x20000` genügt nur einem bereits eingerichteten Gerät. Vor Vollflash NVS
sichern (WLAN/individuelle Werte), Board/Port/Flash-ID prüfen, danach
`verify-flash`. Niemals 4B- und Audio-Board-Images vertauschen.

Der komplette Hostweg im kanonischen Repo ist:

```bash
./scripts/install-host.sh --public-host <HOST-IP-IM-GERAETE-WLAN>
```

Er richtet Bridge `:8765`, OTA/Discovery `:8766`, lokale STT/TTS, Resolver,
Geräteverwaltung `:8088`, Units und Prüfungen ein. Er richtet nicht automatisch
fremde Provider-, WLAN-, ioBroker-, Raum- oder Gerätewerte ein. Die konkrete
Firmware baut man erst nach erfolgreichem Host-Prüfpunkt.

## 7. Zusammenspiel von Echos und XiaoZhi

Beide Wege dürfen **denselben** Resolver unter
`~/.local/share/alexa-direct/` benutzen. Deshalb gilt:

- Die Echo-only-Panelinstallation nicht zusätzlich über den vollständigen
  XiaoZhi-Installer darüberkopieren, ohne bestehende Dateien zu sichern und
  Unterschiede zu prüfen.
- Echo-Relay: `JARVIS_SMARTHOME_DIR` und `JARVIS_SMARTHOME_PY` müssen auf den
  tatsächlich installierten Resolver/dessen venv zeigen.
- XiaoZhi-Geräte-IDs sind normalerweise ihre Bridge-/Protokoll-IDs; Echo-IDs
  werden im Relay per IP zugewiesen. Alle kommen in dieselbe `room-map.json`.
- Die Gruppen-Webseite ordnet Assistenten-IDs zu Geräten; sie entscheidet
  **nicht**, welches Mikrofon gewinnt.
- Echos koordinieren sich über TECHO5-Hauswort/Nearest. XiaoZhi verwendet seine
  eigene Bridge-Arbitration. Ein Relay-429 ist nur eine Konfliktantwort, keine
  Mikrofonentscheidung.
- Ein Smart-Home-Kurzbefehl darf genau einen ausführenden Pfad haben. Doppelte
  Resolver-/Gateway-Ausführung vor realen Tests ausschließen.

## 8. Mindestabnahme

```bash
# Echos
systemctl --user is-active echo-dot-jarvis-proxy.service
ss -ltnp | grep -E ':18791|:10302|:10201'

# Smart-Home-Webseite (wenn installiert)
systemctl --user is-active geraeteverwaltung.service
curl -fsS -o /dev/null http://127.0.0.1:8088/
SMARTHOME_DRY_RUN=1 ~/.local/share/echo-jarvis-smarthome/.venv/bin/python \
  ~/.local/share/alexa-direct/smarthome_cli.py 'Licht an'

# XiaoZhi zusätzlich
systemctl --user is-active jarvis-realtime-bridge.service
ss -ltnp | grep -E ':8765|:8766'
```

Danach physisch:

- Wakeword → sicht-/hörbare Aufnahme → korrektes Transkript → Antwort,
- zwei Echos: korrelierte Nearest-Logs, nur ein Turn,
- XiaoZhi: Boot, WLAN, OTA, WebSocket, lange Äußerung, Antwort, Standby,
- Raum-/Gruppen-Dry-Run zeigt erwartete Ziele,
- genau ein erlaubter Schalt-Test; Zielzustand real prüfen und zurückstellen.

Offener Port, HTTP 200, Syntaxprüfung oder Installer-Ende ist jeweils nur ein
Teilbeleg – kein vollständiger Sprach-/Gerätebeweis.
