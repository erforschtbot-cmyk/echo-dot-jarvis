# Start hier: Echo Dot oder Show mit vorhandenem OpenClaw einrichten

Voraussetzung: **OpenClaw und ein KI-Modell funktionieren bereits.** Dieses
Repository macht daraus eine lokale Smart-Home-Sprachsteuerung mit Echo als
Mikrofon/Lautsprecher und bei einem Show zusätzlich Bildschirm. Es installiert
nicht nochmals OpenClaw.
Home Assistant, ein Amazon-Konto und XiaoZhi sind für diesen Weg nicht nötig.

## Arbeitsweise für die einrichtende KI

**Immer nur einen Schritt ausführen, prüfen, dann weitergehen.** Bei einem
Fehler an diesem Schritt bleiben. Historische Testergebnisse sind keine
Abnahme des neuen Systems. Nicht alle verlinkten Installer nacheinander starten.
Bestehende Dienste und Checkouts prüfen und wiederverwenden, nicht überschreiben.

Vor Änderungen klären: Zielmodell/Generation, aktueller Gerätezustand,
Linux-Host mit USB-Zugriff, dessen LAN-Adresse und gewünschte Optionen.
Flashen löscht Daten und braucht eine ausdrückliche Freigabe. Tasten am Gerät
und die Browserfreigabe erfordern eine Person vor Ort. Geheimnisse ausschließlich
lokal/sicher eingeben, nicht in Git oder den Abschlussbericht schreiben.

**Hauptziel:** Alexa-ähnliche Gerätebedienung mit lokaler Sprache und lokaler
Befehlsauflösung. Die Webseite **`http://<HOST-IP>:8088/`** ist die zentrale
Geräteverwaltung: Sprechnamen/Räume → Fähigkeiten → Datenpunkte → Geräteaktion.
Ob ein Gerät aus ioBroker, Home Assistant oder einem anderen System stammt, ist
für dieses Modell unerheblich; der Backend-Adapter muss seine Datenpunkte lesen
und schreiben können. Mitgeliefert ist der ioBroker-Simple-API-Anschluss, kein
fertiger Direktadapter für jedes System. Details in Schritt 7.

**Zwischenziel:** Wakeword → deutscher Satz → OpenClaw → hörbare Antwort.
Das prüft nur den Sprachweg. Fertig ist der Hauptaufbau erst nach dem erfolgreichen
Smart-Home-Test. Show-Bilder und weitere Ausbauten kommen danach optional dazu.

## 1. Bestand und Kompatibilität prüfen (noch nichts verändern)

- Dokumentierter Hardwareweg: **Dot 2 / BISCUIT** oder **Show 5 Gen 1 / CHECKERS**.
  Andere Generationen nicht nach diesen Flashbefehlen installieren.
- Stock, TWRP oder bereits TECHO5? Ein funktionierendes TECHO5-Gerät nicht neu flashen.
- Linux-Host: Python 3 mit venv, Git, curl; für Firmware zusätzlich adb, fastboot,
  unzip und sha256sum. Paketnamen/USB-Gruppen hängen von der Distribution ab.
- OpenClaw-Version, Dienstnutzer, Gateway-Adresse/TLS und erlaubten Agenten ermitteln.
  Ein funktionierender Chat allein beweist noch keinen aktivierten HTTP-Chat-Endpunkt.
- Vorhandene STT-/TTS-/Relay-Dienste, belegte Ports und Checkouts erfassen.
- Host muss dauerhaft laufen; Echo und Host müssen sich im privaten LAN erreichen.
  `127.0.0.1` ist stets der jeweilige Rechner, keine Adresse für den Echo zum Host.

**Prüfpunkt:** Modell und Zielgerät eindeutig; keine Port-/Dienstkollisionen;
IPs und Zuständigkeiten bekannt. Sonst stoppen und die fehlende Angabe klären.

## 2. OpenClaw-Anbindung vorbereiten

