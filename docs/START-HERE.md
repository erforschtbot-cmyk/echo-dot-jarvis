# Start hier: Echo Dot oder Show mit vorhandenem OpenClaw einrichten

> Optional: [Show-Livefilter und Mehrgerätebetrieb](../host/show-guard/README.md) statt des einfachen Onset-Add-ons. Nicht beide Empfänger parallel starten.


> **Nur Echo-Direktbetrieb – OpenClaw nicht patchen.** Keine Programmdateien von
> OpenClaw ändern, keine XiaoZhi-Firmware, Bridge oder Patch-Skripte installieren.
> Auch bei weiteren Sprachgeräten bleibt der Echo-Weg unabhängig. Nur die reguläre
> Gateway-API und unterstützte Konfiguration für den Agenten `voice` verwenden.
> Fehlt eine Schnittstelle, anhalten und den Blocker melden, nicht den Code ändern.

Voraussetzung: **OpenClaw und ein KI-Modell funktionieren bereits.** Dieses
Repository macht daraus eine lokale Smart-Home-Sprachsteuerung mit Echo als
Mikrofon/Lautsprecher und bei einem Show zusätzlich Bildschirm. Es installiert
nicht nochmals OpenClaw.
Home Assistant und ein Amazon-Konto sind für diesen Weg nicht nötig.

## Arbeitsweise für die einrichtende KI

### Zuerst: in Gedanken installieren (verbindlich)

Du hast dieses Repository noch nie gesehen. Lies deshalb **zuerst diese Seite
vollständig**, danach die Dokumente, auf die sie für deinen Gerätetyp verweist.

Dann installiere das gesamte System **in Gedanken**: Schreibe in eigenen Worten
auf, was du in welcher Reihenfolge tun würdest – welches Bauteil zuerst, was du
nach jedem Schritt prüfst, was du vom Besitzer brauchst (Gerätemodell und
Generation, Host, vorhandene Dienste, Gerätebestand, Freigaben) und wo ein
Schritt bei dir scheitern würde. Beziehe dich auf die echten Abschnitte dieser
Anleitung, nicht auf Vermutungen.

**In diesem Durchgang änderst du nichts:** keine Installation, kein Flash, kein
Download, keine Konfiguration, keine Befehle am Gerät. Es entsteht nur dein
geschriebener Plan.

Sage danach **genau diesen Satz**:

> Soll ich mit dem ersten Teil anfangen, in echt zu bauen, oder hast du noch Fragen?

Warte die Antwort ab. Erst danach beginnst du mit Schritt 1 und arbeitest dich
Schritt für Schritt durch; jeder Schritt wird geprüft, bevor der nächste beginnt.

### Danach: Schritt für Schritt

