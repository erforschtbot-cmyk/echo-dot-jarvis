# Echo Show 5 Gen 1 und 2: „Computer“ mit Amazons deutscher Erkennung

Stand 19.12.2026. Ziel: **lokales** Weckwort, nicht Alexa als Sprachassistent.
Der Sprachweg bleibt TECHO5 → Wyoming STT → Relay → lokaler Resolver bzw. OpenClaw → TTS.
[Start und Host-Aufbau](START-HERE.md) zuerst lesen. OpenClaw und Modell müssen laufen.
Keine Gateway-Patches. Diese Anleitung ersetzt weder die Geräteverwaltung noch die Zuordnung
von Räumen und Datenpunkten. Pro Gerät einen eigenen Schlüssel und eine eigene stabile ID anlegen.
Erst ein Gerät abnehmen, dann das nächste. Platzhalter ersetzen. Linux/Bash, SSH mit geprüftem
Hostschlüssel, adb/fastboot für Ersteinrichtung, tar, curl, unzip, sha256sum und Python 3.

## Gerät bestimmen – zwei getrennte Wege

**TECHO5 läuft:** Kein Unlock, Wipe oder erneuter Installer. Je Gerät:

```bash
set -euo pipefail
show=root@SHOW-IP  # SSH-Schlüssel über ~/.ssh/config; Hostschlüssel vorher verifizieren
ssh "$show" 'cat /run/techo5/board /etc/techo5-release; /usr/local/sbin/slotctl status; df -h /data /store'
board=$(ssh "$show" 'cat /run/techo5/board')
case "$board" in checkers|cronos) ;; *) echo 'Falsches Board'; exit 1;; esac
```

