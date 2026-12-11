> **Hinweis:** Dieser Text beschreibt den älteren Weg über `notify_picture` und den Browser. Der aktuelle, native Vollbild-Weg steht in [show-panel.md](show-panel.md).

# Bildkarten auf dem Echo Show: News-, Film-, Rezept- und Wissensmix

Diese Anleitung beschreibt die visuelle Serie, die auf einem TECHO5 Echo Show alle
sechs Minuten für eine Minute eine selbst gerenderte Karte zeigt: Nachrichten, Sport,
Filme, Serien, Rezepte und Wikipedia-Inhalte, jeweils mit Bild, Überschrift, kurzem
Text und Uhrzeit. Dazwischen läuft der normale TECHO5-Bildschirm (Uhr/Wetter).

Sie ist so geschrieben, dass eine KI oder ein Mensch **ohne Vorwissen** den Aufbau
nachbauen kann. Alle Pfade, IPs und Seriennummern sind Platzhalter und müssen ersetzt
werden. Gerätespezifische Schlüssel gehören **nicht** ins Repository.

## 0. Was am Ende läuft

```
OpenClaw-Host
  systemd-Userdienst echo-show-mix.service
    └─ host/show-mix/mix.py
         ├─ holt RSS/APIs aus dem Internet
         ├─ rendert ein PNG (960×480) mit Bild, Text und Uhrzeit
         ├─ HTTP-Server auf Port 18081
         └─ ESPHome-API zum Show (Port 6053)

Echo Show
  bekommt nur die URL des PNG, lädt es und zeigt es 60 Sekunden
```

Ablauf:

1. Der Dienst wählt eine Quelle (zufällig, aber nicht dieselbe wie beim letzten Mal).
2. Er nimmt die **neueste noch nicht gezeigte** Meldung aus dem RSS-Feed.
3. Er lädt das erste Bild der Meldung, schneidet es auf 960×480 und legt Text und
   Uhrzeit darüber.
4. Er speichert das Ergebnis als **eine** Datei `mix.png` (überschreibt sie also).
5. Er ruft am Show `notify_picture` auf: Bild-URL, `seconds: 60`, `tag: mix`.
6. Der Show zeigt die Karte eine Minute; danach blendet er automatisch wieder die Uhr ein.
7. Der Dienst wartet `ECHO_SHOW_MIX_GAP` Sekunden (Standard: 300 = 5 Minuten) und
   beginnt wieder bei 1.

Ergebnis: **1 Minute Karte, 5 Minuten Uhr**, dauerhaft im Wechsel.

## 1. Was diese Lösung ausdrücklich nicht kann

- **Keine klickbaren Karten.** `notify_picture` kennt keine Links, keine Zonen und
  keinen Callback. Tippen schließt das Bild und zeigt wieder die Uhr. Das ist
  Firmware-Verhalten und keine Setup-Einstellung.
- **Keine mitlaufende Uhr.** Die Uhrzeit wird beim Rendern ins PNG gemalt. Während der
  60 Sekunden steht sie still. Für eine Minute Anzeige ist das ausreichend; für eine
  echte Live-Uhr bräuchte es den Browser (HTML/JavaScript), nicht `notify_picture`.
- **Kein Home Assistant, kein Add-on und kein SSH im Betrieb.** Der Host spricht direkt
  über die ESPHome-API mit dem Show. SSH wird nur zum Einrichten/Prüfen benötigt.
- **Kein Vorrat.** Es werden keine Artikel gesammelt. Bei jeder Runde wird die Quelle
  live abgefragt und die Karte neu gerendert.

Wer klickbare Karten will, nimmt den TECHO5-Browser und eine lokale HTML-Seite. Das ist
ein anderer Weg; siehe Abschnitt 11.

## 2. Voraussetzungen

| Was | Anforderung |
|---|---|
| Show | TECHO5-Firmware, eingerichtet, im LAN erreichbar |
| ESPHome-API | Port `6053/tcp` am Show erreichbar, `notify_picture` vorhanden |
| API-Schlüssel | Noise-PSK des Show, Datei `home-assistant.key` aus dem Installer-Backup |
| Host | Linux mit Python 3.10+, `python3-venv`, Internetzugang |
| Schriften | DejaVu Sans und DejaVu Sans Bold (`fonts-dejavu-core`) |
| Netz | Der Show muss die Host-IP auf Port `18081/tcp` erreichen können |
| Rechte | systemd-**User**dienst; kein root nötig |

Der API-Schlüssel ist ein Secret. Er steht **nicht** im Repository und darf nicht in
Logs, Screenshots oder Chatberichte kopiert werden. Der Show bleibt im vertrauenswürdigen
LAN; Port `6053` und `18081` nicht ins Internet freigeben.

