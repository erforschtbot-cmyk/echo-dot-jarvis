# Dokumentationsprüfung: Neuaufbau ohne Chatkontext

## Nachtrag 19.12.2026

[Beide Show 5 und Amazon-Computer](show-computer.md): Import mit beiden gepinnten Paketen geprüft, erzeugte system-Verzeichnisse bytegleich mit den Installationsquellen. Relay-Schweigefilter als Opt-in, nicht automatisch aktiv. 16 Offline-Tests bestanden. Kein erneuter Werksflash oder kompletter Neuaufbau. Der öffentliche Standard-Relay ist kein Abbild privater Mehrport-Dienste: je Show eigene ID, gleiche Basis-URL möglich; getrennte Panel- und Erinnerungsrouten nicht voraussetzen.

## Historischer Ausgangsstand

Stand: **2026-12-12**, Ausgangsstand `5ddfb93`. Geprüft wurden README,
alle Dokumentationskapitel, Konfigurations-/Unit-Beispiele und die dafür
maßgeblichen Installer-, Relay- und Panel-Codepfade. Voraussetzung: OpenClaw
und ein Modell laufen bereits. Kein Firmware-Flash und keine Live-Änderung.

## Behoben

- Ein verbindlicher Einstieg: [START-HERE.md](START-HERE.md), mit getrenntem
  Dot-/Show-Weg, Sprachtest als Zwischenziel, Smart Home als Hauptaufgabe und
  verbindlichem Show-Panel bei vorhandener Show-Hardware.
- Prüfpunkt und Stop-Bedingung je Phase; kein Show-Add-on vor funktionierender Sprache.
- Dot: Backup vor dem ersten Wipe ausdrücklich vorangestellt; Firmware-Pin auch
  in den ausführbaren Beispielbefehlen gesetzt.
- Show-Units verwenden jetzt die in der Anleitung angelegte `.venv-panel`.
- Show: Font-Abhängigkeit, freie UID, echte Backup-Pfade, Hook-Einbau und fehlende
  Resolver-Pakete beim Toggle-Fallback erklärt.
- Beispiel für „Text lesen“ entspricht dem Code (`y=0.09`).
- Persönliche Gerätenamen/Räume nicht mehr als Einrichtungsvoraussetzung;
  feste Raum-Overrides und private ioBroker-Fallback-IP aus dem Beispielcode entfernt.
- Dokumentierte Gerätearten auf den tatsächlich vorhandenen Code eingeschränkt.
- Risiken der ungeschützten Event-/Geräteendpunkte und der Ein-Show-Erinnerungsroute
  ausdrücklich beschrieben; `token`-Feld nicht als Schutz ausgegeben.
- Rückweg stoppt auch den Gerätedienst; keine pauschale Löschanweisung mehr.
- Offline-Prüfer umfasst jetzt auch `scripts/`, nicht nur die anderen Verzeichnisse.

## Noch keine universelle Fertiglösung

Diese Punkte sind **offene Entwicklungs-/Portierungsarbeiten**, keine
Installationsschritte, die eine neue KI stillschweigend als erledigt behandeln darf:

1. **Relay-Portabilität:** HTTPS-Loopback, JSON-Konfiguration, bestimmter SecretRef
   und Agent `voice` sind im Code festgelegt. Andere funktionierende OpenClaw-
   Installationen brauchen eine geprüfte Anpassung; kein generischer Installer.
2. **Add-on-Build:** Go 1.27.0 steht im Beispiel, aber kein vollständig gepinnter
   SDK-/Toolchain-Build mit Neuaufbau-Nachweis. Show-Firmware-Pin allein reicht nicht.
3. **Gerätearten:** Rollladen-Positionssteuerung fehlt. Farbtemperatur ist kein
   implementierter Kelvin-/Mired-Schreibweg. RGB-Presets benötigen `color` und
   den Dimmerzweig; reine Sensoren erscheinen nicht durch einen Schalt-Hook.
4. **Datenverträglichkeit:** `caps`, `capTargets`, Typen, Einheiten, Wertebereiche
   und Schreibbarkeit müssen am Zieladapter geprüft werden. Keine beliebigen
   Geräte mit identischem Namen übernehmen. Typtext/Icon enthalten noch Namensheuristiken.