Vor dem ersten Schritt die [Pflichtliste](#pflichtliste) als Testprotokoll übernehmen.

**Immer nur einen Schritt ausführen, prüfen, dann weitergehen.** Bei einem
Fehler an diesem Schritt bleiben. Historische Testergebnisse sind keine
Abnahme des neuen Systems. Nicht alle verlinkten Installer nacheinander starten.
Bestehende Dienste und Checkouts prüfen und wiederverwenden, nicht überschreiben.

Vor Änderungen klären: Zielmodell/Generation, aktueller Gerätezustand,
Linux-Host mit USB-Zugriff, dessen LAN-Adresse und vollständigen Gerätebestand.
Flashen löscht Daten und braucht eine ausdrückliche Freigabe. Tasten am Gerät
und die Browserfreigabe erfordern eine Person vor Ort. Geheimnisse ausschließlich
lokal/sicher eingeben, nicht in Git oder den Abschlussbericht schreiben.

**Hauptziel:** Alexa-ähnliche Gerätebedienung mit lokaler Sprache und lokaler
Befehlsauflösung. Die Webseite `http://127.0.0.1:8088/` am Host (im LAN nur bei geschützter Freigabe über `http://<HOST-IP>:8088/`) ist die zentrale
Geräteverwaltung: Sprechnamen/Räume → Fähigkeiten → Datenpunkte → Geräteaktion.
Ob ein Gerät aus ioBroker, Home Assistant oder einem anderen System stammt, ist
für dieses Modell unerheblich; der Backend-Adapter muss seine Datenpunkte lesen
und schreiben können. Mitgeliefert ist der ioBroker-Simple-API-Anschluss, kein
fertiger Direktadapter für jedes System. Details in Schritt 7.

**Zwischenziel:** Wakeword → deutscher Satz → OpenClaw → hörbare Antwort.
Das prüft nur den Sprachweg. Auch der reale Smart-Home-Test ist ein Zwischenziel.
Beim Show folgt zwingend das gesamte Panel einschließlich Bilderzyklus.
Erst die vollständige [Pflichtliste](#pflichtliste) entscheidet über den Abschluss.

## Wer macht was?

- **Echo:** Mikrofon und Lautsprecher. TECHO5 ist die alternative Gerätesoftware.
  Flashen ersetzt Software auf dem Echo, nicht auf Lampe oder Host.
- **Host:** dauerhaft laufender Rechner. STT macht aus Sprache Text, TTS aus Text Ton.
  Das Relay prüft die Anfrage: Wecker → Erinnerung → lokaler Gerätebefehl →
  sonst OpenClaw-Gateway mit dem Agenten `voice`. Sobald ein Schritt antwortet,
  endet die Suche. Nicht jeder Satz braucht ein KI-Modell.
- **Quellsystem:** kennt die Hardware über einen Treiber (Adapter). Ein Datenpunkt
  ist ein adressierbarer Wert wie „Lampe eingeschaltet“. Der Resolver übersetzt
  den Satz in eine Aktion. Die Webseite verwaltet die Zuordnung, nicht das Funknetz.

## 1. Bestand und Kompatibilität prüfen (noch nichts verändern)

- Dokumentierter Hardwareweg: **Dot 2 / BISCUIT** oder **Show 5 Gen 1 / CHECKERS und Gen 2 / CRONOS**.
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
Host-IP und Zuständigkeiten bekannt (Echo-IP darf bis zum WLAN-Beitritt fehlen). Sonst stoppen und die fehlende Angabe klären.

### 1a. Ein Testgerät auswählen

Frage nach Modell, bisheriger App/Zentrale, gewünschter Funktion und Rückmeldung.
Beginne mit dem [ersten Gerät](smarthome-webui.md#vom-leeren-system-zur-ersten-lampe)
bis einschließlich Punkt 4. Bei fehlendem Steuerweg nicht auf Verdacht flashen.
Ohne echtes Testgerät bleibt der Aufbau blockiert. Sprachbetrieb allein reicht nicht.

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

Beispiel aus dem Projektstamm nach Prüfung des Relay-Codes, als Dienstnutzer
(erzeugt eine Modellanfrage; keine echten Gerätedaten übermitteln):

```bash
PYTHONPATH=relay python3 - <<'PY'
import json, urllib.request
from server import gateway_auth
token, context = gateway_auth()
body = {"model":"openclaw/voice","stream":False,
        "messages":[{"role":"user","content":"Antworte nur mit OK, ohne Werkzeuge."}]}
request = urllib.request.Request("https://127.0.0.1:18789/v1/chat/completions",
    data=json.dumps(body).encode(), headers={"Content-Type":"application/json",
    "Authorization":"Bearer "+token})
with urllib.request.urlopen(request, context=context, timeout=110) as response:
    answer = json.load(response)["choices"][0]["message"]["content"]
if not isinstance(answer, str) or answer.strip().upper() != "OK":
    raise SystemExit("Unerwartete Antwort; Agent und Routing prüfen")
print("Chat-Test OK")
PY
```

Routing zum Agenten zusätzlich im Gateway prüfen. TLS-Fehler → Zertifikat und
Adresse, 401/403 → Zugang und Rechte, 404 → Endpunkt und Port prüfen.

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
`device_tokens` mit je einem eigenen Zufallsschlüssel pro stabiler Echo-ID anlegen; Rechte **0600**.
Unit-Pfad an den tatsächlichen Checkout anpassen; Port **18791** nur im privaten
Netz erlauben. Gateway-Owner-Token bleibt auf dem Host.

Der Resolver muss ab 4a erreichbar sein. Bei unklarem Ausführungsstatus stoppt der Relay statt erneut zu schalten.

**Prüfpunkt:** Dienst startet; POST ohne oder mit falschem Schlüssel liefert 401.
`GET /v1/models` wird vom Relay nicht unterstützt. Positiver Ende-zu-Ende-Test in Schritt 6.

### 4a. Gerätezuordnung ohne Echo testen

Die Geräteverwaltung führt **eine Liste**; sie ist die einzige Quelle und wird
nicht mit dem Backend abgeglichen (siehe
[Geräteliste](smarthome-webui.md#2-die-geräteliste-ist-die-einzige-quelle)).

Jetzt [Geräteverwaltung](smarthome-webui.md) Abschnitte 3–5 **bis einschließlich
E** ausführen. Echo-ID und Gruppen dürfen warten. Installer nur einmal ausführen;
bei vorhandenem Dienst Pfade von Relay und Panel vergleichen. Der Satz-Test muss
genau das gewählte Gerät, den richtigen Zielwert und die richtige ID zeigen.
Keine echte Anfrage über das Relay als Trockenlauf verwenden.
Bei falscher Zuordnung hier korrigieren, nicht die Firmware wechseln.

## 5. Genau einen Geräteweg ausführen

Vor jedem Schreibzugriff Modell, Zustand und Dateien prüfen, Datenverlust
und Rückweg besprechen, verfügbare Daten vorher sichern. Eine erst nach Unlock
mögliche Sicherung schützt nicht vor dem Unlock. Bei vorhandenem TWRP nicht
erneut entsperren; Kompatibilität und Sicherung prüfen. Bei unbekanntem Zustand
stoppen. Bei installiertem TECHO5 direkt zum Prüfpunkt.

### A – Echo Dot 2

[README, Dot-Schritte 1–3](../README.md#4-schritt-1--gerät-prüfen-und-entsperren):
Board/Bootloader prüfen → freigegebener Unlock → Backup außerhalb des Repos und
Prüfsummen → passende Fire-OS-Basis in beide Slots → TECHO5-Dry-Run → Installation.
**Vor dem Wipe sichern**, nicht erst auf das spätere Installer-Backup warten.
Keine Show-Images benutzen.

### B – Echo Show 5

**Gen 2 oder bereits TECHO5 auf Gen 1/2:** [Board, Update und Amazon-Weckwort „Computer“](show-computer.md). Für Gen 2 keine CHECKERS-Dateien benutzen.

**Nur Gen 1 ab Werk:**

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

Nach WLAN-Beitritt die aktuelle Echo-IP für das Setup ermitteln. Die Anmeldung am Relay
hängt vom individuellen Schlüssel ab, nicht von der Echo-IP.

Setup-Seite am Gerät öffnen, Browser physisch freigeben. Eintragen:

- direkter Sprachmodus; STT `<HOST-IP>:10302`, TTS `<HOST-IP>:10201`;
- Sprache `de`, Stimme `de_DE-kerstin-low`;
- Chat-Basis `http://<HOST-IP>:18791/v1`, Modell `openclaw/voice`;
- **Relay-Geräte-Token**, nicht Gateway-Token.

[Dot-Einstellungen](../README.md#9-schritt-6--dot-konfigurieren) oder
[Show-Einstellungen](echo-show-5.md#8-sprach-backend-über-die-freigegebene-setup-seite).
Speichern und Werte zurücklesen. Bei beiden Show 5 [Amazon-Computer](show-computer.md) wählen oder ein vorhandenes Weckwort einstellen, eine harmlose Frage stellen.

**Prüfpunkt:** Wakeword → verständliches STT-Transkript → Relay/Agent-Antwort →
hörbare Ausgabe. Logs diesen Stufen zuordnen. Danach Setup-Seite schließen.
**Beide Show 5:** [Stilles Ende je ID aktivieren](../relay/README.md#show-nachhören-bei-gesprächsende-beenden). Für CRONOS bzw. beide Shows den [gemeinsamen Filter](../host/show-guard/README.md) statt des einfachen Onset-Add-ons wählen; dann den folgenden Onset-Absatz überspringen.

**Show 5 Gen 1 / CHECKERS: jetzt [Nachhören einrichten](../host/show-onset/README.md).**
Direktmodus beibehalten. Erst die 5/60-Werte einstellen, dann nach Freigabe
das Mikrofon-Add-on und den Host-Empfänger installieren. Die Werte allein
verlängern eine laufende Nachfrage nicht. Eine Nachfrage ohne erneutes
Weckwort über 10 Sekunden testen. Beim Dot diesen Show-Schritt überspringen.

**Der Sprachweg ist nach diesen Tests geprüft.** Weiter zur Geräteintegration; die Hauptaufgabe
Smart-Home-Steuerung ist damit noch nicht fertig.

## 7. Hauptaufgabe: Geräte integrieren und per Sprache steuern

Setze [Geräteintegration und Webseite :8088](smarthome-webui.md) ab Abschnitt 5 F fort.
Die Webseite verwaltet herstellerunabhängig Geräte und deren Datenpunkte.
Der mitgelieferte Backend-Weg liest/schreibt diese über ioBroker Simple API.
Für Home Assistant oder andere Quellen gibt es zwei Wege: deren Zustände/Aktionen
über eine geprüfte Integration in ioBroker bereitstellen oder einen direkten
Backend-Adapter implementieren. Nur eine fremde URL einzutragen übersetzt kein
Protokoll. Home-Assistant-Entity-ID und ioBroker-Datenpunkt sind nicht dasselbe.

Die physische Geräteanbindung geschieht im Quellsystem; die Webseite ergänzt
Sprechname, Raum, Fähigkeiten und Zielzuordnung. Sie ersetzt nicht Zigbee-Pairing,
Gerätetreiber oder die Authentifizierung einer fremden API.

1. Den in 4a geprüften Resolver und das Panel weiterverwenden, nicht neu installieren.
2. ioBroker-Adresse, Katalog, Sprechnamen, Räume und Datenpunktziele prüfen.
3. Geräteeigenschaften verifizieren: Ein/Aus, Helligkeit, Farbe, Soll-/Isttemperatur.
   Datentyp, Wertebereich und Schreibbarkeit müssen zum jeweiligen Adapter passen.
4. Für raumlose Befehle stabile Echo-ID in `proxy.json.device_tokens` und Raum-/Gruppenmap
   eintragen. Das ist keine Mikrofon-Abstimmung.
5. Erst Dry-Run, dann genau ein freigegebener physischer Test; Vorzustand wiederherstellen.

**Prüfpunkt Smart Home:** Richtiger Datenpunkt, bestätigte reale Wirkung
und korrekte gesprochene Antwort für die benötigten Gerätefähigkeiten.
HTTP 200 allein ist kein Schaltbeweis. Nicht aufgelöste Befehle können an den Agenten
gehen; den [Rückweg über das gleiche Skript](../relay/README.md#geräteaufträge-des-sprachagenten) mit einer umformulierten Messfrage prüfen.

## 8. Pflicht beim Show: Show-Bilder und native Gerätebedienfelder

Nur Show: [Show-Panel](show-panel.md). Dot hat keinen Bildschirm.

1. Show-API-Key aus dem **eigenen** Backup, SSH-Key und Add-on-Fähigkeiten prüfen.
2. Go-Add-on bauen, freie UID ermitteln, manuell installieren; `/health` prüfen.
3. `.venv-panel`, Pakete und DejaVu-Schriften einrichten; Unit-Pfade/IPs anpassen.
4. Bildzyklus/Keepalive starten; Vollbild, Text/Zurück und Rückkehr zur Uhr testen.
   [Bilder aus/an und Statusfrage](show-panel.md#automatische-bilder-per-sprache-pausieren) prüfen, Ausgangszustand wiederherstellen.
5. Erst danach den Katalog aus Schritt 7 nutzen, Show-Gerätedienst und synchronen
   [Resolver-Hook](../host/show-panel/smarthome-hook.md) einrichten.
6. Eine passende Geräteseite anzeigen, dann Bedienung pro vorhandener Fähigkeit
   einzeln und mit Freigabe testen. Grenzen in der Panel-Anleitung beachten.

Die [nativen Gerätekacheln](show-panel.md#native-gerätekacheln-mit-tessera) für alle geeigneten Kataloggeräte einrichten. Messfrage und Schaltbefehl getrennt testen; der native Touch-Rückweg läuft über ESPHome.

**Abhängigkeit:** Add-on-Gerätetouches laufen durch `image_cycle.py` auf **18091** zum
Gerätedienst auf **18094**. Bilddienst nicht einfach abschalten, wenn Buttons
weiter funktionieren sollen. Aktuell kein separater Event-only-Modus.

**Prüfpunkt:** Bei aktivierter Anzeige Bild alle 5 Minuten, 60 s sichtbar; Text pausiert den Timer;
Geräteseite 60 s; Bildzyklus überschreibt sie nicht. Anzeige ist kein Zustandsnachweis.

## 9. Wecker, Erinnerungen und mehrere Echos

- **Timer:** „Stelle einen Timer auf eine Minute“ sagen. Am Echo über `list_timers`
  den laufenden Timer prüfen, den Ablauf hören und stoppen. Einen zweiten Timer mit
  `cancel_timers` abbrechen und seine Entfernung prüfen. Keine fremden Timer löschen.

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

## 10. Abschluss und Übergabe

- Dienste aktiviert; Betrieb ohne Login sicherstellen (z. B. freigegebenes User-Lingering).
- Nach einem vereinbarten Host-/Geräteneustart die tatsächlich eingerichteten Funktionen
  erneut prüfen. Nicht für Dokumentationsarbeit laufende Geräte neu starten.
- Betreiber erhält gewählten Geräteweg, Versionen, Pfade, Dienste, private Backuporte,
  bestandene Tests und offene Punkte; **keine Secrets**.
- Rückweg aus der jeweiligen Geräteanleitung festhalten. Kein funktionierender
  Zweitslot und kein kompletter Stock-Restore ohne Prüfung versprechen.

## Pflichtliste

**„Baue das nach“ bedeutet den vollständigen Funktionsumfang der vorhandenen Hardware.**
Vor Beginn alle Geräte und Fähigkeiten erfassen. Diese Liste als Arbeitsprotokoll kopieren,
für jedes Gerät wiederholen und Sammelpunkte in Einzeltests aufteilen. Die Schritte 1–10
bestimmen die Reihenfolge. Detailanleitungen ergänzen diese Liste, sie ersetzen sie nicht.

Pro Test festhalten: **Gerät · Funktion · Status · Soll/Ist und Nachweis · nächster Schritt**.
Status: **offen**, **eingerichtet, ungetestet**, **blockiert** (Grund nennen), **bestanden**
oder **hardwarebedingt nicht zutreffend** (begründen, etwa kein Display am Dot).
Fehlende Software, Adapter, Rechte, Freigaben oder ein nicht unterstütztes Modell sind
Blocker, keine Ausnahmen. Niemals ohne Freigabe flashen, schalten oder neu starten.
Keine Geheimnisse ins Protokoll. **Nur fertig melden, wenn alle zutreffenden Einzeltests
bestanden sind.** Ein früherer Projektbericht ist kein Nachweis für eine neue Installation.

### Jeder Echo und sein Host

- [ ] Modell, Firmwarestand, Backup und Rückweg geprüft; passenden Geräteweg dokumentiert.
      Funktionierende Firmware nicht nur für den Test neu flashen.
- [ ] Reales Gerät integriert, Befehlsziel und Rückmeldung getrennt geprüft. [Geräteverwaltung](smarthome-webui.md)
      auf Port 8088 erreichbar; Namen, Räume, Gruppen und alle vorhandenen Fähigkeiten zugeordnet.
- [ ] Gateway und Agent `voice` antworten; STT und TTS separat getestet; Relay erreichbar.
      Vor dem Flashen löst der Dry-Run einen Satz zum richtigen Ziel auf, ohne zu schalten.
- [ ] Show: [5/60-Abnahme](../host/show-onset/README.md#4-abnahme) einschließlich Stille, langer Nachfrage, nativer Werkzeuge und Mikrofonstatus im Leerlauf bestanden.
- [ ] WLAN, individueller Geräte-Schlüssel, Wakeword, deutscher Sprachdialog, hörbare Antwort und Nachhören geprüft.
- [ ] Eindeutigen lokalen Befehl ohne Modell ausführen. Ausgangszustand erfassen, mit Freigabe
      schalten, reale Wirkung und Rückmeldung prüfen, Ausgangszustand wiederherstellen und prüfen.
      Pro Fähigkeit wiederholen: Ein/Aus, Dimmen, Farbe, Sollwert; Sensoren nur auslesen.
      Raumbezug („Licht an“) und Gruppen gegen die tatsächlichen Zielgeräte prüfen.
- [ ] Timer starten, auflisten, abbrechen und einen kurzen Timer auslösen lassen. Wecker mit
      mehrdeutiger Uhrzeit testen: Rückfrage beantworten, Gerätezeit in der Liste kontrollieren,
      Klingeln, Stoppen und Löschen prüfen. Eine KI-Bestätigung allein genügt nicht.

### Jeder Echo Show – vollständiges [Show-Panel](show-panel.md)

- [ ] Add-on, Keepalive, Bild- und Gerätedienst sowie Resolver-Hook installieren. Vom Host
      eine Vollbildkarte senden und Touch-Rückweg prüfen, ohne Bedienung zum Start am Show.
- [ ] Zwei freie Zeitmarken beobachten: **:00, :05, :10, …, :55** nach Uhrzeit, nicht fünf
      Minuten ab Dienststart. Aktuelle Bilder und Nachrichten aus den Quellen prüfen, Wiederholungen
      vermeiden. Ohne Eingriff **60 Sekunden** Vollbild, danach normale Uhr. Uhr und X sichtbar.
- [ ] „Text lesen“ oben links öffnen, über das Ende der Bildminute hinaus lesen, zurückgehen:
      nur die Restzeit läuft weiter. Schutzgrenze für vergessene Textseiten: 10 Minuten. X testen.
- [ ] Nach erfolgreichem Sprach-Schaltbefehl erscheint automatisch die passende Geräteseite für
      60 Sekunden. Über eine Rastergrenze testen: kein Bild überschreibt sie; am nächsten freien
      Termin läuft der Bildzyklus weiter. Dry-Run zeigt nichts. Frische Messfragen zeigen den Sensor, beim Thermostat auch die Sollregelung. Die Frage selbst darf nichts verstellen.
- [ ] Touch einzeln testen: Schalter, Dimmer, Warm/Neutral/Kalt und Rot/Gelb/Blau, Thermostat
      mit 0,5-°C-Schritten innerhalb der Gerätegrenzen, Istwert und reine Sensoranzeige.
      Reale Wirkung kontrollieren und Teständerungen zurücknehmen.
- [ ] Erinnerung per Sprache setzen, Ziel-Show, Bestätigung und **Ton und Text bei Fälligkeit**
      prüfen. Der Standardweg adressiert einen konfigurierten Show; fehlende Zuordnung weiterer
      Shows als Blocker ausweisen, nicht als erfolgreiches Routing melden.

### Geräteverbund und Übergabe

- [ ] Bei mehreren Echos: Hauswort, Nearest, Raumzuordnung und Gruppen testen. Nur ein Echo
      antwortet, genau eine Aktion erfolgt, kein fremder Raum schaltet.
- [ ] Patchfreiheit prüfen: Echo-Relay über die reguläre Gateway-API, lokale Gerätebefehle
      über den eigenständigen Resolver. Keine OpenClaw-Programmdateien durch den Aufbau
      verändert, keine fremde Sprach-Bridge vorausgesetzt. Nach Updates beide Wege prüfen.
- [ ] Nach vereinbartem Neustart Autostart und Funktionen erneut prüfen, beim Show auch
      die nächste Bildmarke und Touch. Protokoll mit allen Einzeltests und offenen Punkten übergeben.

## Auftrag zum Kopieren an eine neue KI

> OpenClaw und ein Modell laufen bereits. Lies in diesem Repository zuerst
> docs/START-HERE.md. Ändere niemals OpenClaw-Programmdateien. Installiere weder
> fremde Sprach-Bridges noch OpenClaw-Patches. Ermittle mein Echo-Modell und den vorhandenen Hostzustand.
> Arbeite die passende Reihenfolge Schritt für Schritt mit Prüfpunkt ab.
> Kläre zuerst das Testgerät und die Gerätequelle. Prüfe Gateway, Sprachdienste,
> Relay und Gerätezuordnung auf Port 8088 vor dem Flashen. Teste danach Sprache
> und reale Gerätewirkung getrennt. Arbeite die Pflichtliste vollständig ab.
> Beim Show immer das gesamte Panel einschließlich 5-Minuten-Bildern einrichten.
> Melde für jeden Punkt Status und Nachweis. Prüfe, welche Backends direkt unterstützt sind und wo
> eine Integration oder ein Adapter nötig ist.
> Übernimm keine fremden Namen, Räume, IPs oder Geheimnisse. Frage vor Flashen und
> realen Schalt-Tests. Melde nur nachgewiesene Ergebnisse und stoppe bei einem Blocker.
