# Geräteverwaltung im Browser (`:8088`) – auch für reine Echo-Systeme

## Was sie ist – und was nicht

Die Seite ist **kein OpenClaw-Control-UI-Panel**, keine TECHO5-Seite und kein
ioBroker-Adapter. Sie ist das einzelne Python-Programm
`local-smarthome/panel.py` aus dem Projekt
[xiaozhi-openclaw-local-voice](https://github.com/erforschtbot-cmyk/xiaozhi-openclaw-local-voice),
als systemd-Userdienst auf dem OpenClaw-/Sprachhost.

Sie verwaltet die Daten des gemeinsamen lokalen Smart-Home-Resolvers:

- Geräte/Katalog und Livewerte aus ioBroker Simple API,
- Sprechnamen und ausgeblendete Geräte,
- Räume und gezielte Datenpunkt-Overrides,
- Gruppen von Aktoren pro Sprachgerät/Assistenten-ID,
- Satz-Test als `dry_run` – zeigt das Ziel, schaltet aber nichts.

Die Seite ist optional. OpenClaw-Gespräche und Echo-STT/TTS funktionieren ohne
sie. Ohne erreichbaren ioBroker bleibt die Geräteliste leer; das ist kein
Fehler des Sprachmodells.

## Echo-only installieren

Das Repo enthält einen kleinen Installer, der **nur** Resolver und Webseite aus
dem kanonischen, gepinnten XiaoZhi-Stand übernimmt – keine ESP32-Firmware,
keine XiaoZhi-Bridge und keine OpenClaw-Patches:

```bash
cd echo-dot-jarvis
bash scripts/install-smarthome-panel.sh \
  --iobroker-url http://<IOBROKER-IP>:8087
```

Getesteter Quell-Pin:
`229ee277e72afb49c76491af8b133a611deb0a5b`.
Das Skript klont genau diesen Stand in einen Cache, prüft den Commit, kopiert
die Python-Quellen/HassIL-Satzvorlagen, legt neutrale Konfigurationsdateien an,
erzeugt eine eigene venv (`hassil==3.12.1`, `pyyaml==6.0.3`), rendert die Unit,
startet sie und prüft lokalen HTTP-Zugriff.

Es überschreibt **nicht** vorhandene `bridges.json`, `rooms_overrides.json` oder
`room-map.json`. Python-Quellen werden aktualisiert. Daher vor einem späteren
Update Laufzeitverzeichnis sichern und Upstream-Unterschiede prüfen.

Optionen:

```text
--panel-host 127.0.0.1   nur lokal statt LAN
--panel-port 9000        anderer Port
--source-dir /checkout   vorhandenen Checkout des exakten Pins verwenden
--no-start               Dateien/Unit schreiben, aber Dienst nicht starten
```

`--skip-venv` ist nur für isolierte Installerprüfungen; nicht für einen echten
Aufbau. Der Installer ändert keine OpenClaw-Konfiguration und schaltet keine
Geräte.

## Dateien und Datenfluss

```text
Kanonisches Repo (gepinnt)
  local-smarthome/*.py + hassil-data + NOTICE
          |
          v
~/.local/share/alexa-direct/          Resolver + Panel + Betreiberdateien
~/.local/share/echo-jarvis-smarthome/.venv/
~/.config/systemd/user/geraeteverwaltung.service
~/.local/share/jarvis-realtime-bridge/room-map.json
          |
Browser --HTTP :8088--> panel.py --getBulk/get/set--> ioBroker Simple API
                              |
Echo-Relay --> smarthome_cli.py --> control.py --> Ziel/Readback
```

Wichtige Betreiberdateien unter `~/.local/share/alexa-direct/`:

| Datei | Inhalt |
|---|---|
| `settings.json` | über die Seite gespeicherte ioBroker-Adresse |
| `names_overrides.json` | Sprechnamen, Ausblenden, Ziel-Overrides |
| `rooms_overrides.json` | bestätigte Räume |
| `groups.json` | Aktorgruppen und zugeordnete Assistenten-IDs |
| `catalog.json`, `localmap.json`, `rooms.json` | erzeugte Katalog-/Raumsichten |
| `bridges.json` | zusammengesetzte/virtuelle Ziele |

Diese Dateien sind hausspezifisch und gehören in ein privates Backup, nicht in
GitHub. Die HassIL-Satzvorlagen stammen aus OHF-Voice/intents (CC-BY 4.0); die
mitinstallierte `NOTICE.md` enthält die Attribution.

## Echos in die Seite integrieren

Die Geräteverwaltung kennt nicht automatisch jede TECHO5-Seriennummer. Eine
stabile, frei gewählte Assistenten-ID wird im Echo-Relay anhand der festen
Client-IP gesetzt.

`~/.config/echo-dot-jarvis/proxy.json`:

```json
{
  "bind": "192.168.1.10",
  "port": 18791,
  "allowed_ips": ["192.168.1.50", "192.168.1.51"],
  "devices": {
    "192.168.1.50": "echo-dot-office",
    "192.168.1.51": "echo-show-office"
  },
  "device_token": "EIGENES-GERAETE-TOKEN"
}
```

`~/.local/share/jarvis-realtime-bridge/room-map.json`:

```json
{
  "rooms": {
    "echo-dot-office": "Arbeitszimmer",
    "echo-show-office": "Arbeitszimmer"
  }
}
```

- IPs durch feste Zieladressen ersetzen; DHCP-Reservierung verwenden.
- IDs sind keine Wakewords und keine Secrets, müssen aber exakt übereinstimmen.
- Token nie aus dem Beispiel übernehmen oder in Git committen.
- Danach Relay neu starten und erst einen Dry-Run testen.

In der Webseite erscheinen die IDs im Gruppenabschnitt. Dort z. B. beide Echos
im Arbeitszimmer derselben Lichtgruppe zuordnen. Das bedeutet nur: Wenn dieser
Assistent den Satz „Licht an“ an den Resolver sendet, werden die Gruppenziele
verwendet. Es bedeutet **nicht**, dass die Webseite Mikrofone auswählt.

## Bedienung

URL:

```text
http://<LAN-IP-DES-OPENCLAW-HOSTS>:8088/
```

1. Oben echte ioBroker-Simple-API-Adresse prüfen/speichern.
2. Geräteliste laden: Namen, Fähigkeiten und Datenpunktziele kontrollieren.
3. Sprechnamen/Räume einzeln pflegen; keine automatisch abgeleitete Zuordnung
   ungeprüft als Wahrheit übernehmen.
4. Gruppen: Aktoren wählen, dann Assistenten-IDs zuordnen.
5. Satz-Test ausführen. Er muss das erwartete Ziel zeigen und darf nichts
   schalten.
6. Erst danach einen realen, erlaubten Befehl sprechen; physischen Zustand
   prüfen und ursprünglichen Zustand wiederherstellen.

## Prüfen

```bash
systemctl --user status geraeteverwaltung.service
journalctl --user -u geraeteverwaltung.service -n 50 --no-pager
ss -ltnp | grep ':8088'
curl -fsS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8088/

# Resolver nur auflösen, nicht schalten:
SMARTHOME_DRY_RUN=1 ~/.local/share/echo-jarvis-smarthome/.venv/bin/python \
  ~/.local/share/alexa-direct/smarthome_cli.py 'Licht an'
```

Erwartet: Dienst aktiv, Port lauscht, HTTP 200; Dry-Run liefert JSON. Für einen
raumlosen Gruppenbefehl müssen `OPENCLAW_VOICE_DEVICE_ID` bzw. der Echo-Relay-
Geräteeintrag vorhanden sein. Ein direkter CLI-Aufruf ohne diese Variable kann
keine Assistentengruppe auswählen:

```bash
OPENCLAW_VOICE_DEVICE_ID=echo-dot-office SMARTHOME_DRY_RUN=1 \
  ~/.local/share/echo-jarvis-smarthome/.venv/bin/python \
  ~/.local/share/alexa-direct/smarthome_cli.py 'Licht an'
```

## Sicherheit und Grenzen

- Standardmäßig **kein Login, kein HTTPS**, Bindung `0.0.0.0`. Nur im
  vertrauenswürdigen LAN/VPN, niemals Portweiterleitung ins Internet.
- Wer nur lokalen Zugriff will: `--panel-host 127.0.0.1`; Fernzugriff dann über
  VPN oder authentifizierten Reverse-Proxy.
- Jeder mit Zugriff kann Namen, Räume, Ziele, Gruppen und ioBroker-Adresse
  ändern. Die Seite schaltet beim Satz-Test nicht, Konfigurationsmanipulation
  beeinflusst aber spätere Sprachbefehle.
- Der lokale Resolver ist für den dokumentierten ioBroker-/Alexa-Katalog
  entwickelt und enthält hausspezifische Regeln. Eine KI muss Katalog,
  Datenpunkte und Sonderregeln für das Zielhaus prüfen; nicht blind behaupten,
  dass jedes Gerät generisch unterstützt wird.
- HTTP Gerät→Relay, Panel und normales Wyoming sind im LAN unverschlüsselt.
- TECHO5-Nearest/Hauswort verhindert Echo-Doppelturns. Relay-429 und Webseite
  ersetzen diese Firmware-Abstimmung nicht.

## Mit XiaoZhi zusammen

Wer anschließend XiaoZhi-Geräte installiert, benutzt die vollständige
Installation des kanonischen Repos. Sie bringt dieselben Resolverdateien und
eine eigene Bridge-venv mit. Vorher sichern und nicht zwei Installer blind
abwechselnd ausführen. Danach Relay-Umgebung auf den tatsächlich aktiven Python-
Interpreter setzen und Echos sowie XiaoZhi-IDs in derselben `room-map.json`
pflegen. Vollständiger Weg: [Jarvis von null](jarvis-complete-from-zero.md).
