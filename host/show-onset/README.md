# Echo Show 5: nach einer Antwort weiterreden

Pflichtschritt für den Show 5 Gen 1 (CHECKERS) nach dem ersten funktionierenden
[Sprachdialog](../../docs/START-HERE.md), vor der Geräteintegration. Linux-Host
mit systemd-Benutzerdiensten. Geprüft mit TECHO5 v1.6.74 (3fe070e), Slot 1,
Direktmodus. Kein Home Assistant, kein Firmware- oder OpenClaw-Patch.
Nicht auf andere Modelle übertragen. Pro Show genau ein Empfänger;
die folgenden festen Dienstnamen gelten für einen Show pro Host.

## 1. Voraussetzungen und Zustimmung

- Originalfirmware und bisherige Sprachkette beibehalten. SSH mit eigenem
  Schlüssel und geprüftem Host-Key, ESPHome TCP 6053 im vertrauenswürdigen LAN.
  Zwei verschiedene Schlüssel: SSH für Installation, ESPHome-Noise-PSK aus
  `backups/<Seriennummer>/home-assistant.key` des jeweiligen TECHO5-Installers
  für den laufenden Dienst. Nicht das Relay-Token. Fehlt der Schlüssel,
  beim Besitzer anfordern; nie in Git, Chat oder Logs ausgeben.
- In der Show-Einrichtung oder den ESPHome-Zahlen für das erste Weckwort:
  Nachhören 5 s (`follow_up_1`), maximale Zuhörzeit 60 s (`max_listen_1`),
  Nachhörrunden 0 = unbegrenzt, maximale Antwortzeit 90 s, Satzendepause
  1,2 s. Werte vorher notieren. Slot 2 unverändert lassen. Die Sprachereignisse
  nennen keinen Slot: bei mehreren aktiven Assistenten nicht ungeprüft einsetzen.
- **Vor dem Installieren ausdrückliche Zustimmung für Mikrofonrecht und
  kurzen TECHO5-Dienstneustart einholen.** `mic.listen` erlaubt technisch
  dauerhaften Mikrofonzugriff. Der mitgelieferte Code fordert ihn nur bei
  `listening` an, bis zum Signal, Phasenwechsel oder rund 5,2 s. Er speichert
  keine Aufnahmen. `voice.events` liefert Phasen ohne Text, `entities` nur
  einen Statussensor. Kein Root-Add-on, kein eigener Netzwerkport.
- Vorhandene Installation und Firmwareversion prüfen. Nicht während
  Gespräch, Alarm oder Update installieren. Bei abweichendem Stand zuerst
  API, Verzeichnislayout, UID-Bereich und Ereignisverhalten abgleichen.
  Keine automatische Neuinstallation nach Updates.

## 2. Bauen und auf dem Show installieren

Bash im Verzeichnis `host/show-onset` dieses Repos. Go 1.27.x, Git, Python
mit venv, OpenSSH, tar und sha256sum benötigt. Variablen durch eigene Werte
ersetzen. Alle folgenden Blöcke in derselben Shell ausführen.

```bash
export SHOW_HOST='HOSTNAME-ODER-IP-DES-SHOW'
export SHOW_KEY_FILE='/absoluter/privater/Pfad/home-assistant.key'
SSH_KEY='/absoluter/privater/Pfad/ssh-schluessel'
TECHO="$HOME/echo-show-install/techo5"  # vorhandener Upstream-Checkout
SDK="$HOME/techo5-sdk-1.6.74"
test -r "$SHOW_KEY_FILE" && test -r "$SSH_KEY"
ssh -o StrictHostKeyChecking=yes -i "$SSH_KEY" "root@$SHOW_HOST" \
 'cat /run/techo5/board; uname -m; grep "starting echod" /data/techo5-linux/techo5.log | tail -1; ls /data/techo5-addons'
```