## 3. Dateien in diesem Repository

| Datei | Zweck |
|---|---|
| [`host/show-mix/mix.py`](../host/show-mix/mix.py) | der Dienst: Quellen, Rendern, HTTP-Server, ESPHome-Aufruf |
| [`host/show-mix/echo-show-mix.service`](../host/show-mix/echo-show-mix.service) | systemd-User-Unit mit Beispielwerten |
| [`host/show-mix/requirements.txt`](../host/show-mix/requirements.txt) | Python-Pakete |

Die Datei ist bewusst ein einzelnes Skript. Es gibt keine Datenbank, keinen Webserver
zum Installieren und keinen Home-Assistant-Bestandteil.

## 4. Installation von null

### 4.1 Repository und Python-Umgebung

```bash
git clone https://github.com/erforschtbot-cmyk/echo-dot-jarvis.git
cd echo-dot-jarvis

python3 -m venv .venv-show-mix
.venv-show-mix/bin/python -m pip install --upgrade pip
.venv-show-mix/bin/python -m pip install -r host/show-mix/requirements.txt
```

Schriften prüfen:

```bash
fc-match 'DejaVu Sans'
fc-match 'DejaVu Sans:bold'
```

Falls die Schriften fehlen:

```bash
# Debian/Ubuntu
sudo apt install fonts-dejavu-core
# Fedora
sudo dnf install dejavu-sans-fonts
# Arch/CachyOS
sudo pacman -S ttf-dejavu
```

Das Skript sucht die üblichen Pfade selbst. Abweichende Pfade können über
`ECHO_SHOW_FONT` und `ECHO_SHOW_FONT_BOLD` gesetzt werden.

### 4.2 API-Schlüssel und IPs ermitteln

Der Installer legt pro Gerät ein Backup-Verzeichnis an. Den Schlüssel finden:

```bash
find "$HOME/echo-dot-install/techo5/backups" -name home-assistant.key -print
```

Beispielpfad (Seriennummer ersetzen):

```text
/home/<user>/echo-dot-install/techo5/backups/<SERIAL>/home-assistant.key
```

Die IPs:

```bash
ip -4 addr show
```

- `ECHO_SHOW_IP`: IP des **Show** (Beispiel `192.168.1.50`).
- `ECHO_SHOW_HOST`: IP des **Hosts**, unter der der Show ihn erreicht
  (Beispiel `192.168.1.10`). Nicht `127.0.0.1` und nicht `localhost` eintragen.

Beide müssen sich gegenseitig im LAN erreichen können. Der Show braucht keinen
Internetzugang für die Anzeige; der Host holt die Inhalte.

### 4.3 Erst nur rendern, ohne zu senden

Damit wird getestet, ob Quellen, Bildverarbeitung und Schriften funktionieren, ohne
das Gerät anzufassen:

```bash
export ECHO_SHOW_IP='192.168.1.50'
export ECHO_SHOW_HOST='192.168.1.10'
export ECHO_SHOW_KEY="$HOME/echo-dot-install/techo5/backups/<SERIAL>/home-assistant.key"

.venv-show-mix/bin/python host/show-mix/mix.py \
  --once tagesschau --render-only

ls -lh "$HOME/.cache/echo-show-news/mix.png"
```

Erwartet: eine Zeile wie `TAGESSCHAU -> /home/.../mix.png image True` und eine
PNG-Datei mit 960×480. Die Datei kann mit einem Bildbetrachter geöffnet werden.

Weitere Quellen zum Testen:

```bash
.venv-show-mix/bin/python host/show-mix/mix.py --once filmstarts --render-only
.venv-show-mix/bin/python host/show-mix/mix.py --once wiki_image --render-only
.venv-show-mix/bin/python host/show-mix/mix.py --once dyk --render-only
```

### 4.4 Einmal wirklich senden

Jetzt den Show ansprechen. Der Schlüssel muss gesetzt sein; die IPs müssen stimmen.

```bash
.venv-show-mix/bin/python host/show-mix/mix.py --once tagesschau
```

Erwartet:

- Das Skript endet ohne Traceback.
- Der Show zeigt die Karte für 60 Sekunden.
- Danach kommt die Uhr zurück.

Wenn der Show nichts zeigt, aber das Skript erfolgreich endet, kann er die URL nicht
laden. Dann zuerst prüfen:

```bash
curl -I "http://$ECHO_SHOW_HOST:18081/mix.png"
```

