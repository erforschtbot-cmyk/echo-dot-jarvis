# Geräte integrieren: zentrale Geräteverwaltung auf Port 8088

## Was sie ist – und was nicht

Die Seite ist **kein OpenClaw-Control-UI-Panel**, keine TECHO5-Seite und kein
ioBroker-Adapter. Sie ist das einzelne Python-Programm
`local-smarthome/panel.py` aus dem [festgelegten Quellordner](https://github.com/erforschtbot-cmyk/xiaozhi-openclaw-local-voice/tree/229ee277e72afb49c76491af8b133a611deb0a5b/local-smarthome),
als systemd-Userdienst auf dem OpenClaw-/Sprachhost.

Sie verwaltet die Daten des gemeinsamen lokalen Smart-Home-Resolvers:

- Geräte/Katalog und Livewerte aus ioBroker Simple API,
- Sprechnamen und ausgeblendete Geräte,
- Räume und gezielte Datenpunkt-Overrides,
- Gruppen von Aktoren pro Sprachgerät/Assistenten-ID,
- Satz-Test als `dry_run` – zeigt das Ziel, schaltet aber nichts.

**Diese Verwaltung und die Gerätesteuerung gehören zum Hauptaufbau.** Ein
bestandener Sprachtest allein ist noch kein fertiger Smart-Home-Assistent.
Hersteller und Gerätename bestimmen nicht die Funktion: entscheidend sind
**Fähigkeiten**, deren **Datenpunkte** und ein funktionierender **Backend-Anschluss**.

## 1. Das Prinzip: ein Gerät, mehrere Fähigkeiten

Ein Gerät besteht aus einem frei gewählten Sprechnamen, einem Raum und seinen
lesbaren/schreibbaren Funktionen. Jede Funktion bekommt ein eindeutiges Ziel:

- **Schalter:** Ein/Aus → schreibbarer Schalt-Datenpunkt plus Statusrückmeldung.
- **Dimmer/Licht:** Ein/Aus und Helligkeit; bei Unterstützung auch Farbe und Farbtemperatur,
  jeweils eigene Datenpunkte. Ein einzelnes Schaltziel reicht nicht zum Dimmen.
- **Thermostat:** Solltemperatur schreiben, Isttemperatur lesen; bei vorhandenem Schaltziel auch Ein/Aus.
- **Sensor:** Messwert lesen, Einheit anzeigen; kein erfundener Ein/Aus-Schalter.
- **Weitere Geräte:** weitere Fähigkeiten benötigen auch Unterstützung im
  Resolver und ggf. Show-Bedienfeld. Ein eingetragenes Ziel allein erzeugt keine
  neue Steuerlogik. Aktuelle Show-Grenzen: [Gerätebedienfelder](show-panel.md#typen-und-bedienung).

Namen, Hersteller und Räume sind frei. Nicht die persönlichen Gerätenamen einer
Referenzinstallation übernehmen. Was die Stimme anspricht, ordnet die Verwaltung
über Namen/Fähigkeit dem echten Ziel zu.

## 2. Die Geräteliste ist die einzige Quelle

```text
Geräteverwaltung :8088
   │  führt die Liste: Name · Raum · Fähigkeit → ein Ziel
   ↓
geraete.json  (eine Datei, nur von der Verwaltung geschrieben)
   ↓
Echo-Sprachbefehl → Resolver → Ziel → Geräteaktion + Rückmeldung
```

Die Geräteverwaltung führt **eine Liste**. Diese Liste ist die einzige Quelle für
alle Geräte. Ein Eintrag besteht aus: Name, Raum und den Fähigkeiten mit je einem
Ziel (Datenpunkt).

**Es gibt keinen Abgleich.** Nichts wird aus ioBroker, Alexa oder Home Assistant
übernommen oder überschrieben. Ändert sich dort etwas, bleibt die Liste, wie der
Besitzer sie hat.

- **Neue Geräte** erscheinen nur als Vorschlag und kommen erst durch Bestätigung
  in die Liste. Nichts wird ungefragt aufgenommen.
- **Fällt ein Gerät weg**, bleibt der Eintrag stehen und wird als nicht erreichbar
  gekennzeichnet. Gelöscht wird nur vom Besitzer.
- **Namen sind eindeutig.** Ein Name steht genau einmal in der Liste.

Das Ziel ist eine Adresse, die das jeweilige Backend versteht. Welches System
dahintersteht, entscheidet der Besitzer: ioBroker ist nur ein Beispiel, Home
Assistant oder etwas Eigenes sind gleichwertig, solange Lesen und Schreiben
funktionieren. Die Liste selbst kennt kein Protokoll.

**Fachlich herstellerunabhängig, technisch nicht automatisch jedes Protokoll:**
Der mitgelieferte Resolver spricht ioBroker Simple API (`get`, `set`). Ein anderes
Backend braucht einen passenden Adapter: Ziele lesen, Werte schreiben, Fehler
zurückgeben. Ein Universal-Installer dafür existiert hier nicht; die Liste bleibt
davon unberührt.

**Vorschläge stammen aus dem Backend.** Die Verwaltung darf dort nachsehen und
Neues anbieten — sie übernimmt es aber nicht selbst. Ohne Klick des Besitzers
ändert sich die Liste nicht.

**Lokal bedeutet:** Sprache und Resolver arbeiten auf dem Host. Ob die eigentliche
Geräteaktion lokal ist, hängt vom Adapter ab. Für das Ziel „lokal außer KI“ lokale
Geräteprotokolle/Integrationen wählen; `alexa2` oder andere Cloud-Wege nicht als
lokal/offline ausgeben. Ein Amazon-Konto ist für den lokalen Echo-Weg nicht nötig.

## 2a. Statusfragen

„Ist die Waschmaschine an?“, „Ist das Licht im Schlafzimmer aus?“ und
„Wie ist der Status vom Wasserkocher?“ beantwortet der Resolver lokal, ohne Modell.

Wichtig: Die Frage wird **über denselben Weg wie ein Schaltbefehl** aufgelöst – als
Trockenlauf. Es wird also genau der Eintrag und genau das Ziel benutzt, das auch
„schalte … an“ verwenden würde. Geschrieben wird dabei nichts.

- Ein bestätigter Wert wird als Zustand gesprochen („Waschmaschine ist aus.“).
- Ohne Bestätigung des Backends heißt es ausdrücklich „letzter Schaltwert … nicht bestätigt“.
- Mehrdeutige Namen oder nicht lesbare Ziele werden benannt, nicht geraten.

Damit kann eine Abfrage nie ein anderes Ziel treffen als der Schaltbefehl.

## Vom leeren System zur ersten Lampe

Beispiel: „Schalte Leselampe an“. Namen sind Beispiele, keine gültigen IDs.

1. Modell, Funkstandard und bisherige App/Zentrale erfragen. Eine Zigbee-Lampe
   braucht einen kompatiblen Koordinator oder eine Bridge. Ein bereits gekoppeltes
   Gerät nicht zurücksetzen; zuerst die vorhandene Zentrale integrieren.
2. Noch kein Quellsystem? Mit dem Betreiber den Weg aus Abschnitt 2 wählen.
   Für den mitgelieferten Weg [ioBroker](https://www.iobroker.net/) nach der
   Anleitung des Zielsystems installieren oder eine vorhandene Instanz nutzen.
   In Admin unter Adapter die zur Zentrale passende Integration auswählen,
   Instanz einrichten und nach Herstelleranleitung verbinden. Nur neue Geräte
   nach Freigabe anlernen. Verbindung und Erscheinen unter Objekte prüfen.
3. In Objekte den echten Schaltzustand suchen. Lampe vor Ort nach Absprache
   umschalten, Wertwechsel beobachten und zurückstellen. Erwartet: Boolean,
   lesbar und schreibbar, z. B. Rolle `switch.light`. Ein reiner Messwert
   oder ein selbst angelegter leerer Datenpunkt steuert keine Lampe.
4. Simple-API-Instanz einrichten oder prüfen, Zugriff auf vertrauenswürdige
   Hosts begrenzen. Vom Relay-Host über `/get/<URL-kodierte-Objekt-ID>` lesen
   und mit dem Wert in Admin vergleichen. Keine Zugangsdaten in URLs schreiben.
5. „Leselampe“ über Alias oder smartName bekannt machen (Abschnitt 3).
   Panel installieren (4), Raum und Fähigkeit prüfen (5 A–E). Der Satz-Test
   muss genau die geprüfte ID, `onoff` und EIN ergeben. Zurück zu START-HERE,
   Schritt 5. Die reale Sprachprobe aus 5 F folgt erst nach dem Sprachaufbau.

**Wann ein Skript schreiben?** Bei passendem Adapter und Ziel gar nicht.
Fehlt nur ein Name, Metadaten ergänzen. Bei anderem Protokoll zuerst prüfen,
ob eine bestehende Integration reicht. Andernfalls separat implementieren:
Inventar und Istwert lesen → erlaubte Fähigkeit, Typ und Grenzen prüfen →
im Trockenlauf nur Ziel und Wert ausgeben → nach Freigabe einmal ausführen →
Rückmeldung mit Zeitlimit auswerten. Bei unklarem Ausgang keinen zweiten
Schaltversuch auslösen. Mit simulierten Werten auch unbekannte IDs, falsche
Typen und Zeitüberschreitung testen. Ohne unterstützten Adapter hier stoppen.

## 3. Backend vorbereiten

1. Gerät im Quellsystem integrieren und dort eine erlaubte Funktion testen.
   Pairing/Adaptereinrichtung geschieht dort, nicht auf der Webseite `:8088`.
2. Für den mitgelieferten Weg die ioBroker-Simple-API bereitstellen; echte Adresse
   und Port prüfen (oft **8087**, nicht die Gerätewebseite **8088**).
3. Pro Fähigkeit die existierende Objekt-ID, Typ, Rolle, Einheit, Grenzen,
   Schreibbarkeit und aktuellen Wert feststellen. Kein Aktorziel raten.
4. Ziele für den Katalog kenntlich machen: lokale Alias-Struktur oder `smartName`
   wie unten. Erst ein Gerät vollständig abnehmen, danach die weiteren.

Die Verwaltung entdeckt im gepinnten Code nicht einfach jeden beliebigen
Adapterzustand als neues Gerät. `localmap.py` liest Alias-Ziele und Objekte mit
`common.smartName`; zusätzlich kann ein vorhandener Alexa-Katalog einfließen.
**Der Alexa-Katalog ist kein Muss:** lokale Alias-/smartName-Ziele reichen.

### Lokales Gerät für die Erkennung beschreiben

In ioBroker vorhandene Metadaten gezielt ergänzen, nicht komplette Objekte
überschreiben. Zwei unterstützte Wege:

- **Alias-Gruppe:** `alias.0.<RAUM>.<GERAET>.<FUNKTION>`; Geschwister gehören zu
  einem Gerät. `common.alias.id` verweist auf den echten Datenpunkt. Rolle,
  Datentyp und Schreibbarkeit korrekt setzen; ein gemeinsamer `smartName` kann
  den Sprechnamen vorgeben. Ohne ihn nutzt dieser Code den Alias-Pfad.
- **Direktes Objekt:** `common.smartName` als String oder z. B.
  `{"de":"<SPRECHNAME>"}` am echten Ziel. Fähigkeiten desselben Geräts brauchen
  konsistente Zuordnung. Kein Alexa-Login ist allein für diese Metadaten nötig.

Erkannte Rollen im lokalen Mapper:

- `switch`, `switch.light`, `switch.power`, `switch.outlet`, `socket` → `onoff`
- `level.dimmer` → `brightness`
- `level.color.rgb` → `color`
- `level.color.temperature` → `colortemp`
- `level.temperature` → `setpoint`
- `value.temperature` mit `write=false` → `temperature`

Für Messwerte gibt es außerdem Feuchte/Leistung/Spannung/Strom; die Aufnahme in
den Katalog bedeutet nicht, dass jede Messart bereits eine eigene Show-Seite hat.

**Wichtig:** Der Mapper übernimmt häufig den echten Ziel-Datenpunkt des Alias,
nicht den Alias selbst. Auf Alias-Umrechnungen daher nicht blind vertrauen.
Skalen/Formate am tatsächlich geschriebenen Ziel prüfen (z. B. Helligkeit 0–100
gegen 0–254, RGB-Hex gegen andere Farbmodelle, Kelvin gegen Mired).

## 4. Echo-only installieren

Das Repo enthält einen kleinen Installer, der **nur** Resolver und Webseite aus
dem kanonischen, gepinnten XiaoZhi-Stand übernimmt – keine ESP32-Firmware,
keine XiaoZhi-Bridge und keine OpenClaw-Patches:

```bash
# Im Projektstamm; zuerst die geprüfte Basisadresse eingeben:
read -r -p "Simple-API-Basisadresse: " api
bash scripts/install-smarthome-panel.sh --panel-host 127.0.0.1 --iobroker-url "$api"
```

Dieses Beispiel bindet nur lokal: Browser auf dem Host unter
`http://127.0.0.1:8088/` verwenden. Für LAN-Zugriff vor Installation den
Zugriff per Firewall beschränken und die Option `--panel-host 127.0.0.1`
weglassen (Standard: alle Interfaces). Keine Internetfreigabe.

Getesteter Quell-Pin:
`229ee277e72afb49c76491af8b133a611deb0a5b`.
Das Skript klont genau diesen Stand in einen Cache, prüft den Commit, kopiert
die Python-Quellen/HassIL-Satzvorlagen, legt neutrale Konfigurationsdateien an,
erzeugt eine eigene venv (`hassil==3.12.1`, `pyyaml==6.0.3`), rendert die Unit,
startet sie und prüft lokalen HTTP-Zugriff.

Der Installer ergänzt die gepinnten Quellen um die feste Geräteliste
(`geraete.json`, `deviceindex.py`, `devices_export.py`) und richtet den
Zehn-Minuten-Abruf ein. Beim ersten Lauf entsteht eine leere Geräteliste. Vorhandene Listen bleiben erhalten.
Unter „Neu in ioBroker“ die gewünschten Geräte prüfen und einzeln übernehmen.
Auch bei Hörfehlern sucht die KI nur in den übernommenen Einträgen und übergibt den
vollständigen korrigierten Satz an [denselben Ausführer](../relay/README.md#geräteaufträge-des-sprachagenten).

Es überschreibt **nicht** vorhandene `bridges.json`, `rooms_overrides.json` oder
`room-map.json`. Python-Quellen werden aktualisiert. Daher vor einem späteren
Update Laufzeitverzeichnis sichern und Upstream-Unterschiede prüfen.
Der Installer benötigt auch `scripts/prepare-echo-resolver.py` und `scripts/echo-home`.
Er ergänzt die gepinnten Kopien um den [Anzeige-Hook](../host/show-panel/smarthome-hook.md)
und den eindeutigen Abgleich getrennter Wörter bei Temperaturfragen. Bei abweichenden
lokalen `control.py`/`smarthome_cli.py` stoppt er: Änderungen vergleichen und zusammenführen.
Die Basisadresse ohne Zugangsdaten steht für CLI und Suche unter
`~/.local/share/echo-jarvis-smarthome/api-url`. Abweichende Umgebungsvariablen oder
Einstellungen in der Geräteverwaltung prüfen; alle Wege müssen dieselbe Quelle nutzen.

Optionen:

```text
--panel-host 127.0.0.1   nur lokal statt LAN
--panel-port 9000        anderer Port
--source-dir /checkout   vorhandenen Checkout des exakten Pins verwenden
--no-start               Dateien/Unit schreiben, aber Dienst nicht starten
```

`--skip-venv` ist nur für isolierte Installerprüfungen; nicht für einen echten
Aufbau. Der Installer ändert keine OpenClaw-Konfiguration und schaltet keine
Geräte.

### Was der Installer an den gepinnten Dateien ändert

Die Quellen aus dem festgelegten Commit werden **nicht von Hand bearbeitet**.
Der Installer wendet zwei Patches an und prüft dabei die Prüfsumme der Ausgangsdatei:

| Datei | Änderung |
|---|---|
| `control.py` | Anzeige-Hook, getrennte Wörter bei Temperaturfragen, feste Liste, Statusfragen |
| `panel.py` | Anzeige der festen Liste, Vorschläge mit „Übernehmen“, Neuaufbau nach dem Speichern |
| `hassil_router.py` | Ziele aus derselben Liste |

Wer etwas ändern will, ändert den passenden Patch unter `scripts/echo-patches/`
und lässt den Installer erneut laufen. Sonst weicht ein Neuaufbau von der
Anleitung ab.

## Dateien und Datenfluss

```text
Kanonisches Repo (gepinnt)
  local-smarthome/*.py + hassil-data + NOTICE
          |
          v
~/.local/share/alexa-direct/          Resolver + Panel + Betreiberdateien
~/.local/share/echo-jarvis-smarthome/.venv/
~/.config/systemd/user/geraeteverwaltung.service
~/.local/share/jarvis-realtime-bridge/room-map.json
          |
Browser --HTTP :8088--> panel.py --getBulk/get/set--> ioBroker Simple API
                              |
Echo-Relay --> smarthome_cli.py --> control.py --> Ziel/Readback
```

Wichtige Betreiberdateien unter `~/.local/share/alexa-direct/`:

| Datei | Inhalt |
|---|---|
| `geraete.json` | **die Geräteliste** — einzige Quelle für Sprache und Anzeige |
| `geraete-vorschlaege.json` | im Backend gefundene, noch nicht übernommene Geräte |
| `devices.json` | Abzug der Liste für den Sprachweg (wird automatisch erneuert) |
| `settings.json` | über die Seite gespeicherte Backend-Adresse |
| `names_overrides.json` | Sprechnamen, Ausblenden, Ziel-Vorgaben |
| `rooms_overrides.json` | bestätigte Räume |
| `groups.json` | Aktorgruppen und zugeordnete Assistenten-IDs |
| `catalog.json`, `localmap.json`, `rooms.json` | erzeugte Katalog-/Raumsichten |
| `bridges.json` | zusammengesetzte/virtuelle Ziele |

Diese Dateien sind hausspezifisch und gehören in ein privates Backup, nicht in
GitHub. Die HassIL-Satzvorlagen stammen aus OHF-Voice/intents (CC-BY 4.0); die
mitinstallierte `NOTICE.md` enthält die Attribution.

## Echos in die Seite integrieren

Die Geräteverwaltung kennt nicht automatisch jede TECHO5-Seriennummer. Eine
stabile, frei gewählte Assistenten-ID wird im Echo-Relay anhand des individuellen
Geräteschlüssels gesetzt.

`~/.config/echo-dot-jarvis/proxy.json`:

```json
{
  "bind": "192.168.1.10",
  "port": 18791,
  "device_tokens": {
    "echo-dot-1": "<eigener-zufallsschluessel-dot>",
    "echo-show-1": "<anderer-zufallsschluessel-show>"
  }
}
```

`~/.local/share/jarvis-realtime-bridge/room-map.json`:

```json
{
  "rooms": {
    "echo-dot-1": "Raum A",
    "echo-show-1": "Raum A"
  }
}
```

- Host-IP anpassen; für die Sprachzuordnung ist keine feste Echo-IP nötig.
- IDs sind keine Wakewords und keine Secrets, müssen aber exakt übereinstimmen.
- Token nie aus dem Beispiel übernehmen oder in Git committen.
- Danach Relay neu starten und erst einen Dry-Run testen.

In der Webseite erscheinen die IDs im Gruppenabschnitt. Dort z. B. beide Echos
im Raum A derselben Lichtgruppe zuordnen. Das bedeutet nur: Wenn dieser
Assistent den Satz „Licht an“ an den Resolver sendet, werden die Gruppenziele
verwendet. Es bedeutet **nicht**, dass die Webseite Mikrofone auswählt.

## 5. Webseite öffnen und ein Gerät einrichten

```text
http://127.0.0.1:8088/  (lokales Beispiel am Host)
http://<LAN-IP-DES-SPRACHHOSTS>:8088/  (nur bei LAN-Freigabe)
```

**8088 = Geräteverwaltung auf dem Host. 8087 = Beispielport der ioBroker-API.**
Das ist weder die Echo-Setup-Seite `:8181` noch OpenClaws Control UI. Bei geändertem
`--panel-port` den eigenen Port verwenden. `127.0.0.1` im Browser zeigt nur auf
den Browser-Rechner; für einen anderen PC die LAN-IP des Sprachhosts nehmen.

### A. Backend verbinden

Oben bei **„ioBroker“** die echte Simple-API-Basisadresse eingeben und **„setzen“**
drücken, dann **„Neu laden“**. Eine leere Liste ist zunächst ein Backend-/
Katalogproblem, kein KI-Fehler. Bei einem Wechsel des Backend-Hosts auch den
Katalog neu aufbauen und den Paneldienst neu starten: im gepinnten Code halten
Module ihre API-Adresse beim Import fest, während die Oberfläche bereits die
neu gespeicherte Adresse anzeigen kann.

### B. Name und Raum

Über **„Gerät filtern …“** das erkannte Gerät suchen. In der Zeile:

1. **Name:** eindeutigen, gut sprechbaren Namen festlegen.
2. **Raum:** tatsächlichen Raum eintragen.
3. **Zustand/Einheit:** gegen das Quellsystem prüfen; fehlender Wert ist nicht AUS.
4. Änderungen mit **„Speichern“** übernehmen und durch Neuladen prüfen.

Umbenennen hier ist eine Sprechzuordnung, keine Umbenennung der Hardware oder
aller Objekte im Quellsystem. Die automatisch ermittelte Zuordnung immer prüfen.

### C. Datenpunkte je Fähigkeit

Das Hauptfeld **„Datenpunkt“** ist nicht automatisch das Ziel für jede Funktion.
Bei mehreren Fähigkeiten **▸** links am Gerät aufklappen. Dort stehen einzelne
Zeilen für Ein/Aus (`onoff`), Helligkeit (`brightness`), Farbe (`color`),
Farbtemperatur (`colortemp`), Sollwert (`setpoint`) oder Messwert (`temperature`).

Für jede benötigte Funktion das richtige vorhandene Ziel eintragen, dann
**„Speichern“**. **×** entfernt eine manuelle Vorgabe zugunsten der automatisch
erkannten Zuordnung; danach erneut prüfen. Sensorziele dürfen nicht als Aktoren
eingetragen werden. Die UI bearbeitet erkannte Fähigkeiten; sie ist kein
beliebiger „neuen Gerätetreiber hinzufügen“-Editor.

**Nicht gefunden?** Die Seite hat in diesem Stand keinen allgemeinen
„Gerät hinzufügen“-Knopf. Zuerst Integration und Alias-/smartName-Metadaten
im Quellsystem herstellen, dann den Katalog erneuern. Ein bestehendes Gerät
umzubiegen ist kein Ersatz für die saubere Aufnahme eines weiteren Geräts.

### D. Ausblenden statt Hardware löschen

**„löschen“** in der Gerätezeile blendet den Eintrag für diesen Resolver aus;
es löscht nicht das physische Gerät aus ioBroker/Home Assistant. Über
**„Ausgeblendete“ → „einblenden“** lässt sich das rückgängig machen.

### E. Satz ohne Aktion testen

Unter **„Satz testen – schaltet nichts“** einen Befehl mit dem eigenen
Sprechnamen eingeben, z. B. `Schalte <SPRECHNAME> an`, dann **„Auflösen“**.
Im Ergebnis prüfen: erkanntes Gerät, Aktion, Datenpunkt und gewünschter Wert.
Das äußere `ok` der HTTP-Antwort sagt nur, dass der Testaufruf gelang; auch das
innere `result` und mögliche Fehler/Mehrdeutigkeiten lesen.

Der Browser-Test übergibt **keine Echo-ID**. Er eignet sich für benannte Geräte,
nicht als vollständiger Test eines raumlosen Gruppenbefehls. Dafür den CLI-Dry-Run
mit `OPENCLAW_VOICE_DEVICE_ID` aus dem Abschnitt „Prüfen“ verwenden.

### F. Erst dann per Echo schalten

Einen freigegebenen Befehl sprechen. Echte Wirkung und Rückmeldung kontrollieren,
nicht nur die gesprochene Bestätigung. Danach den Vorzustand herstellen.
Bei Dimmer, Farbe oder Thermostat jede benötigte Fähigkeit einzeln testen;
Grenzen/Formate müssen stimmen. Keine unbestätigten Geräteaktionen blind wiederholen.

## 6. Gruppen: „Licht an“ ohne Gerätenamen

Zuerst die stabile Echo-ID wie im Abschnitt **„Echos in die Seite integrieren“**
einrichten. Sonst steht bei Gruppen „keine Sprachgeräte gefunden“.

1. **„+ Gruppe anlegen“** wählen und einen eigenen Gruppennamen vergeben.
2. Gruppe aufklappen; unter **„Sprachassistent (Pflicht)“** den passenden Echo wählen.
3. Unter **„Geräte“** nur die gewünschten, gemeinsam bedienbaren Aktoren markieren.
4. **„Gruppen speichern“** drücken (separat vom Speichern der Gerätezeilen).
5. Mit der zugeordneten Echo-ID einen Dry-Run ausführen und alle Ziele prüfen.
6. Dann am zugeordneten Echo den freigegebenen Gruppenbefehl testen.

Ein Satz darf einen Einstieg behalten: „Ich schalte das Licht an“ und
„Haltet das Licht aus“ zählen wie „Licht an“. Der Resolver prüft vor der Gruppe,
ob ein echter Geräte- oder Raumname im Satz steht; ein Verb wie „Ich schalte“ gilt
nicht als Raum. Steht ein Gerätename darin, geht der Befehl an dieses Gerät.

Der Raumname allein ist keine Zuordnung. Entscheidend ist die Assistenten-ID,
die der Relay aus dem Geräte-Token übergibt. **Jedes** Sprachgerät braucht seinen
eigenen Eintrag unter „Sprachassistent“; ein Gerät ohne Gruppe beantwortet
„Licht an“ mit der Rückfrage, welches Licht gemeint ist. Gruppen nicht unnötig überlappen lassen;
ein einzelner Befehl darf nicht ungewollt mehrere Aktoren schalten.

## 7. Neue Geräte und neue Fähigkeiten nachladen

**„Neu laden“** fragt die Webseite neu ab, baut aber einen vorhandenen lokalen
Katalog nicht zwangsläufig neu. Nach neuen Alias-/smartName-Objekten oder geändertem
Backend den Mapper mit demselben Dienstnutzer und der richtigen Backend-Adresse
bewusst neu ausführen (liest Geräteobjekte, schreibt nur den lokalen Katalog):

```bash
~/.local/share/echo-jarvis-smarthome/.venv/bin/python \
  ~/.local/share/alexa-direct/localmap.py
```

Vorher `settings.json`/eigene Backend-Adresse prüfen; bestehende Betreiberdateien
sichern. Ausgaben können Gerätenamen und Objekt-IDs enthalten, nicht öffentlich
posten. Bei zusätzlicher Alexa-Katalogquelle deren `catalog.py` getrennt prüfen/
aktualisieren; für rein lokale Geräte nicht eigens einen Alexa-Zugang einrichten.
Anschließend **„Neu laden“**, Fähigkeiten und Ziele erneut abnehmen.

Bei verändertem API-Host den Paneldienst kontrolliert neu starten. Der beim Show erforderliche
Gerätedienst lädt seinen Katalog ebenfalls nur beim Start: nach Änderungen
`echo-show-device.service` neu starten. Dafür kein Echo neu flashen.

## Prüfen

```bash
systemctl --user status geraeteverwaltung.service
journalctl --user -u geraeteverwaltung.service -n 50 --no-pager
ss -ltnp | grep ':8088'
curl -fsS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8088/

# Resolver nur auflösen, nicht schalten:
SMARTHOME_DRY_RUN=1 ~/.local/share/echo-jarvis-smarthome/.venv/bin/python \
  ~/.local/share/alexa-direct/smarthome_cli.py 'Licht an'
```

Erwartet: Dienst aktiv, Port lauscht, HTTP 200; Dry-Run liefert JSON. Für einen
raumlosen Gruppenbefehl müssen `OPENCLAW_VOICE_DEVICE_ID` bzw. der Echo-Relay-
Geräteeintrag vorhanden sein. Ein direkter CLI-Aufruf ohne diese Variable kann
keine Assistentengruppe auswählen:

```bash
OPENCLAW_VOICE_DEVICE_ID=echo-dot-1 SMARTHOME_DRY_RUN=1 \
  ~/.local/share/echo-jarvis-smarthome/.venv/bin/python \
  ~/.local/share/alexa-direct/smarthome_cli.py 'Licht an'
```

## Sicherheit und Grenzen

- Standardmäßig **kein Login, kein HTTPS**, Bindung `0.0.0.0`. Nur im
  vertrauenswürdigen LAN/VPN, niemals Portweiterleitung ins Internet.
- Wer nur lokalen Zugriff will: `--panel-host 127.0.0.1`; Fernzugriff dann über
  VPN oder authentifizierten Reverse-Proxy.
- Jeder mit Zugriff kann Namen, Räume, Ziele, Gruppen und ioBroker-Adresse
  ändern. Die Seite schaltet beim Satz-Test nicht, Konfigurationsmanipulation
  beeinflusst aber spätere Sprachbefehle.
- Der lokale Resolver ist für den dokumentierten ioBroker-/Alexa-Katalog
  entwickelt und enthält hausspezifische Regeln. Eine KI muss Katalog,
  Datenpunkte und Sonderregeln für das Zielhaus prüfen; nicht blind behaupten,
  dass jedes Gerät generisch unterstützt wird.
- HTTP Gerät→Relay, Panel und normales Wyoming sind im LAN unverschlüsselt.
- TECHO5-Nearest/Hauswort verhindert Echo-Doppelturns. Relay-429 und Webseite
  ersetzen diese Firmware-Abstimmung nicht.

Der Verzeichnisname `jarvis-realtime-bridge` für die Raumdatei ist historisch.
Keinen Bridge-Dienst installieren. Nur den Echo-Installer verwenden; das externe
Repository ist ausschließlich eine Quelle für `local-smarthome`, keine weitere Anleitung.
