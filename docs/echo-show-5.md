> [Echo Show 5 Gen 1 + 2: Amazon-„Computer“, TECHO5 v1.6.83 und Abnahme](show-computer.md)

# Echo Show 5 (1. Generation / CHECKERS) → Jarvis, ohne Home Assistant

**Abschluss:** [Pflichtliste für jedes vorhandene Gerät](START-HERE.md#pflichtliste) vollständig abarbeiten.

Stand: **11. Dezember 2026**. Diese Anleitung ergänzt die Dot-Anleitung, ersetzt sie
nicht. Sie beschreibt den tatsächlich installierten Show und die dazu geprüften
Quellen. **Nicht auf Show 5 Gen 2/3 oder Dot übertragen.**

## 0. Ziel, Grenzen und Begriffe

- **TECHO5** ersetzt Fire OS. Alexa/Amazon sind danach nicht der Sprachdienst.
- **amonet** entsperrt den Bootloader und installiert **TWRP** (Recovery).
- **LineageOS** liefert hier nur passende WLAN-/Bluetooth-Treiber. Es wird nicht gestartet.
- **Wyoming STT** wandelt Audio auf dem Linux-Host in Text um.
- **Relay** nimmt Text vom Show entgegen und gibt ihn an OpenClaw oder einen lokalen Resolver.
- **Piper TTS** macht auf dem Host aus der Antwort Audio. Der Show spielt es ab.
- **A/B** sind TECHO5-Systemplätze; die Einstellungen liegen separat auf `/data`.

Dies ist keine risikofreie, offizielle Amazon-Prozedur. Der Unlock schreibt kritische
Bereiche; die Installation aus TWRP **formatiert userdata**. Alte Nutzerdaten gehen
verloren. Kein Anspruch auf Relock oder eine garantierte Rückkehr zum Werkszustand.
Die folgenden Befehle sind zum Nachbauen gedacht, nicht als Auftrag an eine KI,
unaufgefordert Geräte zu flashen.

**Abbrechen** bei falschem Board, nicht unterstütztem Bootloader, beschädigtem Archiv,
fehlendem Backup, Signaturfehler oder instabiler Strom-/USB-Verbindung. Keine
Schutzprüfungen mit `--any-unlock`, eigenen Images oder geänderten Skripten umgehen.

## 1. Was vorher vorhanden sein muss

1. Echo Show 5 **2019 / 1. Gen**, Label **H23K37**; entscheidend ist zusätzlich
   `fastboot getvar product = CHECKERS`.
2. Originalnetzteil und USB-Datenkabel. Der Show bleibt während des Flashens am
   Netzteil **und** am PC. Andere adb-/Fastboot-Geräte abziehen: das amonet-Skript
   benutzt intern Fastboot ohne individuelle Seriennummer.
3. Linux-PC mit Bash, Python 3, Git, `unzip`, `sha256sum`, adb und fastboot.
   Netz für Downloads; Fire OS selbst bis zum Unlock offline halten (OTA-Risiko).
4. Mehrere GB freier Speicher, zusätzlich genug Platz für persönliche Vollbackups.
5. Für den Sprachbetrieb: Host-IP, Show-IP, Wyoming-STT/TTS und ein funktionierender
   OpenClaw-Relay. Neueinrichtung: [Host-Dienste](host-services.md),
   [Relay](../relay/README.md), [Gesamtsystem](ecosystem.md).
6. Eine Person am Gerät für Fastboot-Tasten und Freigabe der Einrichtungsseite.

Platzhalter überall ersetzen: `<SERIAL>` aus `fastboot devices`, `<HOST-IP>` ist der
Sprachserver, `<SHOW-IP>` der Show. `127.0.0.1` auf dem Show wäre **der Show selbst**.
Keine IP, Seriennummer oder Passphrase aus fremden Installationen übernehmen.

## 2. Getestete Dateien und Quellen

| Bestandteil | Getesteter Stand / Quelle |
|---|---|
| Unlock-Kit | **amonet-checkers-v2.0.2.zip** |
| Maßgeblicher Unlock-Thread | https://xdaforums.com/t/unlock-root-twrp-unbrick-amazon-echo-show-5-1st-gen-2019-checkers.4762900/ |
| Damaliger Direktdownload | https://xdaforums.com/attachments/amonet-checkers-v2-0-2-zip.6404631/?hash=8579db60735d565ab8c47134c7bb8d06 |
| LineageOS | **lineage-18.1-20260904-UNOFFICIAL-checkers.zip**, Release [checkers-v0.7](https://github.com/amazon-oss/releases/releases/tag/lineage-18.1-checkers-v0.7) |
| Installer | [HuskerMinion/techo5](https://github.com/HuskerMinion/techo5), geprüfter Checkout `b212b1c0864bac2e60b3f6b02abd69bd7033fa8d` |
| Installierte Firmware | **TECHO5 v1.6.72**, Daemon `8173d3e`, Rootfs gebaut 2026-12-10 |
| Boot-Image | `techo5-boot-checkers-v1.6.72.img`, durch Installer gegen signiertes Manifest geprüft |
| Android-Werkzeuge | https://developer.android.com/tools/releases/platform-tools |

SHA-256 der hier verwendeten ZIP-Dateien (lokal erneut geprüft):

```text
4d047f4045fb6c9954076a3721a7a48e9a37a7d679bac97e326d7bf987bf0cc9  amonet-checkers-v2.0.2.zip
785fa643fd68b2e6f6f02d96a2da58373c6a577b92a27cf6cec69603bb94068e  lineage-18.1-20260904-UNOFFICIAL-checkers.zip
```

```bash
cd ~/Downloads
sha256sum amonet-checkers-v2.0.2.zip lineage-18.1-20260904-UNOFFICIAL-checkers.zip
unzip -t amonet-checkers-v2.0.2.zip
unzip -t lineage-18.1-20260904-UNOFFICIAL-checkers.zip
```

Die Hashes dokumentieren die verwendeten Dateien, nicht eine unabhängige
Signatur des amonet-Autors. Bei abweichenden Bytes zuerst Herkunft/Release klären.
Im XDA-Eröffnungspost aktuelle Warnungen lesen: nicht allein vom Versionsdatum
oder einem alten Chat auf Exploit-Kompatibilität schließen.

**Download hängt an „Hold tight“ / HTTP 403?** Im beobachteten Fall scheiterten curl
und ein Headless-Browser an bunny.net, während ein sichtbarer Desktop-Chrome den
Download schaffte. Den Link in dessen Adresszeile öffnen, Abschluss in Downloads
prüfen, dann Größe, Hash und ZIP-Test. Kein Beweis für eine generelle IP-Sperre,
kein Grund, OpenClaw-Sicherheitsregeln abzuschalten. Eine echte Website-Challenge
und eine Tool-/Ausführungsberechtigung sind zwei verschiedene Fehlerquellen.

Das reine amonet-Quellrepo ersetzt **nicht** das Release-ZIP mit den `bin/`-Images.
Die LineageOS-Build vom **2026-09-04** ist absichtlich gepinnt: der geprüfte Installer
verlangt Kernel `4.9.337-g8d928c5176cc`; neuere LineageOS-Builds sind nicht automatisch
kompatibel. Keinesfalls ein Biscuit-/Cronos-Kit für CHECKERS benutzen.

## 3. Gerät identifizieren – noch nichts schreiben

Show einschalten und **Volume Down + Volume Up + Mute** zusammen halten, bis
`=> FASTBOOT mode` erscheint (gemäß amonet-Anleitung). Dann:

```bash
fastboot devices
# SERIAL im folgenden Beispiel durch den tatsächlich gelesenen Wert ersetzen:
SERIAL='<SERIAL>'
fastboot -s "$SERIAL" getvar product
fastboot -s "$SERIAL" getvar unlock_status
fastboot -s "$SERIAL" getvar lk_build_desc
```

Beim hier erfolgreich installierten Gerät waren es:

```text
product: CHECKERS
unlock_status: false
lk_build_desc: 44072a3-20240709_170103
preloader: 79a3b50-20231019_082513
```

Im entpackten Kit `amonet/profile.sh` steht exakt:

```bash
IMAGE_MAP["44072a3-20240709_170103"]="bin/fastbrick-20240709.img"
```

**Exakten Build abgleichen, nicht nur das Jahr.** Der Thread warnt vor dem Patch in
Fire OS 6575.1 / NS65751/8848. Das installierte Betriebssystem ist nicht allein durch
`lk_build_desc` bestimmt. „Bootloader von 2024“ bedeutet daher nicht automatisch
„jedes Gerät ist sicher entsperrbar“. Hier sind Board, Payload-Zuordnung und der
anschließend erfolgreiche Unlock die Belege. Bei anderem Stand neue Prüfung am
Upstream durchführen, nicht experimentieren oder blind downgraden.

## 4. Unlock – erster schreibender Schritt

Erst nach ausdrücklicher Freigabe, passendem Kit und Prüfung oben:

```bash
mkdir -p ~/echo-show-install/amonet-checkers
unzip ~/Downloads/amonet-checkers-v2.0.2.zip -d ~/echo-show-install/amonet-checkers
cd ~/echo-show-install/amonet-checkers/amonet
TERM=xterm-256color bash ./fastbrick.sh
```

Die Rückfrage im Skript bewusst bestätigen. Interaktiv arbeiten statt automatisch
`YES` zu pipen. `TERM` verhindert den beobachteten Abbruch von `clear` in einer
Umgebung ohne Terminalvariable. Strom und USB nicht trennen.

Erfolgsmeldung: `Exploit most likely successful!`. Das allein reicht nicht:

```bash
adb devices -l
adb -s "$SERIAL" get-state
```

Erwartet: Zielgerät im Zustand **recovery**, hier TWRP **3.7.0_9-0**.
TWRP-Sprachauswahl ist nicht die Sprache der späteren Firmware. Nicht parallel am
Display wipen, rebooten oder Installationen starten.

## 5. Backup und USB-Berechtigung

Der TECHO5-Installer sichert beim echten Lauf vor der Löschbestätigung die kleinen
Partitionen nach `backups/<SERIAL>/partitions/` und prüft deren Größen. Später sichert
er das LineageOS-Boot-Image und den Vendor-Baum.

**Das ist kein vollständiges Fire-OS-/Nutzerdaten-Backup.** Für eine vollständige
Rücksicherung vorher in TWRP die verfügbaren System-/Boot-/Vendor-/Data-Bereiche
sichern und auf den PC exportieren. Umfang hängt vom Partitionslayout ab. Keine
blind kopierten `dd`-Restore-Befehle verwenden. Unser belegter Lauf bestätigt die
Installer-Partitionsbackups, nicht ein vollständiges Stock-TWRP-Backup des Shows.

Backups außerhalb öffentlicher Repos verwahren, verschlüsselt/offline duplizieren.
Prüfsummen erstellen und später erneut prüfen; das sichert Integrität, nicht die
Vollständigkeit oder Wiederherstellbarkeit:

```bash
# Nach dem Backup, mit dem tatsächlich verwendeten Backup-Pfad:
cd /privater/pfad/zum/backup
find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
sha256sum -c SHA256SUMS
```

Der Installer wechselt später von adb zur USB-Seriellkonsole. Vorher prüfen:

```bash
id
ls -l /dev/ttyACM* 2>/dev/null
```

Unter Debian/Ubuntu meist Gruppe `dialout`, unter Arch/CachyOS häufig `uucp`.
Mit Admin-Freigabe in die tatsächlich passende Gruppe aufnehmen und neu anmelden.
Keine feste UID/GID eines anderen Hosts übernehmen. ModemManager kann die Konsole
belegen; nur falls vorhanden und störend, nach Upstream-Anleitung vorübergehend
stoppen und anschließend dessen vorherigen Zustand wiederherstellen.

## 6. TECHO5 aus TWRP installieren

Die folgenden v1.6.72-Beispiele dokumentieren die Erstinstallation.
Für Abschnitt 9 ist der spätere **Originalstand v1.6.74 (3fe070e)** getestet.
Vor dem Add-on die laufende Version prüfen; bei älterem Stand das reguläre
signierte Update mit dem Besitzer abstimmen, nicht erneut flashen oder
einen neueren Stand ungeprüft zurücksetzen.

Bestehenden Checkout wiederverwenden. Nur bei einer **neuen Installation ohne
Checkout**:

```bash
cd ~/echo-show-install
git clone https://github.com/HuskerMinion/techo5.git
cd techo5
git checkout b212b1c0864bac2e60b3f6b02abd69bd7033fa8d
python3 tools/install-show.py --help
```

In einem bereits veränderten Checkout nicht blind auschecken oder Änderungen
überschreiben. Der Commit pinnt den Installer; `--release` pinnt die Firmware.

Vorprüfung (schreibt keine Firmware, erstellt in diesem Pfad noch keine
Partitionsbackups):

```bash
python3 tools/install-show.py \
  --serial "$SERIAL" --name 'Jarvis Show' --release v1.6.72 \
  --lineage-zip ~/Downloads/lineage-18.1-20260904-UNOFFICIAL-checkers.zip \
  --dry-run
```

Dann derselbe Befehl **ohne `--dry-run`**, mit interaktiver Löschbestätigung:

```bash
python3 tools/install-show.py \
  --serial "$SERIAL" --name 'Jarvis Show' --release v1.6.72 \
  --lineage-zip ~/Downloads/lineage-18.1-20260904-UNOFFICIAL-checkers.zip
```

Für WLAN-Konfiguration bereits beim Installieren hier `--wifi '<SSID>'` ergänzen: Passphrase wird abgefragt.
`--ssh-key ~/.ssh/<eigener-key>.pub` installiert einen vorhandenen **öffentlichen**
Schlüssel. Privater Schlüssel und WLAN-Passphrase gehören nicht in Git, Chatlogs
oder Befehlsargumente. `--wifi-passphrase-file` ist für sichere externe Dateien
vorgesehen. Das im historischen automatisierten Lauf verwendete `--force` überspringt
nur die Rückfrage; für neue Nachbauten ist die bewusste Bestätigung vorzuziehen.

Der Ablauf kann minutenlang still sein:

1. Release/Boot-Image gegen signiertes Manifest prüfen.
2. Kleine Partitionen sichern, danach userdata formatieren.
3. Gepinntes LineageOS in TWRP installieren, **nicht booten**.
4. Kernel-/WLAN-Treiber-Kompatibilität prüfen.
5. Rootfs auf das Gerät übertragen, Boot-Image schreiben, Rescue starten.
6. Vendor-Baum sichern, Slot-Store erstellen, Release in Slot a entpacken.
7. Namen/Schlüssel setzen, TECHO5 booten und auf laufenden Daemon warten.

Beleg aus dem erfolgreichen Installationslauf, ohne Gerätekennungen/Schlüssel:

```text
LineageOS installed from TWRP (not started)
Wi-Fi driver built for kernel 4.9.337-g8d928c5176cc
slot a: trial 3 — techo5 rootfs v1.6.72 ... daemon echod version v1.6.72 (8173d3e ...)
Done. 'Echo Show 5' runs TECHO5 v1.6.72 from slot a
```

Der Slot wird nach fünf gesunden Minuten automatisch bestätigt. Mindestens so lange
am Strom lassen, danach `slotctl status` prüfen. Ein `good`-Slot ist **nicht** gegen
spätere Schäden oder Stromausfälle „immun“. Der Installer gibt einen HA-Key aus,
auch wenn HA nicht genutzt wird: privat verwahren, nicht veröffentlichen.

## 7. Ersteinrichtung ohne Home Assistant

Am Display WLAN, Zeitzone/Uhrzeit, Gerätename und Raum setzen; **„Alleine“** bzw.
Standalone wählen. Es wird keine Home-Assistant-Instanz benötigt.

**WLAN geht auch per USB**, falls beim Flashen nicht provisioniert:

```bash
# Im oben gepinnten TECHO5-Checkout; Show muss laufen und USB angeschlossen sein:
python3 tools/show-wifi.py '<SSID>' --serial "$SERIAL"
```

Das Tool fragt die Passphrase ab, **ersetzt die gespeicherten WLAN-Netze und startet
den Show neu**. Nicht auf einem bereits korrekt verbundenen Gerät unnötig ausführen.
Die frühere Behauptung „WLAN geht ausschließlich am Display“ war falsch.

IP am Display/Router lesen, DHCP-Reservierung einrichten. Für den folgenden Schritt
muss der Show den Host über dessen LAN-IP erreichen können.

## 8. Sprach-Backend über die freigegebene Setup-Seite

1. Am Show Einstellungen öffnen und die Einrichtungs-/Setup-Seite aktivieren.
2. Browser: `http://<SHOW-IP>:8181/`; gegebenenfalls dem Link nach `/setup` folgen.
   Die konkrete Einstiegseite darf je Firmware variieren.
3. **„Um Zugang bitten / Ask to be let in“** klicken.
4. Innerhalb der angezeigten Frist am **Show** auf **„Erlauben / Allow“** tippen.
5. In **derselben Browser-Sitzung** Einstellungen setzen und speichern.

Ein lesbares Formular oder HTTP 200 beweist noch keine Schreibfreigabe. 403 beim
Speichern kann eine fehlende/abgelaufene Freigabe oder falsche Session bedeuten.
Dann mit derselben Sitzung neu anfragen, nicht Sicherheitsprüfungen umgehen.
Die damalige Formularautomatisierung verwendete `/setup/wait`, anschließend
`/setup/save` und den frischen Formular-`token` mit demselben Cookie-Jar. Das ist
**keine stabile öffentliche API**: aktuelle Formularfelder zuerst lesen, keine
Cookies/CSRF-Tokens in ein Repo kopieren. Der Browserweg ist für Nachbauten einfacher.

### Werte

| Feld | Einzutragender Wert |
|---|---|
| Sprachmodus | Speech and a chat model, directly / direkt |
| STT | `<HOST-IP>:10302` (Wyoming, kein `http://`) |
| Sprache | `de` |
| TTS | `<HOST-IP>:10201` |
| Stimme | `de_DE-kerstin-low` |
| Chat-Basis-URL | `http://<HOST-IP>:18791/v1` |
| Modell | `openclaw/voice` (Agent muss existieren) |
| Key | eigenes **Relay-Geräte-Token**, niemals Gateway-Owner-Token |
| Prompt | kurz, Deutsch, Aktionen nur nach bestätigtem Werkzeugergebnis melden |

Für den Show eine eigene ID und einen eigenen Schlüssel in `device_tokens` ergänzen.
Den Dot-Schlüssel nicht übernehmen. Für Display-Zugriffe vom Host zum Show weiterhin
eine stabile Zieladresse verwenden. Siehe
[Relay-Neueinrichtung und Grenzen](../relay/README.md).

Nach Speichern Formular neu laden und nicht-geheime Werte gegenlesen. HTTP 200
allein ist kein Funktionsnachweis. Die Backends wurden im dokumentierten Lauf so
gespeichert und zurückgelesen; die Werte sind keine Werksvorgaben.

### SSH und Dot-Unterschiede

„SSH an, aber kein Schlüssel“ reicht nicht: der Show lauscht dann gegebenenfalls
noch gar nicht. Eigenen öffentlichen Schlüssel über den vorgesehenen Setup-Weg
oder beim Installer hinterlegen. Home Assistant ist dafür nicht grundsätzlich nötig.

| | Dot 2 | Show 5 |
|---|---|---|
| Konfigurationsdatei | `/data/misc/echolocal/state.json` | `/data/misc/techo5/state.json` |
| Prozessname im Betrieb | `echod` | `techo5` |
| Setup öffnen | Action bis kurzer Ton, sofort loslassen | am Display |
| Browser freigeben | kurzer Action-Druck | Allow am Display |

Keine Dot-`killall`-/Hold-Befehle auf den Show übertragen. Keine komplette
`state.json` eines anderen Geräts kopieren. Über UI gezielt ändern und Werte prüfen.

## 9. Wakeword, Nachhören und mehrere Geräte

Am Show das gewünschte Weckwort unter Ton/Stimme → Weckwort auswählen, hier
**Hey Jarvis**. Die Benennung hängt von der UI-Sprache ab. Im dokumentierten Ablauf
war zunächst „Alexa“ aktiv; die finale Show-Wakeword-Einstellung wurde nicht als
Konfigurationsauszug gesichert, deshalb bei einer Fortsetzung prüfen statt annehmen.

### Nachhören und maximale Sprechdauer am Show (TECHO5 v1.6.74)

Im Direktmodus **[Jarvis-Sprachbeginn vollständig einrichten](../host/show-onset/README.md)**.
Für „Hey Jarvis“ (Slot 1) gelten `follow_up: 5`, `follow_ups: 0` (keine
Rundenbegrenzung), `max_listen: 60` und `max_think: 90`. Die Zahlen allein
reichen nicht. Erst Add-on und Empfänger melden den Sprachbeginn zurück.

- **Nach der Antwort:** Innerhalb von 5 Sekunden anfangen. Bei erkanntem
  Sprachbeginn erhält die Nachfrage eine neue Frist von bis zu 60 Sekunden.
  Ohne Sprache schließt der Show nach 5 Sekunden.
- **Nach dem Weckwort:** Die 60 Sekunden laufen bereits ab Aktivierung.
  Bei eindeutiger Stille sendet der Empfänger nach rund 5 Sekunden ein
  Endsignal. Bei Raumgeräuschen kann die Aufnahme länger offen bleiben.
- **Satzende:** Die bisherige Pausenerkennung bleibt aktiv. Vor Ablauf der
  Höchstdauer fertig sprechen, sonst kann die gesamte Anfrage verfallen.

Weitere Einstellungen:

- `end_pause: 12` entspricht 1,2 Sekunden Stille bis zum Satzende.
- `follow_up: 0` deaktiviert das zeitgesteuerte Nachhören.
- Die Werte liegen in `/data/misc/techo5/state.json` auf dem Show, nicht in
  OpenClaw. Änderbar über die Setup-Seite („Zuhören nach einer Antwort“) oder
  die ESPHome-Entitäten; Dateiänderungen nur mit Hold/Neustart und Backup.
- „Danke“ als garantierter Abbruch ist nicht belegt; nicht als feste Regel
  versprechen.

### Praxistest am 18.12.2026: Nachhören ohne Gespräch beenden

Nachbau: [Schweigefilter je Show aktivieren](../relay/README.md#show-nachhören-bei-gesprächsende-beenden).

Am Echo Show 5 endete das Nachhören im Alltag offenbar von selbst, als kein
weiteres Gespräch erkennbar war. Der Show blieb still, statt „Ich bin still“
vorzulesen und damit die nächste Zuhörrunde zu starten.

Im lokal getesteten Setup bekommt die KI vor ihrer Antwort die Anweisung:
Wenn weder eine Frage noch ein Auftrag vorliegt und es nichts zu sagen gibt,
antworte ausschließlich mit `Still.`. Das Relay übersetzt dieses Signal in
leeren Antworttext. So kann TECHO5 die Runde ohne Sprachausgabe und ohne
erneutes Nachhören beenden. Normale Rückfragen bleiben möglich.

Separater Relay-Test mit `Mm-hmm.`: HTTP 200, leerer `content` und das
Logereignis `show_silent_end`. Das belegt den Signalweg bis zum Relay-Ausgang,
nicht die Erkennung jedes Hintergrundgeräuschs. Die Beobachtung bezieht sich
auf den lokalen Relay-Stand, nicht auf die Firmware allein.

### „Wer am besten hört, antwortet“ – zwei verschiedene Dinge

Hier wurden zwei Mechanismen vermischt. Nur einer war im beobachteten Test aktiv.

**1. TECHO5 `nearest` (Firmware).** Die Funktion ist in TECHO5 eingebaut
(`echod/internal/feature/nearest/`), standardmäßig **an** (`Nearest.Off=false`) und
braucht kein Setup. Sie vergleicht Wake-Claims benachbarter Geräte und lässt das
deutlichste antworten. Sie ist aber **wirkungslos ohne gemeinsames Hauswort** –
der Code „fails open“, dann antwortet jedes Gerät für sich. Beleg vom Dot:

```text
restored what=nearest_device_answers using=true
nearest device answers is on, but does nothing until this device has a house word
nearest device: answering at once, no house word
```

Deshalb ist die Funktion vorhanden, aber in diesem Aufbau **nicht der Auslöser**
des beobachteten Standby-Gehens.

**2. Relay-Sperre (dieses Projekt).** Der Relay erlaubt nur **einen Agenten-Turn
gleichzeitig** (`lock = threading.BoundedSemaphore(1)`); der zweite bekommt sofort
HTTP **429**. Genau das war im Test zu sehen. Dot-Log:

```text
heard slot=1 text="Erzähle einen Witz."
pipeline error slot=1 code=intent-failed
  message="llm: 429 Too Many Requests: {\"error\": \"voice turn already running\"}"
turn ended was=thinking slot=1 why=failed
```

Relay-Log derselben Sekunden:

```text
09:38:58 request / local_start
09:38:58 request / local_start     ← beide Geräte
09:38:59 reply 429                 ← Verlierer
09:39:02 reply 200                 ← Gewinner
```

Der Gewinner ist also **wer zuerst am Relay ist**, nicht wer lauter gehört hat.
Nähe zum Gerät korreliert oft damit (klareres Audio → schnellerer Turn), ist aber
keine Lautstärke-Abstimmung. Das erklärt den beobachteten Effekt vollständig, ohne
`nearest` zu benötigen.

**Wichtig:** Der lokale Smart-Home-Resolver läuft **vor** der Sperre. Bei einem
Schaltbefehl können daher **beide** Geräte dieselbe Aktion ausführen, bevor eines
429 bekommt. Bei echten Aktionen Zustand prüfen und Doppelschaltung vermeiden.

**Optionen, bewusst gewählt:**

- So lassen: erster Turn gewinnt; der zweite endet mit 429.
- Echtes `nearest`: auf **beiden** Geräten dasselbe Hauswort setzen (exakt gleiche
  Schreibweise), dann Claims signieren/vergleichen; Logs zeigen
  `nearest device: answering` / `another heard it better`.
- Getrennte Geräte-Tokens sind vorgesehen; eigene Gateway-User-IDs erfordern eine Codeänderung.

Im vorhandenen Aufbau nichts ungefragt umstellen. Diese Dokumentation veröffentlicht
weder Hauswort noch unbestätigte Peer-Konfiguration.

## 10. Abnahme – erst dann „fertig“

- [ ] Modell/Bootloader mit passendem Kit dokumentiert, ZIPs geprüft.
- [ ] Backupumfang bekannt, Kopie extern und Prüfsummen geprüft.
- [ ] TECHO5 bootet, Release stimmt; nach Wartezeit Slotstatus `good` gelesen.
- [ ] WLAN/IP/Name/Raum/Zeitzone korrekt, keine HA-Abhängigkeit eingerichtet.
- [ ] STT und TTS separat mit Testaudio/-text geprüft ([Tests](host-services.md)).
- [ ] Relay akzeptiert das eigene Show-Token, lehnt ungültige Anfragen ab.
- [ ] Wakeword löst aus; eine harmlose Frage wird erkannt und hörbar beantwortet.
- [ ] Im Geräte-/Relay-Log STT → Relay/Agent → TTS zugeordnet.
- [ ] Smart-Home-Test nur an freigegebenem Gerät; Wirkung real prüfen und Vorzustand herstellen.
- [x] Show: Mit Add-on und Empfänger eine 13,28 s lange Nachfrage beantwortet; ohne Sprache nach 5 s beendet.
- [ ] Bei mehreren Geräten Abstimmung durch zeitgleiche Logs belegen.
- [ ] Setup-Seite nach Abschluss sperren/schließen; Secrets nicht im Bericht ausgeben.
- [ ] Pflicht: Vollbildkarten nach [eigener Anleitung](show-panel.md) getestet; eine Karte erscheint 60 s, danach die Uhr.

Read-only auf bereits autorisierter USB-Konsole/SSH des **Shows**:

```sh
cat /etc/techo5-release
slotctl status
pidof techo5
ip -4 addr show wlan0
```

Gerätelog über die Setup-Seite lesen. Datei-/Logpfade auf dem installierten Build
prüfen, nicht blind den Dot-Logpfad voraussetzen. Keine gesamten Konfigurationsdateien
oder Sprachverläufe öffentlich posten.

Historischer Abnahmestand: Installer meldete erfolgreiches Boot von v1.6.72;
Nutzer richtete WLAN/Uhrzeit/Name/Raum/Standalone ein; Sprach-Backend gespeichert
und zurückgelesen; Nutzer bestätigte Sprachverhalten. Ein späterer `slotctl good`-
Auszug; SSH-Key-Provisionierung und Show-Nachhören sind inzwischen belegt; ein korrelierter
Nearest-Logbeleg liegen dieser Anleitung **nicht** als Nachweis vor.

## 11. Fehler und Rückweg

| Symptom | Sicherer nächster Schritt |
|---|---|
| adb zeigt nichts nach Boot-Flash | Installer wechselt zu USB-Seriell; Port/Rechte und Rescue prüfen, nicht blind erneut flashen |
| Installer scheinbar still | Log/Prozess prüfen; Rootfs/Vendor brauchen Minuten; nicht ausstecken |
| unbekannter LK / falscher Kernel | stoppen, Kit/Lineage-Pin prüfen; keine erzwungenen Writes |
| Setup 403 | dieselbe Browser-Sitzung erneut am Gerät freigeben |
| STT/TTS nicht erreichbar | Host-IP, Port, Dienst und LAN-Firewall prüfen; keine Portfreigabe ins Internet |
| Relay 401 | Individuelles Geräte-Token und eindeutige Zuordnung prüfen, ohne Secrets auszugeben |
| Relay 429 | anderer Agent-Turn aktiv; kein automatischer Beweis für Nearest |
| SSH eingeschaltet, kein Login | autorisierten Public Key prüfen; Schalter allein genügt nicht |
| Sprache steht sofort am Display | externer STT kann schnell sein; kein Beweis für On-device-STT |

A/B kann einen fehlerhaften Systemslot abfangen, aber eine gemeinsame `/data`-
Fehlkonfiguration nicht automatisch rückgängig machen. Vor Rollback prüfen, ob
ein wirklich brauchbarer zweiter Slot existiert (beim Erstflash nicht voraussetzen).
TWRP/LineageOS-Rückweg steht in der [Upstream-Installationsanleitung](https://github.com/HuskerMinion/techo5/blob/b212b1c0864bac2e60b3f6b02abd69bd7033fa8d/docs/install.md).
Ein Fire-OS-Restore wurde an diesem Show **nicht getestet**. Stock-Pakete nicht
blind umbenennen und flashen; erst aktuelle Board-/amonet-Anleitung, Backupumfang
und Anti-Rollback prüfen. Keine LK/TEE/Preloader-Schreibversuche im BROM, kein
undokumentierter Relock. Bei Problemen stoppen und diagnostizieren.

## 12. Quellen für die nächste KI

Geprüfter Installer-/Dokustand:
[b212b1c](https://github.com/HuskerMinion/techo5/tree/b212b1c0864bac2e60b3f6b02abd69bd7033fa8d).
Darin insbesondere:

- `docs/install.md`, `docs/getting-started.md`, `docs/setup.md`
- `tools/install-show.py`, `tools/show-wifi.py`
- `echod/internal/feature/voice/direct.go` (Audio-Puffer, STT/Chat/TTS, Zeitmessung)
- `echod/internal/feature/voice/conversation.go` (Nachhören)
- `echod/internal/feature/nearest/nearest.go` (Claims und Entscheidungslogs)
- `echod/internal/feature/notify/notify.go` (`notify_picture`, `seconds`, `tag`)

Vollbildkarten: [Thin-Client-Anleitung mit reproduzierbarem Add-on](show-panel.md).

Quellcode-Checkout und Release-Binary sind getrennte Pins. Bei einem anderen Release
Verhalten erneut prüfen. Keine der hier dokumentierten Aussagen ersetzt die
Sicherheitsprüfung vor einem neuen Flash.
