# Vollbild-Karten auf dem Echo Show: Thin Client mit Bild, Text und 5-Minuten-Takt

Diese Anleitung beschreibt den aktuellen Aufbau: Ein TECHO5 Echo Show zeigt an jeder
vollen Fünf-Minuten-Marke (00, 05, 10, 15, …) für eine Minute eine selbst gerenderte
Nachrichten-/Themenkarte als **Vollbild**. Danach kommt automatisch die normale Uhr
zurück. Auf der Karte liegt oben links ein Button **„Text lesen“**, der eine native
Textseite öffnet. Es gibt keinen Browser und kein Home Assistant.

Der Show ist dabei ein **dünner Anzeige-Client**: Er speichert keine Geräte, keine
Räume und keine Inhalte. Der Host hält alles und schickt nur die aktuelle Seite.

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
| Show | TECHO5, `screen`, `screen.full`, `look1`; Show 5/8 (kein Dot) |
| Add-on-API | Port `6053/tcp`; Show per SSH erreichbar |
| Host | Linux, Python 3.10+, `python3-venv`, Internetzugang |
| Add-on | eigener Build; **nicht** im signierten Katalog |
| Rechte | SSH als `root` für die manuelle Add-on-Installation |
| Netz | Host muss `18090/tcp` am Show erreichen; Show muss `18091/tcp` am Host erreichen |

Das Add-on wird hier **manuell** installiert. Es ist kein Katalog-Add-on und wird nicht
signiert. Nur auf einem Gerät einsetzen, dessen Besitzer das ausdrücklich will. Vorher
ein Backup der Add-on-Verzeichnisse und der Show-Einstellungen anlegen.

## 4. Show-Add-on bauen und installieren

### 4.1 Bauen

Voraussetzung: ein TECHO5-Checkout mit `echod/pkg/addonapi` (das Projekt
`github.com/HuskerMinion/techo5`).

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

Die Seriennummer aus dem Installer-Backup ermitteln:

```bash
ls "$HOME/echo-dot-install/techo5/backups"
```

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
  "token": "change-me",
  "port": 18090
}
JSON
ssh root@$SHOW 'chown 30003:30003 /data/techo5-addons/techo5-roompanel/state/config.json'
```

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
git clone https://github.com/erforschtbot-cmyk/echo-dot-jarvis.git
cd echo-dot-jarvis
python3 -m venv .venv-panel
.venv-panel/bin/python -m pip install -r host/show-panel/requirements.txt
```

Umgebungsvariablen und Dienst (Beispielwerte ersetzen):

```bash
mkdir -p "$HOME/.config/systemd/user"
cp host/show-panel/echo-show-image-cycle.service "$HOME/.config/systemd/user/"
cp host/show-panel/echo-show-link-keepalive.service "$HOME/.config/systemd/user/"
cp host/show-panel/echo-show-device.service "$HOME/.config/systemd/user/"
```

In beiden Units ersetzen:

- `ECHO_SHOW_IP` → IP des Show
- `ECHO_SHOW_KEY` → Pfad zum `home-assistant.key`
- `ECHO_PANEL_URL` → `http://<SHOW-IP>:18090`
- `ExecStart` → Pfad zu diesem Checkout und zur venv

Aktivieren:

```bash
systemctl --user daemon-reload
systemctl --user enable --now echo-show-image-cycle.service
systemctl --user enable --now echo-show-link-keepalive.service
systemctl --user enable --now echo-show-device.service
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

## 7. Vollbild, Button und Textseite

Die Canvas-Szene:

```json
{
  "type": "canvas",
  "image": "card",
  "slots": [
    {
      "id": "slot_text",
      "box": [0.02, 0.02, 0.30, 0.18],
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

Nach einem erfolgreichen Schaltbefehl zeigt der Show eine native Geräteseite:
fullscreen, 60 Sekunden, danach wieder Uhr. Der Bildzyklus pausiert so lange.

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

### Typen und Bedienung

Die Zuordnung erfolgt **über Fähigkeiten und Datenpunkte**, nicht über den
Gerätenamen. Der Name ist nur die Überschrift. So funktioniert derselbe Code für
jedes Gerät derselben Art.

| Geräteart | Erkennung | Anzeige |
|---|---|---|
| Schalter/Steckdose | `onoff` oder `powerState`, sonst nichts | Toggle, Status |
| Dimmer/Licht | `brightness`, `color`, `colortemp` | Toggle, Helligkeits-Stepper, Farb-Presets |
| Thermostat | `setpoint`, zusätzlich `temperature` | Toggle, Sollwert-Stepper, Istwert; Bereich aus `min`/`max`, sonst 0–100 °C |
| Temperatursensor | nur `temperature` | Istwert |
| Rollladen | `position` | Positions-Stepper |
| Media/TV | `powerState` plus Name/Fallback | Status, Ein/Aus |
| Unbekannt | keine passende Fähigkeit | Name, Typ, Raum, Status |

Die konkreten Datenpunkte stehen in `capTargets`. Der Bereich eines Sollwerts
kommt aus dem ioBroker-Objekt (`common.min`/`common.max`); fehlt er, gilt
0–100 °C. Ein Gerät wird also nicht wegen seines Namens, sondern wegen seiner
Fähigkeiten bedient.

Farb-Presets setzen den `color`-Datenpunkt als Hex-Wert. Die Helligkeit geht auf
`brightness`, Ein/Aus auf `onoff`. Bei einem echten Farbkreis bräuchte es ein
`panel`-Add-on; hier sind es Presets.

### Auslöser

Der bestehende Resolver ruft `smarthome_cli.py` auf. Dort wird das Ergebnis vor
der JSON-Ausgabe **synchron** an `http://127.0.0.1:18094/show` geschickt:

```python
display_url = os.environ.get("DEVICE_DISPLAY_URL", "http://127.0.0.1:18094/show")
if display_url and out.get("ok") and not dry and not out.get("query") and out.get("device"):
    # POST out as JSON, timeout 1.5 s
```

Kein Daemon-Thread: Der Prozess endet sofort nach dem JSON; ein Thread würde den
POST nicht mehr abschicken. Details: [`smarthome-hook.md`](../host/show-panel/smarthome-hook.md).

### Toggle und Slider

Touch-Events der Geräteseite kommen am Bildzyklus-Port `18091` an. Der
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

### Test

```bash
# Geräteseite ohne Schalten simulieren:
curl -s -X POST -H 'Content-Type: application/json' \
  -d '{"ok":true,"device":"Licht Arbeitszimmer","value":true,"brightness":40}' \
  http://127.0.0.1:18094/show
```

Erwartet: fullscreen „Licht Arbeitszimmer“ mit Toggle, Helligkeit und
Farb-Presets, nach 60 s Uhr.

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
- `/scene` und `/image` sind im Prototyp **ohne Authentifizierung**. Nur im
  vertrauenswürdigen LAN betreiben; keine Ports ins Internet weiterleiten.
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

```bash
systemctl --user disable --now echo-show-image-cycle.service
systemctl --user disable --now echo-show-link-keepalive.service
ssh root@<SHOW-IP> 'rm -rf /data/techo5-addons/techo5-roompanel'
ssh root@<SHOW-IP> 'pid=$(ps | awk "/[t]echo5 run/{print \$1; exit}"); kill $pid'
```

Danach zeigt der Show wieder die normale Uhr. Der alte `notify_picture`-Dienst ist
nicht nötig; er kann deaktiviert bleiben.

## 15. Quellen

- TECHO5: <https://github.com/HuskerMinion/techo5>
- Add-on-API: <https://github.com/HuskerMinion/techo5/blob/main/docs/addon-api.md>
- Canvas/Look1: Abschnitt „The whole screen (`screen.full`)“ und „Picture layouts“
- Python-ESPHome-Client: <https://github.com/esphome/aioesphomeapi>
- Pillow: <https://python-pillow.org/>

Dieser Aufbau ist ein privater Prototyp. Die Grenzen oben sind gemessen bzw. aus der
TECHO5-API übernommen; keine allgemeine Verfügbarkeit der Feeds oder der manuellen
Add-on-Installation ableiten.