Das muss `HTTP/1.0 200 OK` liefern. Vom Show aus muss dieselbe Adresse erreichbar sein;
Firewall-Regeln auf dem Host prüfen:

```bash
# Beispiel mit ufw: nur der Show darf den Port erreichen
sudo ufw allow from 192.168.1.50 to any port 18081 proto tcp
```

### 4.5 Als Userdienst einrichten

Die Unit im Repo ist eine Vorlage. Werte anpassen:

```bash
mkdir -p "$HOME/.config/systemd/user"
cp host/show-mix/echo-show-mix.service "$HOME/.config/systemd/user/"
```

Datei bearbeiten und mindestens ersetzen:

- `ECHO_SHOW_IP` → IP des Show
- `ECHO_SHOW_HOST` → IP des Hosts
- `ECHO_SHOW_KEY` → tatsächlicher Pfad zum `home-assistant.key`
- `ExecStart` → tatsächlicher Pfad zum Checkout und zur venv

Beispiel:

```ini
Environment=ECHO_SHOW_IP=192.168.1.50
Environment=ECHO_SHOW_HOST=192.168.1.10
Environment=ECHO_SHOW_KEY=%h/echo-dot-install/techo5/backups/<SERIAL>/home-assistant.key
Environment=ECHO_SHOW_MIX_PORT=18081
Environment=ECHO_SHOW_MIX_GAP=300
Environment=ECHO_SHOW_MIX_SECONDS=60
ExecStart=%h/echo-dot-jarvis/.venv-show-mix/bin/python %h/echo-dot-jarvis/host/show-mix/mix.py
```

Wichtig: `%h` wird von systemd durch das Home-Verzeichnis ersetzt. Keine Anführungszeichen
um `Environment=`-Werte, wenn sie nicht nötig sind.

Aktivieren:

```bash
systemctl --user daemon-reload
systemctl --user enable --now echo-show-mix.service
systemctl --user status echo-show-mix.service --no-pager
journalctl --user -u echo-show-mix.service -n 30 --no-pager
```

Damit der Dienst auch nach dem Ausloggen weiterläuft:

```bash
loginctl enable-linger "$USER"
```

`enable-linger` ist besonders auf Servern wichtig, auf denen niemand dauerhaft
eingeloggt ist. Ohne Lingering beendet systemd die User-Session beim Logout.

## 5. Einstellungen

Alle Werte werden über Umgebungsvariablen gesetzt:

| Variable | Standard | Bedeutung |
|---|---|---|
| `ECHO_SHOW_IP` | — (Pflicht) | IP/Hostname des Show |
| `ECHO_SHOW_HOST` | — (Pflicht) | IP/Hostname des Hosts, den der Show erreicht |
| `ECHO_SHOW_KEY` | — (Pflicht) | Pfad zum `home-assistant.key` (Noise-PSK) |
| `ECHO_SHOW_MIX_PORT` | `18081` | HTTP-Port für das PNG |
| `ECHO_SHOW_MIX_DIR` | `~/.cache/echo-show-news` | Ablage für `mix.png` und `seen.json` |
| `ECHO_SHOW_MIX_GAP` | `300` | Pause zwischen zwei Karten in Sekunden |
| `ECHO_SHOW_MIX_SECONDS` | `60` | Anzeigedauer einer Karte in Sekunden |
| `ECHO_SHOW_FONT` | automatisch | Pfad zur DejaVu-Sans-Datei |
| `ECHO_SHOW_FONT_BOLD` | automatisch | Pfad zur DejaVu-Sans-Bold-Datei |

Der Zyklus ist `GAP + SECONDS`: mit `300` und `60` sind das sechs Minuten, davon eine
Minute Karte. Wer „alle 10 Minuten“ will, setzt `GAP=540` (9 Minuten Uhr + 1 Minute Karte).

## 6. Quellen und Auswahl

Das Skript kennt 13 Quellen:

| Funktion | Anzeige | Quelle |
|---|---|---|
| `tagesschau` | TAGESSCHAU | `https://www.tagesschau.de/xml/rss2/` |
| `zdf` | ZDF HEUTE | `https://www.zdf.de/rss/zdf/nachrichten` |
| `spiegel` | SPIEGEL | `https://www.spiegel.de/schlagzeilen/index.rss` |
| `zeit` | DIE ZEIT | `https://newsfeed.zeit.de/index` |
| `taz` | TAZ | `https://taz.de/!p4608;rss/` |
| `sportschau` | SPORTSCHAU | `https://www.sportschau.de/xml/rss2/` |
| `filmstarts` | FILM & KINO | `https://www.filmstarts.de/rss/nachrichten.xml` |
| `moviepilot` | MOVIEPILOT | `https://www.moviepilot.de/rss/news` |
| `serienjunkies` | SERIEN | `https://www.serienjunkies.de/rss/news.xml` |
| `rezept` | REZEPT DES TAGES | `https://www.gutekueche.de/feed/tagesrezept` |
| `wiki_image` | BILD DES TAGES | Wikimedia-Featured-API, `de` |
| `dyk` | SCHON GEWUSST? | Wikimedia-Featured-API, `dyk` |
| `history` | WAS GESCHAH AM … | Wikimedia-Featured-API, `onthisday` |