Nur bei `checkers`, `aarch64` und passender Version weiter. Bei vorhandenem
`jarvis-onset` nicht überschreiben: Version, Dienst und Tests prüfen.
Für den Build die [Upstream-Quellen](https://github.com/HuskerMinion/techo5)
verwenden, nicht das installierte System bearbeiten. Einen passenden sauberen
Worktree als SDK wiederverwenden, sonst einmalig:

```bash
git -C "$TECHO" fetch origin tag v1.6.74
git -C "$TECHO" worktree add --detach "$SDK" v1.6.74
```

```bash
PACKAGE=$(bash build.sh "$SDK") && test -s "$PACKAGE"
sha256sum "$PACKAGE"
```

Bei Fehler stoppen. Nur das selbst gebaute Paket verwenden. Das Installationsskript
ist eine lokale Installation außerhalb des Katalogs, kein Firmware-Flash.
Es prüft die übertragenen Dateien, beendet kurz den Dienst, reserviert eine freie
Add-on-UID und legt das Paket unter `/data/techo5-addons/jarvis-onset` an.
Die bestehende Geräte-Konfiguration wird nicht ersetzt. Nach Freigabe:

```bash
bash install.sh --consent-mic-and-restart "$SHOW_HOST" "$SSH_KEY" "$PACKAGE"
```

Beide Prozess-IDs und Startmeldung prüfen. Bei Fehler nicht blind wiederholen;
Status von `techo5`, `onset`, Hold-Datei und Add-on-Log prüfen. Keine fremde
Hold-Datei entfernen. Auf dem Host noch keinen zweiten Empfänger starten.

## 3. Empfänger auf dem Host

Für eine **Neuinstallation**. Bestehende Dateien erst vergleichen und sichern.
Für den Dienst einen stabilen Hostnamen oder eine DHCP-Reservierung verwenden.
Schlüsseldatei nur für den Dienstbenutzer lesbar halten. Die Umgebungsdatei
enthält den Pfad, nicht den Schlüssel.

```bash
D="$HOME/.local/share/show-onset"
mkdir -p "$D" ~/.config/systemd/user
install -m 644 receiver.py probe.py "$D/"
python3 -m venv "$D/venv"
"$D/venv/bin/pip" install 'aioesphomeapi==46.34.0'
"$D/venv/bin/python" -B test_gate.py
"$D/venv/bin/python" -B "$D/probe.py"
```

Erwartet: `follow_up_1 5.0`, `max_listen_1 60.0`,
`addon_jarvis_onset_signal idle` nach Start, `addon_listening False` im
Leerlauf ohne andere Mikrofon-Add-ons. Sonst erst Ursache klären.

```bash
(umask 077; set -C; printf 'SHOW_HOST="%s"\nSHOW_KEY_FILE="%s"\n' \
 "$SHOW_HOST" "$SHOW_KEY_FILE" > ~/.config/show-onset.env)
install -m 644 show-jarvis-onset.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now show-jarvis-onset.service
systemctl --user is-active show-jarvis-onset.service
journalctl --user -u show-jarvis-onset.service -n 10 -o cat
```

Für Betrieb ohne Anmeldung Benutzer-Linger prüfen und mit Freigabe aktivieren
(`loginctl enable-linger "$USER"`). Nach Neustart erneut testen.

## 4. Abnahme

```bash
journalctl --user -u show-jarvis-onset -f -o cat
# In einem zweiten Terminal mit denselben Variablen:
ssh -i "$SSH_KEY" "root@$SHOW_HOST" \
 'tail -f /data/techo5-linux/techo5.log | grep -E "turn started|sent audio|turn ended|nothing followed"'
```

1. „Hey Jarvis“ und schweigen. Bei eindeutiger Stille nach rund fünf Sekunden
   `watch → quiet → VOICE_ASSISTANT_RUN_END`. Die normale Satzende-Erkennung
   kann vorher greifen. Bei Geräuschen ist ein frühes Ende nicht garantiert.
2. Lange Frage nach dem Weckwort stellen. Die 60 s zählen **ab Aktivierung**.
   Nach der Antwort innerhalb von fünf Sekunden ohne Weckwort eine weitere
   Frage beginnen, mindestens zehn Sekunden sprechen und erst am Schluss
   die eigentliche Frage nennen. Erwartet: `follow_up=true`,
   `watch → speech → VOICE_ASSISTANT_STT_VAD_START`, Audio länger als fünf
   Sekunden, richtige Antwort auf den letzten Teil. Nur beim Nachhören
   startet das Signal die Frist neu. Die Aufnahme selbst ist auf 60 s
   begrenzt, inklusive Vorlauf und Pausen. Nicht bis zum Limit sprechen.
3. Danach schweigen: `nothing followed` nach fünf Sekunden. Erneut mit
   typischen Hintergrundgeräuschen und leiser Stimme testen. Satzende
   weiterhin durch den Show. Der Filter prüft Pegel und Periodizität,
   nicht die Identität des Sprechers. Fernseher, Musik und leise Stimmen
   können Fehlentscheidungen verursachen.
4. Normale OpenClaw-Abfrage, freigegebenen lokalen Schaltbefehl (Vorzustand
   wiederherstellen) und natives Show-Werkzeug prüfen. Beispielsweise mit
   Zustimmung einen eindeutig benannten Timer anlegen, auf dem Gerät
   kontrollieren und nur diesen Testtimer wieder löschen. Im Ruhezustand
   erneut `probe.py` ausführen und Mikrofonstatus prüfen.
5. Referenztest: erste Anfrage 15,78 s, Nachfrage 13,28 s mit Antwort,
   ohne weitere Sprache Ende nach 5 s. Das ist kein Nachweis einer
   vollständigen 60-s-Aufnahme. Nach jedem Firmware-Update wiederholen.

**Fehlersuche:** Ohne Empfänger oder ohne rechtzeitiges Startsignal kann
die Nachfrage trotz `max_listen=60` nach fünf Sekunden enden. Im Direktmodus
erhält Parakeet den Ton erst nach dem Sprechen. Der zusätzliche Empfänger
übermittelt keine Sprache, sondern nur ESPHome-Ereignisse. Sein erstes
Sensor-Update nach jeder Verbindung wird ignoriert. Prüfe bei fehlendem
`watch` das Add-on-Log, Mute, Sensor und PSK. Bei `speech` ohne Verlängerung
Firmwarestand und ESPHome-Ereignisse prüfen. Bei ständigem `quiet` oder
Fehlabbrüchen Dienst stoppen, nicht einfach das Nachhören verlängern.

**Rückbau:** `systemctl --user disable --now show-jarvis-onset.service`.
Am Show unter Add-ons „Jarvis Sprachbeginn“ deaktivieren, Mikrofonstatus
prüfen und bei gewünschter vollständiger Entfernung nur dieses Add-on
deinstallieren. Frühere Zeiten wiederherstellen. Keine anderen Add-ons,
Schlüssel oder Firmwaredateien entfernen. Zurück zu [Schritt 7](../../docs/START-HERE.md).
