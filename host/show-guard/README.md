# Echo Show: gemeinsamer Live-Filter und getrennte Geräteprofile

Option für CHECKERS und CRONOS im Direktmodus. **Ersetzt** den bisherigen
Show-Onset-Empfänger und sein Add-on, nicht parallel installieren. Dot und
XiaoZhi behalten ihre eigenen Audiowege. Keine OpenClaw-Patches. Vorher
[Grundinstallation](../../docs/START-HERE.md), direkte Sprache und
[Panel](../../docs/show-panel.md) einzeln prüfen. Kein automatisches Upgrade:
`install.sh` verweigert ein vorhandenes Add-on. Vor einer Migration dessen
Verzeichnis, UID, Einstellungen, Dienst und Konfiguration privat sichern.

## Datenweg

Weckwort lokal → aktiver Hörvorgang → `jarvis-onset` → TLS:18447 → `guard.py`
→ Wyoming Parakeet auf 127.0.0.1:10302. Nur Voice-Turn-Frames ohne laufende
Lautsprecherwiedergabe. 16 kHz, Mono, PCM16; Entscheidung nach je fünf Sekunden,
maximal zwölf Blöcke. Der Filter unterscheidet Sprachmuster, nicht Sprecher oder
physische TV-Geräte. Bei einem Fehler oder Überschreiten von 1,5 s keine
Abbruchentscheidung. `receiver.py` setzt nur zeitlich passende Ereignisse um.
Der finale Direktmodus transkribiert die vollständige Äußerung separat. Das
spart eine Modellinstanz, nicht sämtliche doppelten Rechenschritte. Keine
Transkriptprotokollierung in der eingesetzten Wyoming-Instanz zulassen.

## Installation (Linux, systemd --user)

1. Aus diesem Verzeichnis arbeiten. Eigene geschützte Laufzeitablage außerhalb
   des Repositories anlegen. `GUARD_BIND` ist die LAN-Adresse des Hosts, `DNS`
   ein von beiden Shows auflösbarer Name für genau diesen Host. Nur im privaten
   Netz betreiben; Firewall auf eigene Geräte begrenzen. Python ≥3.11 mit
   `wyoming` bzw. `aioesphomeapi` aus der Grundinstallation verwenden.

   ```bash
   umask 077
   R="$HOME/.config/jarvis-guard"; mkdir -p "$R"
   test ! -e "$R/client.secret" && test ! -e "$R/server.key" && test ! -e "$R/server.crt" || exit 1
   openssl rand -hex 32 | tr -d '\n' > "$R/client.secret"
   openssl req -x509 -newkey rsa:3072 -nodes -days 365 -subj "/CN=${DNS:?}" -addext "subjectAltName=DNS:$DNS" -keyout "$R/server.key" -out "$R/server.crt"
   package=$(./build.sh "$TECHO5_CHECKOUT" "$DNS")
   ```

   Build-Pin siehe `build.sh`. Gemeinsames Filtergeheimnis für vertrauenswürdige
   Shows, nicht der Geräte-Bearer. Zertifikat vor Ablauf auf allen Teilnehmern
   erneuern. Der private TLS-Schlüssel bleibt ausschließlich auf dem Host.
2. Im Dienst `WorkingDirectory` auf `$R` setzen und `GUARD_BIND` explizit
   konfigurieren. Als Programm den absoluten Python-Pfad der Wyoming-Umgebung
   mit `-Bu /absoluter/pfad/guard.py` verwenden. `Restart=on-failure`,
   `UMask=0077`. Erst prüfen: `(cd "$R" && "$WYOMING_PY" "$GUARD_DIR/test_guard.py")`.
   Dann genau einen Filter starten. Keine weitere Parakeet-Kopie nötig.