Aus einem RSS-Eintrag werden verwendet:

- `title` als Überschrift,
- `description` als kurzer Text,
- das erste Bild aus `enclosure`, `media:content` oder `content:encoded`.

Der Text wird auf **maximal 3 Zeilen** bei 960×480 umbrochen. Wenn kein Bild gefunden
wird oder der Download scheitert, entsteht eine Textkarte mit farbigem Rand. Das ist
der Fallback; die Bilder sind der Normalfall.

### Keine Wiederholungen

`seen.json` speichert die Kennungen der bereits gezeigten Meldungen. Bei jeder Runde:

1. Quelle zufällig wählen, aber nicht dieselbe wie beim letzten Mal.
2. Im Feed von oben nach unten die erste Meldung nehmen, deren Kennung **nicht** in
   `seen.json` steht. Dadurch wird die aktuelle Meldung genommen, nicht ein altes
   Archivstück.
3. Nach erfolgreichem Senden die Kennung speichern.

Wenn alle Quellen nur noch Bekanntes liefern, wird die Liste nach 40 Fehlversuchen
geleert und neu begonnen. `seen.json` wird bei mehr als 20.000 Einträgen auf die
letzten 15.000 gekürzt. Das ist nur eine Notbremse; die Datei bleibt klein.

## 7. Wie die Karte entsteht

- Format: **960×480** PNG, passend zum Show im Querformat.
- Bild: `cover`-Zuschnitt (füllt die Fläche, schneidet Ränder ab, verzerrt nicht).
- Unten: dunkler Verlauf für die Lesbarkeit, darüber Überschrift und Text.
- Oben links: farbiger Streifen mit dem Quellenlabel.
- Oben rechts: Uhrzeit `HH:MM` beim Rendern.
- Keine separaten Ebenen, kein HTML: **alles ist ein einziges Bild**.

Die Uhrzeit ist bewusst eingebrannt. Bei 60 Sekunden Anzeige stimmt sie beim Erscheinen
auf die Minute; sie läuft nicht weiter. Eine Live-Uhr wäre nur mit einer Webseite im
Browser möglich.

## 8. Dateien und Aufräumen

Im Standardverzeichnis `~/.cache/echo-show-news/`:

| Datei | Inhalt | Wächst? |
|---|---|---|
| `mix.png` | die aktuelle Karte | nein, wird überschrieben |
| `seen.json` | Kennungen bereits gezeigter Meldungen | langsam, gekappt |

Quellbilder werden nur im Arbeitsspeicher verarbeitet (`io.BytesIO`) und nicht als
Dateien gespeichert. Es sammeln sich also keine Bilddateien an. Der Show speichert die
Karte nicht dauerhaft; er lädt sie und zeigt sie an.

## 9. Prüfen und abnehmen

```bash
# Dienst läuft?
systemctl --user is-active echo-show-mix.service
systemctl --user status echo-show-mix.service --no-pager

# Port offen?
ss -lnt | grep 18081

# Bild per HTTP erreichbar?
curl -I "http://$ECHO_SHOW_HOST:18081/mix.png"

# Letzte Runden im Log?
journalctl --user -u echo-show-mix.service -n 20 --no-pager
```

Erwartete Logzeilen:

```text
2026-12-11T17:16:23 FILM & KINO seen 5
```

oder bei Fehlern:

```text
cycle failed: ...
```

Abnahme:

- [ ] `--once <quelle> --render-only` erzeugt ein PNG mit 960×480.
- [ ] `--once <quelle>` zeigt die Karte für 60 Sekunden am Show.
- [ ] Nach 60 Sekunden kommt die Uhr zurück.
- [ ] Nach `GAP` Sekunden erscheint die nächste Karte.
- [ ] Zwei aufeinanderfolgende Karten sind nicht dieselbe Meldung.
- [ ] Die Uhrzeit oben rechts ist beim Erscheinen plausibel.
- [ ] Nach einem Neustart des Hosts läuft der Dienst wieder (`enable` + Lingering).

## 10. Fehler und sichere nächste Schritte