**Ab Werk:** Erst Modell, Entsperrbarkeit, Datenverlust und Zustimmung des Besitzers klären.
Kein automatischer Unlock. Bei unklarer Hardware, gepatchtem Bootloader oder fehlender Sicherung
vor dem Überschreiben stoppen. Offline lassen. Für Gen 1 (`checkers`, 2019) gilt der
[CHECKERS-Erstaufbau](echo-show-5.md) mit seinem historischen Pin, anschließend Update unten.
Für Gen 2 (`cronos`, 2021) ausschließlich [CRONOS-Anleitung und Voraussetzungen](https://github.com/HuskerMinion/techo5/blob/v1.6.83/docs/install.md),
[modellspezifischer XDA-Thread](https://xdaforums.com/t/unlock-root-twrp-unbrick-amazon-echo-show-5-2nd-gen-2021-cronos.4772596/)
und [Lineage-Treiber v0.4](https://github.com/amazon-oss/releases/releases/tag/lineage-18.1-cronos-v0.4).
Kein CHECKERS-Kit. In Fastboot `fastboot getvar product` prüfen; in der freigegebenen Recovery
`adb devices` und `adb -s SERIAL shell getprop ro.product.device` → `cronos`. Keine alte
amonet-1.x-Installation und keine erzwungene Umgehung der Installer-Prüfung. TWRP-Sicherung
inklusive boot/system/vendor/data exportieren, Hashes nach Übertragung vergleichen, privat aufbewahren.
Lineage-ZIP nur als Treiberquelle. Im unten festgelegten TECHO5-Checkout:

```bash
python3 tools/install-show.py --serial SERIAL --name show-zwei --release v1.6.83 \
  --lineage-zip "$HOME/Downloads/lineage-18.1-20260904-UNOFFICIAL-cronos.zip" --dry-run
```

Nur bei passendem Board, erfolgreicher Vorprüfung und ausdrücklicher Freigabe denselben Aufruf
ohne `--dry-run` interaktiv ausführen. Installer-Backups privat behalten. WLAN am Display,
Standalone ohne HA, SSH gemäß Upstream einrichten. Dann oben erneut identifizieren und
[Schritt 6](START-HERE.md) für die direkten Sprachdienste nutzen. Dieser Erstaufbau mit dem
neuen Pin wurde nicht erneut auf fabrikfrischer Hardware getestet.

## Versionsstand und Update

Getesteter [TECHO5-Release v1.6.83](https://github.com/HuskerMinion/techo5/releases/tag/v1.6.83),
Commit `39abd067c51b300ccd3c26061b0e84284eb93640`. Kein automatisches Downgrade.
Bei laufendem v1.6.83 und `good` direkt zum Import. Vor Änderungen aktuelle Einstellungen
privat sichern (enthalten Schlüssel), niemals ins Repository. Für beide Modelle unterschiedliche
Arbeitsverzeichnisse verwenden. Bei vorhandenen Backups neue Dateinamen wählen.

```bash
umask 077
work=$(mktemp -d "$HOME/show-${board}.XXXXXXXX")
ssh "$show" 'cat /data/misc/techo5/state.json' > "$work/state.before.json"
python3 -m json.tool "$work/state.before.json" >/dev/null
ssh "$show" 'sha256sum /data/misc/techo5/state.json'; sha256sum "$work/state.before.json"
```

Nur bei gleichen Hashes fortfahren. Getestetes Update: CRONOS v1.6.78 Slot A `good` → B leer.
Bei abweichender Slotbelegung nicht blind überschreiben. Stabile Stromversorgung, keine laufende
Sprachausgabe. Am einfachsten das signierte Geräteupdate wählen, wenn es genau v1.6.83 anbietet.
Alternativ für den beschriebenen Ausgangszustand (Python-Paket `cryptography` erforderlich):

```bash
cd "$work"
base=https://github.com/HuskerMinion/techo5/releases/download/v1.6.83
for f in manifest.json manifest.json.sig rootfs-v1.6.83.tar.gz; do curl -fLSs "$base/$f" -o "$f"; done
python3 - <<'PY'
import json, hashlib, base64, pathlib
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
read=lambda f:pathlib.Path(f).read_bytes()
m=read('manifest.json')
# Öffentlicher Release-Schlüssel aus echod/internal/update/trust.go v1.6.78
Ed25519PublicKey.from_public_bytes(base64.b64decode('KVUuQUbhyKwPBbIneqFEvXYSI+3Hkfu/heCTy5YNVMk=')).verify(base64.b64decode(read('manifest.json.sig')),m)
h='39db8921ef8d3a95f8fb73ad20ca7a856a37d43e82cfc4a3c7c4fedd1c76fbed'
if json.loads(m)['version']!='v1.6.83' or h.encode() not in m or hashlib.sha256(read('rootfs-v1.6.83.tar.gz')).hexdigest()!=h: raise SystemExit('STOP')
PY
ssh "$show" 'set -e; test "$(cat /run/techo5/board)" = cronos; test "$(cat /run/techo5/slot)" = a; grep -qx good /store/slots/a.state; test ! -e /data/rootfs-v1.6.83.tar.gz; cat >/data/rootfs-v1.6.83.tar.gz' <rootfs-v1.6.83.tar.gz
ssh "$show" 'set -e; cd /data; echo "39db8921ef8d3a95f8fb73ad20ca7a856a37d43e82cfc4a3c7c4fedd1c76fbed  rootfs-v1.6.83.tar.gz" | sha256sum -c -; /usr/local/sbin/slotctl install /data/rootfs-v1.6.83.tar.gz; /usr/local/sbin/slotctl status'
```

Nur wenn B `trial` und aktiv, A weiter `good`: `ssh "$show" 'sync; reboot'`. Anschließend
`ssh "$show" '/usr/local/sbin/slotctl status'`: aktiv und gebootet B, nach mindestens fünf
stabilen Minuten B `good`. Bis dahin nicht ausschalten oder Dienst neu starten. Bei Rückfall auf A
anhalten, keine Neustartschleife. Das Fire-OS-Paket unten **nie** zur Installation verwenden.

## Originalmodell statt Community-„Computer“

Nur eigenes passendes Systembackup oder vollständiges Amazon-Update, kein Diff. Die Engine muss
vom selben Board stammen. Keine Firmware, Modelle, Schlüssel oder privaten Backups veröffentlichen.
Geprüfte Quellen: [CHECKERS](https://ftvdb.com/echo/firmware/com.amazon.checkers.android.os/)
und [CRONOS](https://ftvdb.com/echo/firmware/com.amazon.cronos.android.os/), jeweils **Full firmware**
NS65751/8892, 07.12.2026. Datei `update-kindle-BOARD-NS65751_user_8892_0013759593604.bin`
mit kleingeschriebenem Board. `unzip -tq DATEI` und `unzip -p DATEI META-INF/com/android/metadata`
prüfen (`pre-device` muss passen). Die SHA-256-Pins stehen im [Prüfprogramm](../tools/show-wake/main.go).

**Standardweg:** Setup am Show öffnen, im Browser `http://SHOW-IP:8181/setup` anfordern und am
Display erlauben. Sprache Deutsch. Unter Voice → Wake words den Bereich für Amazons Engine öffnen,
passendes Paket auswählen, **Computer** anhaken, Import abwarten. Bei fehlendem Wort oder Fehler
stoppen. Unter Ton & Stimme → Weckwort **Computer (Amazon's engine)** bzw. übersetzte Variante
statt „Hey Jarvis“ auswählen, nicht den gleichnamigen Community-Eintrag. Setup schließen. Kontrolle unten.

**Reproduzierbarer lokaler Import wie im Test:** Alternative, nicht zusätzlich zum Webimport.
Go 1.27 (getestet 1.27.3), Git, einige GB frei. `repo` auf absoluten Pfad dieses Jarvis-Repos setzen.
Der Helfer nutzt die Originalfunktionen OpenSystemWords, CheckBoard, StageWords und Adopt, keine
fremden Binärdateien aus diesem Repo. Nur exakt die beiden geprüften Pakete werden akzeptiert.

```bash
repo=/ABSOLUTER/PFAD/echo-dot-jarvis
cd "$work"
git clone --branch v1.6.83 --single-branch https://github.com/HuskerMinion/techo5.git techo5
test "$(git -C techo5 rev-parse HEAD)" = 39abd067c51b300ccd3c26061b0e84284eb93640
mkdir techo5/echod/cmd/jarvis-import
cp "$repo/tools/show-wake/main.go" techo5/echod/cmd/jarvis-import/
(cd techo5/echod && go build -o "$work/import" ./cmd/jarvis-import)
"$work/import" "$board" "$HOME/Downloads/update-kindle-${board}-NS65751_user_8892_0013759593604.bin" "$work/$board"
```

Nur nach `de-DE/COMPUTER OK` weiter. `stage` bleibt lokal. Beim Erstimport ohne bestehendes
`vendor-wake` kann das geprüfte Verzeichnis wie folgt übertragen werden. Bei vorhandener Engine
nur den Webweg verwenden. Nicht bei aktivem Gespräch starten.

```bash
cd "$work/$board"
ssh "$show" "set -e; test \"\$(cat /run/techo5/board)\" = '$board'; grep -q 'rootfs v1.6.83 ' /etc/techo5-release; cd /data/misc/techo5; test ! -e vendor-wake; mkdir wake83-prep"
tar --owner=0 --group=0 -cf - vendor-wake | ssh "$show" 'cd /data/misc/techo5/wake83-prep && tar -xf -'
find vendor-wake -type f -exec sha256sum {} + | ssh "$show" 'cd /data/misc/techo5/wake83-prep && sha256sum -c -'
ssh "$show" 'set -e; cd /data/misc/techo5; test ! -e vendor-wake; mv wake83-prep/vendor-wake .; sync'
```

Danach Dienst einmal neu laden (`ssh "$show" 'kill -TERM $(pidof techo5)'` bei laufender
TECHO5-Supervision), am Display das Amazon-Weckwort wählen. Alternativ für eine KI ohne Displayzugriff:
[Umschalter](../tools/show-wake/select.sh) statt des manuellen Neustarts mit
`ssh "$show" 'sh -s' < "$repo/tools/show-wake/select.sh"`. Nur für genau einen Slot mit `hey_jarvis`.

## Abnahme und Rückweg

```bash
ssh "$show" 'grep -E "vendor_computer|hey_jarvis" /data/misc/techo5/state.json; ps | grep "[p]ryon_stream"; grep -E "vendor_computer|vendor wake:|word accepted" /data/techo5-linux/techo5.log | tail -10'
```

Erwartet: `vendor_computer`, `pryon_stream` mit `de-DE/COMPUTER/pryon.manifest`, `wake word ready`.
`computer` allein ist das Community-Modell. Erst „Computer, wie spät ist es?“ und einen neuen
`wake detected ... id=vendor_computer` **je Gerät** plus hörbare Antwort prüfen. Dann Nachhören,
Stille und [Smart-Home-Abnahme](START-HERE.md) testen. Bei zwei Shows getrennte IDs und
[Mehrgerätebetrieb](../host/show-guard/README.md) beachten. Rückweg: ursprüngliches Weckwort
am Display wählen, neue Erkennung im Log prüfen. Keine alte komplette state.json über spätere
Änderungen kopieren. Das Weckwort erfordert keinen Firmware-Rollback.

Praxistest 19.12.: Beide Shows starteten mit deutschem Amazon-Modell, Besitzer bestätigte die
Funktion. Keine gemessene Trefferquote und kein Vergleich mit Alexa. Die konkrete lokale Installation
nutzte zwei Go-Aufrufe und SSH; der Helfer fasst diese zusammen. Die Webvariante ist ein Alternativweg.