3. Nur mit Zustimmung zu Mikrofon und Daemon-Neustart, nach serieller
   Geräteprüfung und mit bekanntem SSH-Hostschlüssel auf einem Show ohne Onset:

   ```bash
   ./install.sh --consent-mic-and-restart "$SHOW_IP" "$SSH_KEY" "$package" "$R"
   ```

   Pro Show einmal `receiver.py show` aus der API-Umgebung mit `ECHO_SHOW_IP`
   und `ECHO_SHOW_KEY` (absoluter Pfad zur individuellen HA-Key-Datei) starten.
   `Restart=always`, `RestartSec=8`. Erst nach `verified` und stabiler Verbindung
   den separaten Keepalive deaktivieren. Der Client sendet selbst Pings.
   Für einen zeitweise abgeschalteten Dot optional `dot_wait.py <Dot-IP>` im
   Arbeitsverzeichnis des **bestehenden Dot-Empfängers** statt dessen Direktstart
   verwenden. Wartet bis zu 60 s zwischen Versuchen und startet `receiver.py dot`;
   nicht den hier mitgelieferten Show-Empfänger für den Dot verwenden.

## Zwei Shows am selben Host

`server.py` ist ein alternatives Zwei-Port-Relay, nicht zusätzlich zum alten
Relay starten. Die Grundinstallation mit lokalem Resolver, Gateway-HTTPS und
Geräte-Keys bleibt Voraussetzung. Profile siehe `profiles` und `create()`:

- `~/.config/echo-dot-jarvis/proxy.json`: `echo-dot-2`, `echo-show-5`;
  lokales Panel 18094, Zustand `echo-show-news`.
- `~/.config/echo-show2/proxy.json`: `echo-show-5-2`; lokales Panel 18104,
  Zustand `echo-show2-news`. Eigene `bind`, `port`, `device_tokens` wie im
  ersten Profil; keine wiederverwendeten Schlüssel, Modus 0600. Die beiden
  Show-IDs an die eigenen Geräte anpassen, auch in `silent_show` und der
  Raum- und Gruppenverwaltung. Eigenes Panel-Event-Ziel, Cache, Bildzustand,
  Geräte-Haltezeitdatei und ESPHome-Key je Show konfigurieren. Dienstvorlagen und Profilvariablen siehe unten. Die Direktmodus-HTTP-Ports sind
  unverschlüsselt, nur in isoliertem LAN erreichbar machen.

## Abnahme und Rückweg

Beide gültigen und vertauschten Keys prüfen (200/401), Bildstatus je Show,
Raumauflösung im Dry-Run, zwei parallele Sprachproben, lange Nachfrage, Stille,
Hintergrundsatz und echten Sprachbefehl am Gerät testen. Kein Schaltversuch
nur zum Test der Berechtigung. Bei Fehlern neue Dienste stoppen, vorherige
Units, Geräteprofile und gesichertes Add-on samt UID wiederherstellen und die
vorherigen Empfänger starten. Das Ende eines Streams darf keine Aktion auslösen.

## Dienstvorlagen für zwei Shows

Aus `host/show-guard` nach der Grundinstallation, mit Python ≥3.11:

```bash
D="$HOME/.local/share/jarvis-guard"
R="$HOME/.config/jarvis-guard"
mkdir -p "$D/show-panel" "$R" "$HOME/.config/systemd/user"
cp guard.py receiver.py server.py test_guard.py speech_test.py "$D/"
cp ../show-panel/*.py "$D/show-panel/"
python3 -m venv "$D/venv"
"$D/venv/bin/python" -m pip install wyoming -r ../show-panel/requirements.txt
cp jarvis-*.service "$HOME/.config/systemd/user/"
systemctl --user daemon-reload
```

Vorhandene Units nicht überschreiben. In `filter.env` unter `$R` nur
`GUARD_BIND=<LAN-IP des Hosts>` setzen. Daneben `show1.env` und `show2.env`
anlegen (Modus 0600, absolute Pfade, keine Shell-Expansion). Beispiel für
Show 2; Platzhalter ersetzen. Die Panel-Konfiguration auf dem Show muss
`event_url=http://<Host>:18101/event` und denselben zufälligen `token` wie
die lokale Token-Datei enthalten. Nicht das Filtergeheimnis verwenden.

