# Einstieg für eine KI ohne vorherigen Chat

## Auftrag und Umfang

Dieses Repository dokumentiert zwei TECHO5-Geräte als zusätzliche Jarvis-Endgeräte:
**Echo Dot 2 / BISCUIT** und **Echo Show 5 Gen 1 / CHECKERS**. Keine Home-Assistant-
Abhängigkeit. Die vorhandenen XiaoZhi-Geräte bleiben an ihrer eigenen Bridge.
Der Repo-Name `echo-dot-jarvis` bleibt aus Kompatibilitätsgründen bestehen.

Es ist kein universeller One-Click-Flasher. Für Echo-only gibt es inzwischen einen gepinnten
Installer für Resolver und Geräteverwaltungs-Webseite; die vollständige XiaoZhi-Firmware/Bridge
bleibt im kanonischen XiaoZhi-Repo. Firmware, Modelle, Zugangsdaten, Haus-/Gerätenamen,
ioBroker-Zuordnungen und der lokale Smart-Home-Resolver müssen separat vorhanden
oder bewusst eingerichtet werden. Fehlendes nicht erfinden.

## Lesereihenfolge

0. Bei einem Neuaufbau mit unklarer Geräteklasse zuerst
   [das komplette Jarvis-System von null](jarvis-complete-from-zero.md) lesen.
1. [Gesamtsystem](ecosystem.md): Rollen, Protokolle, Ports.
2. Gerät wählen: [Show 5](echo-show-5.md) oder [Dot 2](../README.md).
3. [Host-Dienste](host-services.md): STT/TTS einschließlich Wrapper und Paketen.
4. [Vollbildkarten auf dem Show](show-panel.md): Thin Client, Canvas, 5-Minuten-Takt, Textseite.
5. [Relay](../relay/README.md): Auth, Gateway-Voraussetzungen, optionaler Fast-Path.
6. [Messungen](measurements.md): keine kumulativen Zeitstempel addieren.

## Vor einer Aktion vom Betreiber ermitteln

- Exaktes Hardware-Modell, Fastboot-Board und unterstützter Bootloader.
- Ist das Gerät noch Stock, in TWRP, im Rescue oder bereits fertig eingerichtet?
- Sind Flashen/Datenverlust ausdrücklich freigegeben? Sonst nur lesen.
- Welcher PC hat USB? Welche IPs gehören zu Host und Zielgerät?
- Welche Dienste/Repos existieren schon? Bestehende Checkouts wiederverwenden.
- Sind `voice`-Agent und HTTPS-Chat-Endpunkt eingerichtet und getestet?
- Wo liegen private Backups, Geräte-Token, SSH-Public-Key und sichere Secrets?
- Soll ein vorhandener Smart-Home-Resolver wiederverwendet werden? Welche Aktionen
  sind erlaubt? Ohne Resolver zuerst normalen Agent-/Sprachweg abnehmen.

Keine im Gespräch genannten privaten Passwörter, HA-Schlüssel oder Seriennummern
in Git kopieren. Beispiele enthalten absichtlich nur austauschbare Werte.
Keine komplette `state.json` ersetzen; darin stecken weitere Einstellungen/Secrets.

## Historisch belegt, nicht automatisch aktueller Live-Zustand

| Komponente | Dokumentierter Stand |
|---|---|
| Dot 2 | TECHO5 Dot v1.0.91, direkter Sprachmodus; Nachhören 3/0 vom Nutzer bestätigt |
| Show 5 Gen 1 | Installer meldet v1.6.72 von Slot a; Standalone-Ersteinrichtung durch Nutzer |
| Show Sprachdienste | STT 10302 / TTS 10201 / Relay 18791, Formular gespeichert und zurückgelesen |
| Mehrgeräteverhalten | **Belegt:** beide senden, der zweite Agent-Turn bekommt Relay-429 (`voice turn already running`) und endet; Gewinner = zuerst am Relay, nicht Lautstärke. TECHO5-`nearest` ist vorhanden, aber ohne Hauswort inaktiv. |
| Show-Bildkarten | **Belegt:** eigener `screen`/`screen.full`-Thin-Client `techo5-roompanel`; Host schickt Canvas-Vollbild und Textseite, Show sendet Touch zurück. 5-Minuten-Raster, 60 s sichtbar, danach Uhr. Kein HA, kein Browser. |
| Show-Gerätebedienfeld | **Belegt:** `device_show.py` liest `/api/devices`, schickt fullscreen Szene nach erfolgreichem Schalten. Licht: Toggle, Dimmer, Farb-Presets; Monitor: Ein/Aus; 60 s; pausiert Bildzyklus per Hold-Datei. |
| Noch nicht belegt | finaler Show-Slotstatus `good` (die fünf Minuten wurden nicht als `slotctl`-Auszug gesichert) |

Die offenen Punkte sind eine **Prüfliste**, kein Auftrag, am funktionierenden Aufbau
ungefragt Änderungen vorzunehmen. Dokumentationspflege ist kein Firmware-Update.

## Wichtige Korrekturen gegenüber früheren Erklärungen

- Show-WLAN geht auch mit `tools/show-wifi.py` über USB; es ersetzt Netze und rebootet.
- Ein leeres Hauswort-Formular beweist keinen leeren gespeicherten Wert.
- „Nur einer antwortet“ ist hier der Relay-429 des zweiten Turns; nicht als Nearest- oder Mikrofonbeweis werten.
- Ein Transkript am Display ist kein Beweis für On-device-STT.
- `notify_picture` ist kein Link und kein Widget: Tippen schließt nur. Die Uhrzeit ist eingebrannt und läuft nicht weiter.
- Im direkten Modus wird PCM gepuffert und anschließend über Wyoming übertragen.
- `spoken_ms` ist TTS-bereit, nicht exakt erster Ton oder Ende der Wiedergabe.
- WSS ist Transport, keine Garantie für Protokollkompatibilität mit Realtime-APIs.
- `good` nach fünf Minuten ist keine Garantie gegen spätere Ausfälle.
- Der Installer sichert kleine Partitionen; das ist kein vollständiges Stock-Backup.
- Ein Fire-OS-Restore/Relock wurde am Show hier nicht abgenommen.

## Fertigmeldung

Nur melden, was geprüft wurde. Quelle und Reichweite unterscheiden:
„Installer beendet“, „Formular gespeichert“, „Nutzer hört Antwort“ und „Log bestätigt
alle Stufen“ sind verschiedene Nachweise. Für Nachbauten die Abnahmecheckliste in
der Geräteanleitung verwenden. Keine Erfolgsmeldung allein wegen HTTP 200.