5. **Status/Fehler:** `set_plain()` protokolliert Schreibfehler, die Seite kann
   trotzdem einen neuen Ergebniswert zeigen. `toggle()` wertet das Resolver-
   Ergebnis nicht aus. Fehlende Werte werden teils als AUS dargestellt.
   Anzeige nicht als bestätigten Gerätestatus verwenden.
6. **Parallelität:** Die Hold-Datei verhindert neue Bildstarts während der
   Geräteseite. Übernahme einer bereits laufenden Bild-/Textseite ist nicht
   vollständig abgesichert: der Bildtimer kann trotzdem `close` senden
   (`pause_started` gehört zur Textpause). Diesen Überschneidungsfall separat
   testen; keine ausnahmslose „kein Überschreiben“-Garantie.
7. **Netzschutz:** 18090/18091/18094 haben keine Request-Authentifizierung;
   18094 kann Schaltaktionen auslösen. Netz-/Firewall-Beschränkung ist Pflicht.
8. **Erinnerungen:** Ein fest konfigurierter Show, keine Zuordnung zum sprechenden
   Echo, kein Dot-only-Weg; kleiner Parser ohne robuste Datum-/Zeitvalidierung.
   Erfolgreiches API-Senden ersetzt nicht den Test zur Fälligkeit.
9. **Katalog/Hook:** Katalog wird nur beim Start geladen; Resolver-Update kann
   manuell ergänzten Hook entfernen. Teilnamensuche kann mehrdeutig sein.
10. **Neuaufbau-Abnahme:** Kein frischer Host installiert, keine neuen Geräte
    geflasht. Externe Modell-/Firmwarequellen und Lizenzen bleiben Abhängigkeiten.
    Signaturen, Boardkompatibilität und physische Funktion am Ziel erneut prüfen.

## Prüfungen und Aussagegrenzen

`python3 tools/check_docs.py` prüft Python-/Shell-Syntax, JSON-Dateien,
Codeblock-Paare, lokale Linkdateien und einige private Kennungsmuster.
`git diff --check` prüft Formatierungsfehler. Beide sind **keine** Hardware-,
Sicherheits-, Firmware-Download- oder vollständigen Secret-Audits.

Die Startanleitung unterscheidet deshalb „dokumentierter Weg“, „lokal geprüft“
und „physisch abgenommen“. Die komplette Kette darf erst nach den Prüfpunkten
auf dem neuen System als funktionsfähig gemeldet werden.


Zusätzlicher Offline-Test: `python3 tools/test_panel_examples.py` prüft fünf
Szenenverträge mit simulierten Katalog-/ioBroker-Werten (Schalter, Licht-Presets,
numerischer Fallback, Thermostatgrenzen, Sensor/fehlender Raum), ohne Gerätezugriff.
Die sechs zentralen Projekt-/Modell-/OpenClaw-Dokumentationsquellen wurden per HTTP
geprüft; die OpenClaw-HTML-Seite lieferte 403, ihre `.md`-Fassung war erreichbar.
Das prüft keine Firmware-Assets, XDA-Freigaben oder vollständigen Modell-Downloads.


Die Geräteverwaltung wurde außerdem gegen den gepinnten `panel.py`, `localmap.py`
und `settings.py` geprüft: echte UI-Beschriftungen, Alias-/smartName-Aufnahme,
Fähigkeitsziele, Gruppen-ID und Cache-Neuaufbau. Datenpunktmodell und
herstellerunabhängiges Ziel werden vom aktuell mitgelieferten Simple-API-Backend
getrennt; ein direkter Universaladapter wird nicht behauptet.


Wecker-Sprachweg: Das Relay wurde mit `Wecker um 6:30`, `7`, `7 abends`,
`5 morgens`, `2` plus Rückfrage `nachts`, `2 nachts` und `in 8 Stunden` als
Tool-Call-Antwort geprüft. Die Geräteausführung und ein realer Alarm wurden
nicht gestartet; die Rückmeldung nach dem Tool-Ergebnis ist deshalb weiterhin
eine Geräte-/Live-Abnahme.