```ini
ECHO_SHOW_IP=<Show-IP>
ECHO_SHOW_HOST=<Host-IP>
ECHO_SHOW_KEY=<absoluter Pfad zur HA-Key-Datei>
ECHO_PANEL_BIND=<Host-IP>
ECHO_PANEL_TOKEN_FILE=<absoluter Pfad zur Panel-Token-Datei>
ECHO_PANEL_EVENT_PORT=18101
ECHO_DEVICE_EVENT_PORT=18104
ECHO_DEVICE_EVENT=http://127.0.0.1:18104/event
ECHO_DEVICE_BIND=127.0.0.1
DEVICE_DISPLAY_URL=http://127.0.0.1:18104/show
ECHO_PANEL_TMP=<eigener privater Ordner für Show 2>
ECHO_SHOW_MIX_DIR=<eigener Cache-Ordner für Show 2>
ECHO_IMAGES_STATE=<Home>/.local/state/echo-show2-news/images.state
IOBROKER_URL=http://<ioBroker-Host>:8087
```

Für Show 1 eigene IP, Schlüssel, Token und Verzeichnisse, 18091 statt 18101,
18094 statt 18104, `echo-show-news` statt `echo-show2-news`. Verzeichnisse
vorher anlegen. Die Vorlagen ersetzen entsprechende alte Units. Erst nach
Konfiguration und Sicherung der alten Dienste starten:

```bash
systemctl --user enable --now jarvis-filter.service jarvis-multi-relay.service
for id in show1 show2; do
  systemctl --user enable --now "jarvis-receiver@$id" "jarvis-cards@$id" "jarvis-device@$id"
done
```

`test_guard.py` verwendet einen temporären lokalen TLS-Port und Parakeet.
`speech_test.py` braucht zusätzlich FFmpeg und Piper auf 127.0.0.1:10201.
Im Verzeichnis `$R` ausführen, nur bei freiem Sprachweg. Für den Test gegen
den laufenden Filter `GUARD_HOST` auf den Zertifikatsnamen setzen und `live`
als Argument ergänzen. Die synthetische Sprache geht nur an den Filter, nicht
an den Schaltweg. Diese Tests ersetzen keine Mikrofonprobe.

## Originales Hey Jarvis

Das Filter-Add-on benötigt **kein** personalisiertes Wakeword. Bei TECHO5
v1.6.78 liegen die Originale `hey_jarvis.tflite` und `hey_jarvis.json` unter
`/usr/share/techo5/models/`. Mit `/data/misc/techo5/models/` per SHA-256
vergleichen. Vor einem Rückwechsel die persönlichen Dateien lokal sichern,
bei angehaltenem Daemon nur die abweichenden Dateien durch die Originale der
eigenen Firmware ersetzen, Hold freigeben und die neue Meldung `wake word
ready slot=1 id=hey_jarvis` sowie Prüfsummen kontrollieren. Keine persönlichen
Aufnahmen, Modelle oder Schlüssel ins Repository legen.

## Echo Show 8 (Crown) als weiteres Gerät

Für den Show 8 eine eigene Instanz wie für Show 2 einrichten: eigene
Geräte-ID, Schlüssel, freie Ports, Cache- und Zustandsverzeichnisse verwenden.
In der Datei `~/.config/jarvis-guard/show8.env` zusätzlich
`ECHO_SHOW_FORMAT=1280x800` setzen und
`systemctl --user restart jarvis-cards@show8.service` ausführen.
Ohne diese Variable bleiben Show-5-Karten bei 960 × 480 Pixeln.

Der Sprachserver liest optional `~/.config/jarvis-relay/profiles.json`.
Die Liste ersetzt die beiden Standardprofile vollständig (1–8 Profile).
Die bisherigen Einträge aus DEFAULT_PROFILES in server.py mit absoluten
Pfaden übernehmen und z. B. folgenden Eintrag ergänzen:

```json
["/home/USER/.config/echo-show8/proxy.json", "http://127.0.0.1:18114",
 "/home/USER/.local/state/echo-show8-news/images.state",
 "/home/USER/.local/state/echo-show8-relay/latency.jsonl", ["echo-show-8"]]
```

USER, Panel-Adresse und Geräte-ID anpassen. Die IDs müssen genau den
Schlüsseln von device_tokens der jeweiligen proxy.json entsprechen.
Nach dem Neustart von jarvis-multi-relay.service je Gerät die eigene
Anmeldung und die Ablehnung fremder Schlüssel testen.
