# Vollbild-Karten auf dem Echo Show: Thin Client mit Bild, Text und 5-Minuten-Takt

**Abschluss:** [Pflichtliste für jedes vorhandene Gerät](START-HERE.md#pflichtliste) vollständig abarbeiten.

Diese Anleitung beschreibt den aktuellen Aufbau: Ein TECHO5 Echo Show zeigt an jeder
vollen Fünf-Minuten-Marke (00, 05, 10, 15, …) für eine Minute eine selbst gerenderte
Nachrichten-/Themenkarte als **Vollbild**. Danach kommt automatisch die normale Uhr
zurück. Auf der Karte liegt oben links ein Button **„Text lesen“**, der eine native
Textseite öffnet. Es gibt keinen Browser und kein Home Assistant.

Der Show ist dabei ein **dünner Anzeige-Client**: Er speichert keine Geräte, keine
Räume und keine Inhalte. Der Host hält alles und schickt nur die aktuelle Seite.

> **Pflicht beim Show nach dem realen Smart-Home-Test:** Einstieg und Reihenfolge stehen in
> [START-HERE.md](START-HERE.md). Zuerst Bild/Touch abnehmen, danach Gerätebedienung.
> Der dokumentierte Hardwaretest ist Show 5 Gen 1. Andere Shows nicht allein
> aufgrund gleicher Architektur als getestet behandeln.

## 0. Warum dieser Aufbau

Der frühere Weg über `notify_picture` konnte keine Links und kein Scrollen. Der Weg
über den TECHO5-Browser funktionierte, war auf dem Show 5 aber zu träge. Dieser Aufbau
nutzt stattdessen ein eigenes `screen`-Add-on:

- native TECHO5-Oberfläche, kein Chromium,
- Vollbild über `screen.full` und `look1` (Canvas),
- Bilder als JPEG, Text als native Textblöcke,
- Touch-Events gehen an den Host,
- der Host entscheidet, was als Nächstes angezeigt wird.

## 1. Architektur

```
Host (Linux, Python)
  image_cycle.py
    ├─ wählt eine RSS-/API-Quelle
    ├─ rendert mix.png (960×480, Uhrzeit eingebrannt)
    ├─ wandelt in JPEG (≤ 256 KB)
    ├─ POST /image  → Show-Add-on (image.put)
    ├─ POST /scene  → Show-Add-on (Canvas + Button)
    ├─ addon_command show → Seite öffnen
    ├─ 60 s warten
    ├─ addon_command close → Uhr zurück
    └─ HTTP :18091 ← Touch-Events vom Show

Show
  Add-on techo5-roompanel
    ├─ HTTP :18090 /image, /scene, /health, /probe
    ├─ zeichnet Canvas/Liste nativ
    └─ sendet touch/change an den Host
```

Der Show kennt nur die aktuelle Szene. Die Zuordnung „welche Karte, welcher Artikel,
welcher Text“ liegt ausschließlich auf dem Host.

## 2. Dateien in diesem Repository

| Datei | Zweck |
|---|---|
| `host/show-panel/image_cycle.py` | Host-Dienst: 5-Minuten-Takt, Bild, Szene, Textseite |
| `host/show-panel/mix.py` | Quellen, Rendern, Zeit-Badge; wird von `image_cycle.py` importiert |
| `host/show-panel/keepalive.py` | hält eine ESPHome-Verbindung; verhindert den falschen „KEIN HOME ASSISTANT“-Hinweis |
| `host/show-panel/device_show.py` | Gerätebedienfeld nach einem Schaltbefehl |
| `host/show-panel/smarthome-hook.md` | Hook im bestehenden `smarthome_cli.py` |
| `host/show-panel/echo-show-device.service` | systemd-User-Unit für das Gerätebedienfeld |
| `host/show-panel/requirements.txt` | Python-Pakete |
| `host/show-panel/addon/main.go` | Quellcode des nativen Show-Add-ons |
| `host/show-panel/addon/addon.json` | Manifest des Add-ons |
| `host/show-panel/addon/installed.example.json` | Beispiel für den Installationsdatensatz |
| `host/show-panel/addon/go.mod.example` | Go-Modul mit Pfad-Platzhalter |
| `host/show-panel/echo-show-image-cycle.service` | systemd-User-Unit für den Takt |
| `host/show-panel/echo-show-link-keepalive.service` | systemd-User-Unit für den Keepalive |

## 3. Voraussetzungen

| Was | Anforderung |
|---|---|
| Show | TECHO5 mit `screen`, `screen.full`, `look1`; hier Show 5 Gen 1, kein Dot |
| Add-on-API | Port `6053/tcp`; Show per SSH erreichbar |
| Host | Linux, Python 3.11+, venv, DejaVu Sans/Bold, Internet; Go für den Add-on-Build |
| Add-on | eigener Build; **nicht** im signierten Katalog |
| Rechte | SSH als `root` für die manuelle Add-on-Installation |
| Netz | Host muss `18090/tcp` am Show erreichen; Show muss `18091/tcp` am Host erreichen |

Das Add-on wird hier **manuell** installiert. Es ist kein Katalog-Add-on und wird nicht
signiert. Nur auf einem Gerät einsetzen, dessen Besitzer das ausdrücklich will. Vorher
ein Backup der Add-on-Verzeichnisse und der Show-Einstellungen anlegen.

## 4. Show-Add-on bauen und installieren

### 4.1 Bauen

Voraussetzung: ein TECHO5-Checkout mit `echod/pkg/addonapi` (das Projekt
`github.com/HuskerMinion/techo5`). Vorhandenen Checkout wiederverwenden. Der
Installations-Pin der Show-Anleitung ist nicht automatisch ein geprüfter SDK-Pin
für dieses spätere Add-on. `go.mod.example` verlangt Go **1.27.0**; Toolchain und
SDK-API vorab prüfen. Ein exakt reproduzierbarer SDK-/Toolchain-Build ist hier
noch nicht vollständig gepinnt. Bei fehlenden APIs stoppen, nicht die laufende
Firmware nur auf Verdacht aktualisieren.

```bash
cd host/show-panel/addon
cp go.mod.example go.mod
# Pfad zum echod-Verzeichnis des TECHO5-Checkouts eintragen:
$EDITOR go.mod

go mod tidy
CGO_ENABLED=0 GOOS=linux GOARCH=arm64 \
  go build -trimpath -ldflags='-s -w' -o roompanel-arm64 .
```

`GOARCH=arm64` gilt für den Echo Show 5/8 mit aarch64. Für ein anderes Board die
passende Architektur wählen; das Add-on muss statisch gelinkt sein.

### 4.2 Auf den Show kopieren

Den tatsächlichen Backup-Pfad der eigenen Installation verwenden. Der
`home-assistant.key` darin ist der private ESPHome-Noise-PSK, auch ohne HA.
Die Seriennummer ist kein frei kopierbarer Beispielwert.

Dann auf dem Show (Beispiel, `<SHOW-IP>` und `<SERIAL>` ersetzen):

```bash
SHOW=<SHOW-IP>
ssh root@$SHOW 'mkdir -p /data/techo5-addons/techo5-roompanel/bin /data/techo5-addons/techo5-roompanel/state'
ssh root@$SHOW 'cat > /data/techo5-addons/techo5-roompanel/bin/roompanel' < roompanel-arm64
ssh root@$SHOW 'chmod 755 /data/techo5-addons/techo5-roompanel/bin/roompanel'
```

`addon.json` und `installed.json` hochladen:

```bash
ssh root@$SHOW 'cat > /data/techo5-addons/techo5-roompanel/addon.json' < addon.json
ssh root@$SHOW 'cat > /data/techo5-addons/techo5-roompanel/installed.json' < installed.example.json
```

In `installed.json` vorher:

- `uid` auf eine freie Add-on-UID setzen (Bereich `30000..30999`, z. B. `30003`),
- `arch` passend setzen (`arm64`),
- `agreed` muss zu `addon.json` passen.

**Vorher vorhandene `installed.json`/UID-Dateien und `next-uid` lesen.** `30003`
ist nur ein Beispiel: nicht verwenden, wenn belegt. Den bisherigen Zähler nie
zurücksetzen. Alle folgenden UID-Werte müssen zur tatsächlich freien UID passen.

Die UID muss auch in `/data/techo5-addons/techo5-roompanel/uid` stehen; `next-uid`
auf die nächste freie UID setzen:

```bash
ssh root@$SHOW 'echo 30003 > /data/techo5-addons/techo5-roompanel/uid'
ssh root@$SHOW 'echo 30004 > /data/techo5-addons/next-uid'
ssh root@$SHOW 'chown -R 30003:30003 /data/techo5-addons/techo5-roompanel/state'
```

Konfiguration für den Event-Rückweg (nur Endpoint, **keine Geräteliste**):

```bash
ssh root@$SHOW 'cat > /data/techo5-addons/techo5-roompanel/state/config.json' <<'JSON'
{
  "event_url": "http://<HOST-IP>:18091/event",
  "token": "",
  "port": 18090
}
JSON
ssh root@$SHOW 'chown 30003:30003 /data/techo5-addons/techo5-roompanel/state/config.json'
```

Das `token`-Feld bietet im aktuellen Prototyp **keinen wirksamen Zugriffsschutz**;
Host und Add-on prüfen diese Requests nicht authentifiziert. Firewall/Netzisolation
sind erforderlich; siehe Sicherheit unten.

### 4.3 Daemon neu starten

Der Add-on-Manager liest seine Ordner beim Start. Auf dem Show:

```bash
ssh root@$SHOW 'pid=$(ps | awk "/[t]echo5 run/{print \$1; exit}"); kill $pid'
```

Busybox-init startet `techo5-run` neu. Danach prüfen:

```bash
ssh root@$SHOW 'ps | grep roompanel'
ssh root@$SHOW 'netstat -lnt | grep 18090'
ssh root@$SHOW 'tail -20 /data/techo5-addons/techo5-roompanel/log'
```

Erwartet: Prozess läuft als UID `30003`, Port `18090` lauscht, Log zeigt
`scene endpoint on :18090`.

## 5. Host-Dienst einrichten

```bash
# Im bereits vorhandenen Checkout dieses Repos:
cd /pfad/zum/echo-dot-jarvis
python3 -m venv .venv-panel
.venv-panel/bin/python -m pip install -r host/show-panel/requirements.txt
```

Schriften mit `fc-match 'DejaVu Sans'` und `fc-match 'DejaVu Sans:bold'`
prüfen; Distributionspaket z. B. `fonts-dejavu-core` (Debian/Ubuntu) oder
`ttf-dejavu` (Arch). Nicht den alten `show-mix`-Dienst zusätzlich installieren.

Umgebungsvariablen und Dienst (Beispielwerte ersetzen). Vorhandene Units erst
sichern und gezielt ergänzen, nicht überschreiben:

```bash
mkdir -p "$HOME/.config/systemd/user"
cp host/show-panel/echo-show-image-cycle.service "$HOME/.config/systemd/user/"
cp host/show-panel/echo-show-link-keepalive.service "$HOME/.config/systemd/user/"
```

In den jeweiligen Units ersetzen:

- `ECHO_SHOW_IP` → IP des Show
- `ECHO_SHOW_KEY` → Pfad zum `home-assistant.key`
- `ECHO_PANEL_URL` → `http://<SHOW-IP>:18090`
- `ExecStart` → Pfad zu diesem Checkout und `.venv-panel/bin/python`
- nur Gerätedienst: `ECHO_DEVICE_API` → Geräteverwaltung, `IOBROKER_URL` → eigene Simple API

Zunächst nur Bildzyklus und Keepalive installieren. Den Gerätedienst erst nach
Abschnitt 8 ergänzen, nicht ohne Katalog/Resolver automatisch starten.

Aktivieren:

```bash
systemctl --user daemon-reload
systemctl --user enable --now echo-show-image-cycle.service
systemctl --user enable --now echo-show-link-keepalive.service
loginctl enable-linger "$USER"
```

Status:

```bash
systemctl --user status echo-show-image-cycle.service --no-pager
journalctl --user -u echo-show-image-cycle.service -n 30 --no-pager
```

## 6. Der 5-Minuten-Takt

`image_cycle.py` rechnet mit der Wanduhr:

- bei Minute `00, 05, 10, 15, …` wird die Karte veröffentlicht,
- sie bleibt **60 Sekunden** sichtbar,
- **während die Textseite offen ist, pausiert dieser 60-Sekunden-Timer**,
- nach „Zurück zum Bild“ läuft die Restzeit weiter,
- danach `addon_command close`,
- die normale Uhr ist zurück,
- der nächste Lauf ist die nächste 5er-Minute.

Eine vergessene Textseite wird nach **10 Minuten** geschlossen, damit der nächste
5-Minuten-Slot nicht dauerhaft blockiert wird.

Wenn der Dienst kurz nach einer Marke startet (z. B. 22:20:30), zeigt er diese Karte
noch an, statt bis 22:25 zu warten. Danach läuft er wieder im Raster.

Ablauf pro Lauf:

1. Quelle wählen (RSS/API, ohne Wiederholung).
2. `mix.render()` erzeugt `mix.png` mit Uhrzeit oben rechts; die Uhrzeit hat
   Abstand zum TECHO5-X.
3. JPEG erzeugen, Qualität so weit senken, bis die Datei ≤ 256 KB ist.
4. `POST /image` an das Add-on (`image.put`).
5. Canvas-Szene mit Hintergrundbild und Button `text` senden.
6. `addon_command show` öffnet die Seite.
7. 60 Sekunden warten.
8. `addon_command close` gibt den Bildschirm zurück.

### Automatische Bilder per Sprache pausieren

Das Relay erkennt „Bilder aus“, „Schalte die Bilder an“ und „Sind die Bilder an?“
lokal vor dem Smart-Home-Resolver. Das ist kein Schalter im TECHO5-Setup.
Relay und Bilderdienst müssen unter demselben Host-Benutzer laufen. Sie teilen
`~/.local/state/echo-show-news/images.state` (`on`/`off`, ohne Datei an).
Die Einstellung bleibt über Neustarts erhalten und gilt für den konfigurierten Show.
Die Statusfrage liest die Einstellung, nicht den Dienstzustand.

„Aus“ überspringt kommende Runden. Eine schon begonnene Karte läuft regulär aus,
auch mit der Textpause. „An“ setzt den Takt am nächsten Termin fort, ohne Bilder
nachzuholen. **Dienst weiterlaufen lassen**: Er verarbeitet auch Touch-Ereignisse
auf Port 18091. Beim Update beide Python-Dateien gemeinsam übernehmen und
`systemctl --user restart echo-dot-jarvis-proxy echo-show-image-cycle` ausführen.

Abnahme: Ausgangszustand abfragen, ausschalten, am nächsten Termin höchstens eine
`image cycle off; skipping`-Meldung und keine neue Karte prüfen. Touch und
Geräteansichten müssen weiter funktionieren. Einschalten, nächste Karte prüfen,
Ausgangszustand wiederherstellen. Offline-Test: `python3 tools/test_image_switch.py`.

## 7. Vollbild, Button und Textseite

Die Canvas-Szene:

```json
{
  "type": "canvas",
  "image": "card",
  "slots": [
    {
      "id": "slot_text",
      "box": [0.02, 0.09, 0.30, 0.18],
      "block": {
        "type": "button",
        "id": "text",
        "label": "Text lesen",
        "icon": "mdi:text-box"
      }
    }
  ]
}
```

- `screen.full` entfernt die Name-Bar.
- `look1` erlaubt das Canvas als Wurzel.
- Das Hintergrundbild muss mit `image.put` hochgeladen sein; `url` geht im Canvas
  nicht.
- Das X von TECHO5 bleibt oben rechts und ist nicht verdeckt.
- Der Button liegt als Slot über dem Bild; ein Klick sendet `touch: text`.
- Ein Bild selbst ist **nicht** antippbar; nur der Button/Slot.

Textseite:

- Root ist eine `list`, also nativ scrollbar.
- Erster Eintrag: Button `back` („Zurück zum Bild“).
- Danach Titel und Absätze als `text`-Blöcke.
- `back` sendet `touch: back`; der Host schickt die Canvas-Szene erneut und setzt
  die Restzeit des 1-Minuten-Timers fort.
- Solange die Textseite offen ist, wird die Bildseite nicht automatisch geschlossen.
- Nach 10 Minuten ohne „Zurück“ schließt der Host die Seite trotzdem.

## 8. Gerätebedienfeld nach einem Sprachbefehl

Nach erfolgreicher Einzelaktion oder unterstützter Messfrage bevorzugt der Show Tessera. Für Schaltbefehle gibt es außerdem die Add-on-Ersatzseite:
fullscreen, 60 Sekunden, danach wieder Uhr. Die Hold-Datei verhindert neue
Bildstarts. Überschneidungen mit einer schon geöffneten Bild-/Textseite sind
noch nicht vollständig abgesichert; siehe [Prüfbefunde](documentation-audit.md).

### Quelle

`device_show.py` liest `http://127.0.0.1:8088/api/devices`. Darin stehen je Gerät:

- `name`, `id`, `baseName`
- `caps` und `capTargets`
- `target`, `room`, `manufacturer`
- `units`

Die eigentlichen Werte werden über die ioBroker-Simple-API gelesen und
geschrieben:

```text
http://<IOBROKER>:8087/getPlainValue/<datenpunkt>
http://<IOBROKER>:8087/set/<datenpunkt>?value=<wert>
```

### Typen und Bedienung der Add-on-Ersatzseite

Die **Bedienelemente** richten sich nach `caps` und `capTargets`. Namen sind
frei wählbar, keine Einrichtungsvoraussetzung. Typtext/Icon enthalten im aktuellen
Code noch Namensheuristiken; die vollständige namenunabhängige Klassifizierung
ist noch nicht umgesetzt. Keine Fähigkeiten aus dem Namen allein versprechen.

| Geräteart | Tatsächlich implementierter Stand |
|---|---|
| Schalter | Toggle bei `onoff`/`powerState`; Schreibziel `capTargets.onoff` nötig |
| Dimmer | `brightness`: 0–100 %, Schritt 5; zusätzlich Toggle, braucht eigenes Ein/Aus-Ziel |
| Farblicht | Dimmer-Zweig plus `color`: Warm/Neutral/Kalt/Rot/Gelb/Blau als RGB-Hex-Presets |
| Thermostat | `setpoint`: Sollwert-Stepper, Schritt 0,5 °C; bei vorhandenem Messwert auch Istwert `temperature`; Toggle benötigt `onoff` |
| Temperatursensor | `temperature` ohne `onoff`: Istwertanzeige; nur lesen |
| Rollladen | Typbezeichnung vorhanden, **Positions-Stepper/Schreibweg noch nicht implementiert** |
| Unbekannt | generische Seite/Fallback; nicht als sicher bedienbar abgenommen |

**Adaptervertrag vor Bedienung prüfen:** `caps` muss die verwendeten Fähigkeiten
enthalten, `capTargets` deren echte Datenpunkte. Bool für Ein/Aus; Helligkeit
0–100 als Zahl; Temperatur in °C. Der Thermostatbereich wird aus
`common.min`/`common.max` gelesen, sonst fällt die Anzeige auf 0–100 °C zurück.
Dieser Fallback ist **keine Sicherheitsfreigabe** für einen Aktor: vor Schreibtests
reale Grenzen und Einheit prüfen. Geräte mit anderen Skalen benötigen Anpassung.

`color` muss `#RRGGBB` akzeptieren. Warm/Neutral/Kalt sind RGB-Mischfarben,
**keine Kelvin-/Mired-Steuerung**. Ein reines `colortemp`-Gerät kann derzeit
Presets anzeigen, hat aber ohne `capTargets.color` keinen passenden Schreibweg.
Reines Farblicht ohne `brightness` bekommt noch keinen eigenen Farbzweig.
Kein Farbkreis, keine echten Slider; Stepper bedeutet −/＋ in festen Schritten.

Der Gerätekatalog wird beim Dienststart geladen, nicht laufend aktualisiert.
Nach Katalogänderungen Gerätedienst kontrolliert neu starten. Eindeutige Namen
verwenden; der Fallback sucht auch Teilnamen. Anzeigen können Ergebniswerte
übernehmen, ohne erfolgreichen Readback: **Buttonfarbe/HTTP 200 beweisen keine
physische Wirkung**. Auch spezielle IR-/Szenenaktoren nicht blind direkt schalten.

### Auslöser

Der bestehende Resolver ruft `smarthome_cli.py` auf. Dort wird das Ergebnis vor
der JSON-Ausgabe **synchron** an `http://127.0.0.1:18094/show` geschickt:

Der Installer ergänzt den Hook. Er übergibt erfolgreiche Einzelaktionen und frische
numerische Messfragen mit Datenpunkt, aber keine Dry-Runs oder Gruppen.

Kein Daemon-Thread: Der Prozess endet sofort nach dem JSON; ein Thread würde den
POST nicht mehr abschicken. Details: [`smarthome-hook.md`](../host/show-panel/smarthome-hook.md).

### Toggle und Stepper

Touch-Events der Add-on-Geräteseite kommen am Bildzyklus-Port `18091` an. Der
Bildzyklus leitet `light`, `dim`, `setpoint`, `device_toggle` und `color_*` an
`http://127.0.0.1:18094/event` weiter. Der Geräte-Dienst schreibt den
ioBroker-Datenpunkt und schickt die aktualisierte Szene.

### Bildzyklus

`device_show.py` setzt vor dem Öffnen:

```text
/tmp/techo5-image-cycle/device-hold
```

`image_cycle.py` wartet/pausiert, solange die Datei existiert. Nach dem Schließen
wird sie entfernt. Bei einem Neustart des Geräte-Dienstes wird eine alte Hold-Datei
beim Start gelöscht.

### Einrichtung und Test

Voraussetzung: Schritt 7 der [Startanleitung](START-HERE.md), ein geprüfter
Katalog und der erfolgreiche Bild-/Touch-Test oben.

1. `echo-show-device.service` in die User-Units übernehmen und IP, Key,
   `ECHO_DEVICE_API`, `IOBROKER_URL` und Python-Pfad anpassen.
2. `.venv-panel` braucht für den Resolver-Fallback zusätzlich die Pakete des
   Resolvers. Beim dokumentierten Pin: `hassil==3.12.1`, `pyyaml==6.0.3`.
   `toggle()` verwendet denselben Interpreter wie der Gerätedienst, nicht
   automatisch `JARVIS_SMARTHOME_PY` aus dem Relay.
3. Der [Hook](../host/show-panel/smarthome-hook.md) wird vom Echo-Installer gesetzt.
   Nur bei einem eigenen, nicht gepinnten Resolver selbst einfügen – nicht doppelt.
4. `systemctl --user daemon-reload`, danach
   `systemctl --user enable --now echo-show-device.service`.
5. Log prüfen: Katalog geladen. `/health` allein beweist das nicht.
6. Anzeige ohne Schalten testen (einen **exakten Namen aus dem eigenen Katalog** einsetzen):

```bash
curl --fail-with-body -X POST -H 'Content-Type: application/json' \
  -d '{"ok":true,"device":"<EXAKTER-KATALOGNAME>","value":false}' \
  http://127.0.0.1:18094/show
```

Das zeigt einen simulierten Ergebniszustand, nicht zwingend den realen Zustand.
Erwartet: die zur **wirklich vorhandenen Fähigkeit** passende Vollbildseite,
nach 60 Sekunden Uhr. Erst danach mit Freigabe Toggle/Stepper/Presets physisch
prüfen, den alten Zustand wiederherstellen und das Ergebnis dokumentieren.
Der simulierte POST ohne Datenpunkt testet nur die Ersatzseite.

### Native Gerätekacheln mit Tessera

[tess_devices.py](../host/show-panel/tess_devices.py) wählt bis zu vier Kacheln,
[tess_light.py](../host/show-panel/tess_light.py) überträgt sie an TECHO5 (getestet mit v1.6.73).
Beide Dateien neben `device_show.py` installieren. Kein Home Assistant nötig.

Die Kachel öffnet **1,5 Sekunden** nach dem Befehl, nicht sofort: In dieser Zeit läuft
am Gerät noch dessen eigene Turn-Animation, und der Adapter hat den geschalteten Wert
gemeldet. Die Zeit steht in `ECHO_DEVICE_CARD_DELAY` (Sekunden); Schalten und
Sprachantwort sind davon nicht betroffen und laufen unverändert im schnellen Weg.
Den Zustand nie im Schaltweg lesen – eine Abfrage kann sekundenlang blockieren –
sondern erst beim Bau der Kachel.

Eine Raumgruppe mit genau **einem** Gerät wird als dieses Gerät gemeldet, mit Name,
Datenpunkt und geschaltetem Wert. Sätze ohne Gerätenamen („Licht an“) nennen damit
dasselbe Ziel wie „Licht <Raum> an“, und die Kachel hat einen echten Zustand statt
des Gruppennamens. Gruppen mit mehreren Geräten melden weiterhin die Gruppe.

1. Auf dem Show über die ESPHome-API den Schalter `tessera_screen` („Tessera screen“)
   nach Freigabe aktivieren. Der TECHO5-Dienst startet neu. `screen_message`,
   `dashboard_show_view` und `dashboard_hide` müssen danach verfügbar sein.
   Nur mit freiem Tessera-Layout einrichten; eine fremde Layoutrevision wird nicht
   überschrieben. Das gilt auch bei späterer Änderung der Zuordnung.
2. Den Katalog auf `:8088` und Schreibrechte prüfen. In `~/.config/echo-dot-jarvis/tessera.json`
   **nach Prüfung aller freigegebenen Ziele** `{"catalog":true}` für den gesamten Katalog setzen.
   Für eine engere Freigabe stattdessen nur geprüfte Paare eintragen, z. B.
   `{"devices":{"NAME":{"temperature":"IST_ID","setpoint":"SOLL_ID"}}}`.
   Namen und IDs exakt aus `capTargets` übernehmen. Keine alten `TESSERA_LIGHT_*`- bzw.
   Einzellicht-Zuordnungen parallel setzen. Eine eigene alte Layout-ID bei Migration nur
   nach Eigentumsprüfung unter `previous_revisions` als Liste ergänzen, nie eine fremde.
3. `IOBROKER_URL` der Unit mit der Geräteverwaltung abgleichen. `requirements.txt` in
   `.venv-panel` installieren. `systemctl --user daemon-reload` und anschließend
   `systemctl --user restart echo-show-device`. Nach Katalogänderungen neu laden.
4. Eindeutigen Namen und Datenpunkt über den Resolver testen. Gelöschte, defekte oder
   mehrdeutige Einträge bekommen keine native Karte. Nur bei Schaltbefehlen kann die
   Ersatzseite einspringen; die Tessera-Auswahl ist keine Zugriffssperre für diese Seite.

| Daten im Katalog und in der Simple API | Native Bedienung |
|---|---|
| `onoff`, schreibbarer boolescher Schalter | Ein/Aus |
| zusätzlich `brightness` mit Grenzen 0–100 oder `color` als `#RRGGBB` | Wischen bzw. langer Druck für Farbe, Weiß als RGB-Näherung |
| `setpoint` schreibbar, °C, gültige Grenzen und positive Schrittweite | Solltemperatur innerhalb des Geräterasters; `temperature` als Istwert, `onoff` falls vorhanden |
| Messwerte mit passender Einheit, z. B. °C, lx, %, W, A, V | Nur Anzeige; eine Kachel allein erzeugt noch keinen Sprachbefehl für diese Messgröße |

Mit einer Temperaturfrage beginnen. Der Thermostat zeigt auch bei einer reinen Frage
seine Bedienung, der Sensor allein bleibt schreibgeschützt. Erst eine separate
Touchaktion darf schreiben. `auto` ist hier ein Anzeigestatus, keine Modussteuerung.
Prüfe denselben Messwert über den KI-Rückweg. Dann freigegebene Touchaktionen einzeln
am Gerät und im Readback prüfen, Vorzustand wiederherstellen. Keine Schaltung wegen
fehlender Anzeige wiederholen. Die native Steuerung schreibt direkt auf die gemappten
Ziele, nicht über zusätzliche Szenen des Sprach-Resolvers.

Während der Geräteanzeige (Standard 60 s) empfängt der Host Touch direkt über die
verschlüsselte ESPHome-Verbindung auf Port 6053. `subscribe_service_calls` **und**
`subscribe_states` sind nötig. Bei rein visueller Reaktion im Journal nach
`Tessera state subscription ready`, `Tessera received` und `Tessera touch` suchen.
Ein verzögerter Rücklesewert ist möglich. Bei Schaltbefehlen bleibt die Add-on-Seite der Rückfallweg. Der Bilderzyklus bleibt aktiv.

## 9. Erinnerungen per Sprache

Der direkte TECHO5-Sprachmodus hat Werkzeuge für Timer und Alarme, aber **kein
`set_reminder`**. Deshalb setzt das Relay einfache deutsche Erinnerungssätze
selbst ab, ohne Home Assistant:

```text
"erinnere mich in 6 minuten eier fertig"
        ↓
relay/server.py: local_reminder()
        ↓
POST :18094/reminder
        ↓
ESPHome reminder_set
```

Unterstützt:

- „erinnere mich in 6 minuten eier fertig“
- „erinnere mich in 1 stunde an die eier“
- „erinnere mich um 18:30 an eier“

Der Relay antwortet mit einer kurzen Bestätigung. Zur Erinnerungszeit klingelt
der Show und zeigt den Text als Karte. **Ohne Home Assistant wird der Text nicht
vorgelesen**; TECHO5 nutzt dafür Home Assistant. Die Erinnerung selbst, Ton und
Karte funktionieren ohne HA.

Ziel ist immer der über `ECHO_SHOW_IP` konfigurierte Show des Dienstes auf
`127.0.0.1:18094`, unabhängig davon, welcher Echo gesprochen hat. Das ist keine
Erinnerung pro Gerät. Ohne diesen Dienst gibt es keinen lokalen Erinnerungsweg;
der Satz fällt gegebenenfalls an den Agenten, dessen Möglichkeiten separat gelten.
Host-/Show-Zeitzone und `reminder_set` müssen geprüft sein. Ziffern werden erkannt;
ausgeschriebene Zahlwörter, z. B. „sechs“, sind im Parser nicht abgedeckt.

Der Parser ist absichtlich klein: keine Datumsangaben, keine Wiederholungen und
keine komplizierten Formulierungen. Alles andere geht an den Agenten.

## 10. Bilder: Grenzen

| Grenze | Wert |
|---|---|
| Bilddatei | max. 256 KB |
| Bildmaße | max. 1280 × 800 |
| Bildbudget pro Add-on | 8 MB dekodiert |
| Szene | max. 64 KB JSON |
| Canvas-Slots | nur einfache Blöcke; keine Container |
| Textblock | max. 1000 Zeichen |

Ein 960×480-Bild belegt dekodiert ca. 1,84 MB; mehr als vier solcher Bilder passen
nicht ins 8-MB-Budget. Für die Karte reicht eines. Für Artikeltext die Textliste
nehmen, nicht viele große Bilder.

## 11. Prüfen

```bash
# Add-on erreichbar?
curl -s http://<SHOW-IP>:18090/health

# Bild-Upload testen (Base64)
python3 - <<'PY'
import base64,json
b=open('card.jpg','rb').read()
print(json.dumps({'name':'card','data':base64.b64encode(b).decode()}))
PY

# Event-Rückweg testen (vom Host)
curl -s -X POST -H 'Content-Type: application/json' \
  -d '{"type":"touch","id":"text","on":"page"}' \
  http://<HOST-IP>:18091/event
```

Erwartet:

- `{"ok":true}` vom Add-on,
- Textseite am Show,
- „Zurück zum Bild“ führt zurück,
- im Log `events.log` steht das Touch-Event.

## 12. Fehler und sichere nächste Schritte

| Symptom | Ursache / nächster Schritt |
|---|---|
| Add-on startet nicht | `installed.json`/`addon.json` prüfen; UID/Arch/`requires`; Log lesen |
| Port 18090 fehlt | Add-on läuft nicht oder Port belegt; Log/`ps` prüfen |
| Seite zeigt „Warte auf Inhalte“ | Host hat noch keine Szene gesendet |
| Bild leer/grau | Bild > 256 KB oder > 1280×800; JPEG verkleinern |
| X verdeckt Uhrzeit | Zeit-Badge in `mix.py` weiter nach links; `right = W - <Abstand>` |
| Button tut nichts | Event-URL im Add-on falsch; Host :18091 nicht erreichbar |
| Textseite kommt nicht | Host-Responder prüft `touch: text`; Event-Log ansehen |
| „KEIN HOME ASSISTANT“ | `keepalive.py` läuft nicht; ESPHome-Verbindung halten |
| Bild kommt zur falschen Minute | Uhrzeit/Zeitzone des Hosts prüfen; `next_boundary` nutzt lokale Zeit |

## 13. Sicherheit und Grenzen

- Das Add-on ist **nicht katalog-signiert**. Es läuft als eigener Benutzer, aber der
  Betreiber vertraut dem Binary.
- `/scene`, `/image` und die Host-Endpunkte **18091/18094** sind im Prototyp
  **ohne Authentifizierung**. 18094 bindet ebenfalls an `0.0.0.0`; darüber sind
  Geräteaktionen und Erinnerungen auslösbar. Per Firewall 18094 nur lokal und
  18091 nur für den Show zulassen; 18090 am Show nur für den Host. Kein Internet,
  kein Zugriff für unberechtigte LAN-Clients. Das `token`-Feld löst dies nicht.
- Das Add-on speichert keine Geräte. Nur die aktuelle Szene und hochgeladene Bilder
  liegen im RAM; nach einem Neustart müssen sie neu gesendet werden.
- `screen.full` hat keinen Namen-Balken; das X bleibt als Ausgang. Ein Neustart des
  Add-ons schließt die Seite.
- Der Browser-Add-on ist für diesen Weg nicht nötig. Er kann installiert bleiben,
  sollte aber nicht gleichzeitig den Bildschirm übernehmen.
- `keepalive.py` hält eine ESPHome-Verbindung. Das ist ein Workaround dafür, dass
  TECHO5 einen kurzen API-Client als „Home Assistant“ ansieht und nach dem Trennen
  „KEIN HOME ASSISTANT“ zeigt.

## 14. Entfernen / Rückweg

Zuerst den Display-Hook deaktivieren (`DEVICE_DISPLAY_URL` leer im aufrufenden
Dienst setzen) bzw. gesichert entfernen. Dann alle drei Dienste stoppen:

```bash
systemctl --user disable --now echo-show-device.service
systemctl --user disable --now echo-show-image-cycle.service
systemctl --user disable --now echo-show-link-keepalive.service
```

Das Add-on möglichst über die vorgesehene Geräteverwaltung deaktivieren. Bei
manueller Entfernung zuerst das Verzeichnis privat sichern, nur das eigene
`techo5-roompanel` entfernen und den Show-Daemon kontrolliert neu starten.
Keine pauschalen Löschbefehle auf fremde Add-on-Verzeichnisse anwenden. Prüfen,
dass die Uhr wieder sichtbar ist. Vorzustand des Lingering nicht ungefragt ändern.

## 15. Quellen

- TECHO5: <https://github.com/HuskerMinion/techo5>
- Add-on-API: <https://github.com/HuskerMinion/techo5/blob/main/docs/addon-api.md>
- Canvas/Look1: Abschnitt „The whole screen (`screen.full`)“ und „Picture layouts“
- Python-ESPHome-Client: <https://github.com/esphome/aioesphomeapi>
- Pillow: <https://python-pillow.org/>

Dieser Aufbau ist ein privater Prototyp. Die Grenzen oben sind gemessen bzw. aus der
TECHO5-API übernommen; keine allgemeine Verfügbarkeit der Feeds oder der manuellen
Add-on-Installation ableiten.