| Symptom | Ursache / nächster Schritt |
|---|---|
| `ECHO_SHOW_IP, ECHO_SHOW_HOST und ECHO_SHOW_KEY müssen gesetzt sein` | Umgebungsvariablen fehlen; Unit/Shell prüfen |
| `notify_picture` nicht gefunden | Falsche Show-Firmware oder falscher Dienstname; `list_entities_services()` prüfen |
| Verbindung zu `6053` scheitert | Show offline, falsche IP, falscher PSK oder Port blockiert |
| Skript sendet, Show bleibt bei der Uhr | Show kann `http://<HOST>:18081/mix.png` nicht laden; Firewall/URL prüfen |
| PNG schwarz/leer | Bilddownload fehlgeschlagen; Quell-URL und Internet prüfen |
| `DejaVu-Schrift fehlt` | `fonts-dejavu-core` installieren oder Font-Variablen setzen |
| Karte erscheint, aber Text ist abgeschnitten | Quelle liefert zu langen Text; das Skript kürzt bereits auf 3 Zeilen |
| Dienst startet nach Logout nicht mehr | `loginctl enable-linger "$USER"` |
| „Alle Meldungen gesehen“ | `seen.json` wird nach 40 Fehlversuchen geleert; sonst Datei bewusst löschen |
| Uhrzeit wirkt veraltet | Karte steht länger als 60 s; `SECONDS` prüfen oder Uhr nicht als Live-Uhr erwarten |

Keine Firmware ändern, nur weil die Karte nicht erscheint. Zuerst Host-Dienst, URL,
Firewall und PSK prüfen.

## 11. Klickbare Karten: warum das hier nicht geht

`notify_picture` ist ein Bild-Benachrichtigungsdienst. Er hat:

- keine Links,
- keine klickbaren Bereiche,
- keinen Callback „mittig getippt“,
- nur „Tippen schließt“ und „`seconds` abgelaufen“.

`notify_buttons` wäre eine Textkarte mit bis zu drei Buttons. Ein Tipp feuert das
Home-Assistant-Event `esphome.techo5_notification`; ohne Home Assistant gibt es keinen
Empfänger. Ein Host-Skript kann dieses Event nicht zuverlässig abonnieren, weil das
Gerät dafür keine passende Event-Entität über die ESPHome-API anbietet.

Für echte Links:

1. TECHO5-Browser-Add-on installieren (Chromium fullscreen).
2. Eine lokale HTML-Seite bauen, die dieselben Karten als `<a href="…">` rendert.
3. Den Browser auf diese Seite zeigen.

Dann funktionieren Tippen und Öffnen wie im Browser. Das ist ein eigener Ausbau und
nicht Teil dieses Skripts. Der Vorteil der PNG-Lösung ist: kein Add-on, kein Browser,
kein HA, geringer Speicherbedarf.

## 12. Sicherheit und Grenzen

- `home-assistant.key` ist ein Geräteschlüssel. Nicht committen, nicht in Berichte
  kopieren, nicht in Screenshots zeigen.
- Der HTTP-Server liefert nur Dateien aus `ECHO_SHOW_MIX_DIR`; er ist nicht für das
  offene Internet gedacht.
- Der Show sollte im vertrauenswürdigen LAN bleiben. Ports `6053` und `18081` nicht
  ins Internet weiterleiten.
- RSS/API-Inhalte sind fremde Daten. Das Skript rendert nur Text und Bilder; es führt
  keine Inhalte aus.
- Die Quellen können sich ändern. FAZ wurde im Aufbau wegen HTTP-Fehlern entfernt;
  Kicker/Sport1 (403), Fernsehserien/Spektrum/GEO (404) und Wissenschaft/Postillon
  (kein Bild) wurden nicht übernommen. Bei Bedarf Quellen einzeln testen und
  fehlertolerante Funktionen ergänzen.

## 13. Quellen für die nächste KI

- TECHO5-Show-Doku: <https://github.com/HuskerMinion/techo5>
- Add-on-Katalog: <https://github.com/HuskerMinion/techo5-addons>
- Browser-Add-on: <https://github.com/HuskerMinion/techo5-browser>
- `notify_picture`/Benachrichtigungen: TECHO5-`docs/actions.md`
- Python-ESPHome-Client: <https://github.com/esphome/aioesphomeapi>
- Bildverarbeitung: <https://python-pillow.org/>

Diese Anleitung beschreibt den am 2026-12-11 laufenden Aufbau. Sie behauptet keine
allgemeine Verfügbarkeit der Feeds und keine klickbaren Karten. Wer den Aufbau
ändert, prüft die Abnahmeliste erneut.