Lies [Relay: Neueinrichtung](../relay/README.md#neueinrichtung-ohne-vorhandenen-chatkontext).
Der mitgelieferte Relay erwartet derzeit:

- Gateway auf demselben Host/Dienstnutzer, JSON-Konfiguration unter
  `~/.openclaw/openclaw.json`;
- **HTTPS `https://127.0.0.1:18789`**, passendes vertrauenswürdiges Zertifikat;
- aktivierten `POST /v1/chat/completions` und Agenten **`voice`**;
- Token als String oder den im Relay unterstützten Datei-SecretRef.

Das sind **Anforderungen dieses Beispielcodes**, keine OpenClaw-Standardwerte.
Bei HTTP, anderem Port, Container, anderem Agenten oder Secret-Provider erst den
Relay gezielt anpassen und testen. Nicht das funktionierende Gateway blind
umbauen, keine TLS-Prüfung abschalten. OpenClaw-Konfiguration über die Werkzeuge
und die [aktuelle Dokumentation](https://docs.openclaw.ai/gateway/openai-http-api)
der installierten Version ändern, nur mit den erforderlichen Berechtigungen.

**Prüfpunkt:** Eine harmlose authentifizierte Chat-Anfrage liefert Antworttext
vom vorgesehenen Agenten. Token dabei weder ausgeben noch in Shell-History schreiben.

## 3. Sprache auf dem Host einrichten und einzeln testen

Lies [Host-Dienste, Abschnitt 5](host-services.md#5-tatsächlicher-neuaufbau-nicht-nur-beispiel-units).
Die Beispiel-Units am Anfang sind Referenz, nicht der erste Installationsschritt.

1. Parakeet-venv, Pakete, gepinntes Modell und mitgelieferten Wrapper einrichten.
2. Mit einer freigegebenen deutschen Testaufnahme STT auf Port **10302** prüfen.
3. Piper-venv und Stimme einrichten; TTS auf Port **10201** mit Testtext prüfen.
4. Erst dann passende User-Units aktivieren. Vorhandene funktionierende Dienste
   nutzen, statt einen zweiten Prozess auf denselben Port zu starten.

**Prüfpunkt:** STT liefert den erwarteten Text; TTS liefert nichtleere Audiodaten.
Ein offener Port reicht nicht. Keine Aufnahme dauerhaft oder öffentlich speichern.

## 4. Relay auf dem Host einrichten

Lies [Relay](../relay/README.md). Private `proxy.json` mit eigener Host-IP,
Echo-IP-Allowlist und neuem Geräte-Token anlegen; Rechte **0600**.
Unit-Pfad an den tatsächlichen Checkout anpassen; Port **18791** nur im privaten
Netz erlauben. Gateway-Owner-Token bleibt auf dem Host.

Ohne Smart Home ist ein fehlender Resolver normal: freie Fragen gehen an OpenClaw.
Ein lokaler Probeaufruf braucht ebenfalls eine erlaubte Quell-IP; eine absichtliche
403 nicht durch Entfernen der IP-Prüfung beheben.

**Prüfpunkt:** Dienst startet; falsches Token/unerlaubte IP werden abgewiesen.
`GET /v1/models` wird vom Relay nicht unterstützt. Positiver Ende-zu-Ende-Test in Schritt 6.

## 5. Genau einen Geräteweg ausführen

### A – Echo Dot 2

[README, Dot-Schritte 1–3](../README.md#4-schritt-1--gerät-prüfen-und-entsperren):
Board/Bootloader prüfen → freigegebener Unlock → Backup außerhalb des Repos und
Prüfsummen → passende Fire-OS-Basis in beide Slots → TECHO5-Dry-Run → Installation.
**Vor dem Wipe sichern**, nicht erst auf das spätere Installer-Backup warten.
Keine Show-Images benutzen.

### B – Echo Show 5 Gen 1

[Show-Anleitung, Abschnitte 1–7](echo-show-5.md): Board/Bootloader und passendes
Unlock-Kit prüfen → freigegebener Unlock → Backup exportieren/verifizieren →
gepinnten Installer und Lineage-Treiberbasis prüfen → Dry-Run → Installation →
WLAN und Standalone-Setup. LineageOS nicht als Betriebssystem starten.
Keine Dot-Images oder Dot-Prozessbefehle benutzen.

**Bereits TECHO5 installiert?** Nur Version, WLAN, Zugriff und Slotzustand prüfen;
Unlock/Wipe überspringen. Benötigte Fähigkeiten gegen den installierten Build prüfen.

**Prüfpunkt:** Gerät bootet stabil, Netzwerk funktioniert, Release und Slotstatus
wurden gelesen. Bei Testslot die vorgesehene Gesundheitsfrist abwarten. Backup privat behalten.

## 6. Sprache verbinden und den Sprachweg abnehmen

Setup-Seite am Gerät öffnen, Browser physisch freigeben. Eintragen:

- direkter Sprachmodus; STT `<HOST-IP>:10302`, TTS `<HOST-IP>:10201`;
- Sprache `de`, Stimme `de_DE-kerstin-low`;
- Chat-Basis `http://<HOST-IP>:18791/v1`, Modell `openclaw/voice`;
- **Relay-Geräte-Token**, nicht Gateway-Token.

[Dot-Einstellungen](../README.md#9-schritt-6--dot-konfigurieren) oder
[Show-Einstellungen](echo-show-5.md#8-sprach-backend-über-die-freigegebene-setup-seite).
Speichern und Werte zurücklesen. Wakeword einstellen, eine harmlose Frage stellen.

**Prüfpunkt:** Wakeword → verständliches STT-Transkript → Relay/Agent-Antwort →
hörbare Ausgabe. Logs diesen Stufen zuordnen. Danach Setup-Seite schließen.
**Der Sprachweg ist jetzt geprüft.** Weiter zur Geräteintegration; die Hauptaufgabe
Smart-Home-Steuerung ist damit noch nicht fertig.

## 7. Hauptaufgabe: Geräte integrieren und per Sprache steuern

Lies [Geräteintegration und Webseite :8088](smarthome-webui.md) vollständig.
Die Webseite verwaltet herstellerunabhängig Geräte und deren Datenpunkte.
Der mitgelieferte Backend-Weg liest/schreibt diese über ioBroker Simple API.
Für Home Assistant oder andere Quellen gibt es zwei Wege: deren Zustände/Aktionen
über eine geprüfte Integration in ioBroker bereitstellen oder einen direkten
Backend-Adapter implementieren. Nur eine fremde URL einzutragen übersetzt kein
Protokoll. Home-Assistant-Entity-ID und ioBroker-Datenpunkt sind nicht dasselbe.

Die physische Geräteanbindung geschieht im Quellsystem; die Webseite ergänzt
Sprechname, Raum, Fähigkeiten und Zielzuordnung. Sie ersetzt nicht Zigbee-Pairing,
Gerätetreiber oder die Authentifizierung einer fremden API.

1. Gepinnten Echo-only-Resolver/Panel installieren oder vorhandenen wiederverwenden.
2. ioBroker-Adresse, Katalog, Sprechnamen, Räume und Datenpunktziele prüfen.
3. Geräteeigenschaften verifizieren: Ein/Aus, Helligkeit, Farbe, Soll-/Isttemperatur.
   Datentyp, Wertebereich und Schreibbarkeit müssen zum jeweiligen Adapter passen.
4. Für raumlose Befehle stabile Echo-ID in `proxy.json.devices` und Raum-/Gruppenmap
   eintragen. Das ist keine Mikrofon-Abstimmung.
5. Erst Dry-Run, dann genau ein freigegebener physischer Test; Vorzustand wiederherstellen.

**Prüfpunkt/Hauptziel erreicht:** Richtiger Datenpunkt, bestätigte reale Wirkung
und korrekte gesprochene Antwort für die benötigten Gerätefähigkeiten.
HTTP 200 allein ist kein Schaltbeweis. Nicht aufgelöste Befehle können an den Agenten
gehen; dessen Werkzeuge/Berechtigungen separat prüfen.

## 8. Optional: Show-Bilder und native Gerätebedienfelder

Nur Show: [Show-Panel](show-panel.md). Dot hat keinen Bildschirm.

1. Show-API-Key aus dem **eigenen** Backup, SSH-Key und Add-on-Fähigkeiten prüfen.
2. Go-Add-on bauen, freie UID ermitteln, manuell installieren; `/health` prüfen.
3. `.venv-panel`, Pakete und DejaVu-Schriften einrichten; Unit-Pfade/IPs anpassen.
4. Bildzyklus/Keepalive starten; Vollbild, Text/Zurück und Rückkehr zur Uhr testen.
5. Erst danach mit Schritt 7 den Gerätedienst, Katalog und synchronen
   [Resolver-Hook](../host/show-panel/smarthome-hook.md) einrichten.
6. Eine passende Geräteseite anzeigen, dann Bedienung pro vorhandener Fähigkeit
   einzeln und mit Freigabe testen. Grenzen in der Panel-Anleitung beachten.

**Abhängigkeit:** Gerätetouches laufen durch `image_cycle.py` auf **18091** zum
Gerätedienst auf **18094**. Bilddienst nicht einfach abschalten, wenn Buttons
weiter funktionieren sollen. Aktuell kein separater Event-only-Modus.

**Prüfpunkt:** Bild alle 5 Minuten, 60 s sichtbar; Text pausiert den Timer;
Geräteseite 60 s; Bildzyklus überschreibt sie nicht. Anzeige ist kein Zustandsnachweis.

## 9. Wecker, Erinnerungen und mehrere Echos

- **Wecker:** TECHO5 hat `set_alarm`, `list_alarms` und `delete_alarm`. Das Relay
  prüft Uhrzeit-Rückfragen vor dem Modell: „Wecker um 2“ fragt nach 2 Uhr nachts
  oder 14 Uhr; „nachts“/„mittags“ beantwortet die Rückfrage. „Wecker um 7 abends“,
  „Wecker um 2 nachts“ und „Wecker in 8 Stunden“ werden direkt als Zeitwerkzeug
  übergeben. Eine gesprochene Bestätigung kommt nach der Geräteausführung.
  Ohne erkennbare Uhrzeit bleibt der normale Modellweg. Kein Wecker wird durch
  den Testaufruf im Dokument gesetzt.
- **Erinnerungen:** [Panel-Anleitung, Abschnitt 9](show-panel.md#9-erinnerungen-per-sprache).
  Benötigt den Show-Gerätedienst und `reminder_set`. Einen kurzen, ausdrücklich
  gewünschten Test setzen und Ton/Text zur Fälligkeit prüfen. Kein Vorlesen ohne HA.
  Der Relay adressiert derzeit **einen konfigurierten Show**, nicht automatisch
  das sprechende Echo; kein eigenständiger Dot-Erinnerungsweg.
- **Mehrere Echos:** zuerst jedes allein abnehmen. Gemeinsames TECHO5-Hauswort und
  Nearest-Verhalten prüfen ([Erklärung](echo-show-5.md#9-wakeword-nachhören-und-mehrere-geräte)).
  Relay-429 ersetzt keine Abstimmung; Smart-Home-Aktionen können sonst doppelt laufen.
- **XiaoZhi:** nur bei ausdrücklichem Wunsch zum [separaten Systemweg](jarvis-complete-from-zero.md)
  wechseln. Dessen Bridge/Patches sind keine Voraussetzung für Echos.

## 10. Abschluss und Übergabe

- Dienste aktiviert; falls gewünscht User-Lingering für Betrieb ohne Login einrichten.
- Nach einem vereinbarten Host-/Geräteneustart die tatsächlich eingerichteten Funktionen
  erneut prüfen. Nicht für Dokumentationsarbeit laufende Geräte neu starten.
- Betreiber erhält gewählten Geräteweg, Versionen, Pfade, Dienste, private Backuporte,
  bestandene Tests und offene Punkte; **keine Secrets**.
- Rückweg aus der jeweiligen Geräteanleitung festhalten. Kein funktionierender
  Zweitslot und kein kompletter Stock-Restore ohne Prüfung versprechen.

## Auftrag zum Kopieren an eine neue KI

> OpenClaw und ein Modell laufen bereits. Lies in diesem Repository zuerst
> docs/START-HERE.md. Ermittle mein Echo-Modell und den vorhandenen Hostzustand.
> Arbeite die passende Reihenfolge Schritt für Schritt mit Prüfpunkt ab.
> Prüfe zuerst den Sprachweg. Richte danach als Hauptaufgabe die Geräteverwaltung
> auf Port 8088 und meine Gerätefähigkeiten/Datenpunkte ein. Show-Zusatzanzeigen
> nur nach meiner Auswahl. Prüfe, welche Backends direkt unterstützt sind und wo
> eine Integration oder ein Adapter nötig ist.
> Übernimm keine fremden Namen, Räume, IPs oder Geheimnisse. Frage vor Flashen und
> realen Schalt-Tests. Melde nur nachgewiesene Ergebnisse und stoppe bei einem Blocker.
