# Relay

Kleiner HTTP-Relay zwischen Echo Dot (TECHO5, direkter Sprachmodus) und dem OpenClaw-Gateway.

## Aufgabe

* nimmt OpenAI-kompatible `POST /v1/chat/completions` vom Dot an
* ermittelt die Assistenten-ID anhand eines individuellen Geräte-Tokens
* prüft zuerst Wecker, dann Erinnerungen und gibt übrige Sätze an den lokalen Resolver `alexa-direct/smarthome_cli.py`
  (Fast-Path, kein LLM; tatsächlicher Geräteweg hängt vom Resolver ab) und spricht dessen Bestätigung
* schickt alles andere als Agent-Turn an das Gateway (`openclaw/voice`)
* gibt die Antwort im OpenAI-Format zurück, damit TECHO5 sie per TTS sprechen kann

## Konfiguration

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

Jede stabile Assistenten-ID in `device_tokens` bekommt ein eigenes Geheimnis aus
`secrets.token_urlsafe(32)` (43 URL-sichere Zeichen). Nur die tatsächlich vorhandenen
Geräte eintragen. Platzhalter, doppelte oder zu kurze Schlüssel sperren die Anmeldung.
IDs wie `echo-dot-1` unverändert in `room-map.json` und der [Geräteverwaltung](../docs/smarthome-webui.md)
verwenden. Der Relay übergibt die erkannte ID als `OPENCLAW_VOICE_DEVICE_ID`.
Eine neue Echo-IP ändert weder die Anmeldung noch die Gruppenzuordnung. Die Adresse
des Relay-Hosts sowie separate Verbindungen **zum** Show (z. B. Display) bleiben relevant.

**Bestehende Installation:** Private Konfiguration sichern. Bisherige Assistenten-IDs
beibehalten. In einem kurzen Wartungsfenster pro Echo einen neuen Schlüssel erzeugen,
nur auf diesem Gerät im Feld `key` eintragen und unter seiner ID in `device_tokens`
hinterlegen. Alte Felder `allowed_ips`, `devices` und `device_token` entfernen; kein
Rückfall auf das gemeinsame Token. Relay-Code und Konfiguration zusammen umstellen,
Dienst neu starten. Pro Echo mit einer Statusfrage prüfen; alter Schlüssel muss 401 liefern.
Bei Verlust nur den betroffenen Schlüssel ersetzen. Keine Schlüssel in Chat, Git oder Logs.

Das Gateway-Token wird **nicht** hier eingetragen: `server.py` liest es zur Laufzeit aus
`~/.openclaw/openclaw.json` (inklusive Secret-Store-Verweis) und spricht das Gateway über
`https://127.0.0.1:18789` mit dem dortigen Zertifikat an.

## Start

```bash
python3 server.py
```

oder als User-Dienst:

```bash
cp echo-dot-jarvis-proxy.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now echo-dot-jarvis-proxy.service
```

## Sicherheit

* Nur privates LAN/Tailnet, niemals öffentlich erreichbar.
* Der Relay verwendet upstream eine Operator-Berechtigung. Das eigene Geräte-Token
  reduziert nicht automatisch die Gateway-Rechte des Sprachagenten: dessen Tools
  und Berechtigungen bewusst begrenzen, keine unbeaufsichtigten sensiblen Aktionen.
* Jeder Wert in `device_tokens` ist ein eigenes Geheimnis, nicht das Gateway-Token.
* Der Fast-Path schaltet nur, was der Resolver eindeutig auflöst; eindeutige Auflösungsfehler gehen an den Agenten.
* Logs enthalten Status und Dauer, keine Sprachinhalte.

## Wecker-Fast-Path

Das Relay beantwortet einfache Wecker-Sätze vor dem Agenten:

- „Wecker um 7“ → 07:00
- „Wecker um 7 abends“ → 19:00
- „Wecker um 2 nachts“ → 02:00
- „Wecker in 8 Stunden“ → Uhrzeit aus aktueller Hostzeit plus Dauer
- „Wecker um 2“ → Rückfrage „2 Uhr nachts oder 14 Uhr?“

Das Gerät führt `set_alarm` aus und meldet das Ergebnis zurück. Die
1–3/12-Uhr-Rückfrage ist nötig, weil die Geräte-Zeitauflösung eine nackte „2“
sonst als 14:00 deutet. Bei fehlender Uhrzeit oder nicht erkanntem Satz bleibt
der normale Modellweg. Die Rückfrage gilt pro authentifizierter Assistenten-ID; ein
Follow-up wie „nachts“ wird nur kurz danach als Antwort verstanden.

## Latenzmessung

`latency-trace.py` liest gleichzeitig das Daemon-Log des Dots (über SSH) und die
Relay-Latenzdatei `~/.local/state/echo-dot-relay/latency.jsonl`, rechnet beide auf
Wanduhr-Zeit um und zeigt nach Strg+C die Deltas je Stufe (Satzende → Anfrage →
Tool-Aufruf → Antwort).

```bash
python3 latency-trace.py <dot-ip>
```

## Neueinrichtung ohne vorhandenen Chatkontext

Der Relay im Repository ist **standortspezifischer Beispielcode**, kein kompletter
OpenClaw-Installer. Vor dem Start diese Voraussetzungen herstellen:

1. OpenClaw ist auf demselben Host installiert; Agent **`voice`** existiert und besitzt
   nur die gewünschten Werkzeuge/Berechtigungen. Modell/Thinking nicht ungefragt ändern.
2. Der OpenAI-kompatible Chat-Endpunkt ist aktiviert. Maßgebliche Anleitung:
   https://docs.openclaw.ai/gateway/openai-http-api
3. Dieser Code erwartet **HTTPS** unter `https://127.0.0.1:18789`, mit gültigem
   Zertifikat für diese Adresse. `gateway.tls.certPath` wird als Vertrauensanker gelesen.
   Für einen anderen Gateway-Aufbau Code gezielt anpassen und testen, nicht TLS-Prüfung
   deaktivieren. Die frühere HTTP-Bezeichnung im Überblick war für diesen Code falsch.
4. `gateway.auth.token` muss ein String oder ein unterstützter `source=file`-SecretRef
   sein. Der Beispielcode unterstützt nicht automatisch jeden Secret-Provider.
5. Alle Dateien gehören demselben Dienstnutzer, dessen Home die Gateway-Konfiguration
   enthält. Der Relay benötigt deren Leserechte; er ist damit ein vertrauenswürdiger Dienst.

### Private Konfiguration erzeugen

Nur wenn noch **keine** Konfiguration existiert (sonst sichern und gezielt ergänzen):

```bash
python3 - <<'PY'
import json, pathlib, secrets
p = pathlib.Path.home()/'.config/echo-dot-jarvis/proxy.json'
p.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
cfg = {'bind':'192.168.1.10', 'port':18791,
       'device_tokens':{name: secrets.token_urlsafe(32)
                        for name in ('echo-dot-1', 'echo-show-1')}}
# Host-IP und Geräte-IDs anpassen. Nicht vorhandene Geräte weglassen.
with p.open('x') as f:  # stoppt statt bestehende Konfiguration zu überschreiben
    p.chmod(0o600)
    json.dump(cfg, f, indent=2)
print('Private Konfiguration angelegt; Token wird nicht ausgegeben.')
PY
```

Geräte-Token lokal über den sicheren Einstellungsweg an die Geräte übertragen, nicht
öffentlich posten. In der mitgelieferten Unit zeigt `ExecStart` auf
`%h/echo-dot-jarvis/relay/server.py`: tatsächlichen Checkout-Pfad einsetzen.
Erst danach Unit installieren, `daemon-reload`, starten und Status/Logs prüfen.
Eine bestehende Unit nicht vollständig durch das Beispiel ersetzen.

### Fast-Path und Geräteverwaltung installieren

Für ein reines Echo-System installiert
[`scripts/install-smarthome-panel.sh`](../scripts/install-smarthome-panel.sh)
den gepinnten Resolver, seine Python-Umgebung und die Webseite `:8088`. Die
mitgelieferte Relay-Unit zeigt standardmäßig auf diese Umgebung. Beim manuellen Start
`JARVIS_SMARTHOME_PY` ausdrücklich auf `$HOME/.local/share/echo-jarvis-smarthome/.venv/bin/python`
setzen, wie in der Unit. Keine zusätzliche Bridge installieren und OpenClaw nicht patchen.

### Resolver: Pflicht für die lokale Gerätesteuerung

`alexa-direct/smarthome_cli.py` sowie die ioBroker-Gerätezuordnung sind **externe,
hausspezifische Komponenten**, keine Pakete in diesem Repo. Die Pfade lassen sich
über `JARVIS_SMARTHOME_DIR` und `JARVIS_SMARTHOME_PY` setzen. Der CLI erhält den
Satz als einzelnes Argument; letzte stdout-Zeile ist JSON, z. B.:

```json
{"ok": true, "confirmation": "Lampe geschaltet."}
```

Nur tatsächlich bestätigte Aktionen dürfen `ok=true` melden. Nicht erkannte Sätze
liefern z. B. `{"ok":false}`. Bei fehlendem CLI-Ergebnis, Timeout oder möglichem Schreibversuch gibt es keinen automatischen zweiten Auftrag.
IR-Geräte können trotz lokaler Auflösung weiterhin einen Alexa-/Cloud-Weg brauchen;
„lokaler Resolver“ bedeutet nicht zwingend „gesamte Aktion offline“.

### Geräteaufträge des Sprachagenten

Der Installer legt `echo-home` unter `~/.local/share/echo-jarvis-smarthome/` an.
Der Voice-Agent muss unter demselben Benutzer genau dieses Werkzeug über seine
zulässige Ausführungsumgebung erreichen können. Ohne Freigabe hier stoppen und die
gezielte Berechtigung vom Betreiber einrichten lassen, keine globale Shell-Freigabe.
Abweichende Installationspfade in Wrapper und `route_home` gemeinsam anpassen.

```bash
h="$HOME/.local/share/echo-jarvis-smarthome/echo-home"
"$h" lookup NAME
SMARTHOME_DRY_RUN=1 "$h" local 'Schalte%20NAME%20aus'
"$h" local 'Wie%20ist%20die%20Temperatur%20von%20NAME%3F'
```

Bei `lookup` darf NAME der verhörte oder getrennte Begriff sein, etwa `Lese%20Lampe`.
Die Suche liest nur die Geräteverwaltung. Bei eindeutigem Treffer setzt die KI den exakten
Namen in den vollständigen Auftrag ein, etwa `Schalte%20Leselampe%20aus`. Bei mehreren
plausiblen Geräten nachfragen. `lookup` selbst schaltet nichts;
`local` verwendet dieselbe CLI samt Anzeige-Hook wie der direkte Weg. Ein drittes
Argument übergibt die stabile Echo-ID für Räume. Niemals einen unklaren Auftrag raten.
Der Relay gibt dem Modell dafür eine Anweisung, keine technische Ausführungsgarantie.
Widersprechende Agentenregeln (z. B. Messwerte direkt lesen) beseitigen. Keine freien
Modellantworten als Shellcode oder erneuten Schaltbefehl interpretieren.

Abnahme: Mit einer frei formulierten Messfrage, die der direkte Dry-Run nicht zuordnet,
den tatsächlichen Werkzeugaufruf und seine JSON-Antwort prüfen. Beim Show müssen im
Gerätedienst ein einziges `show:` und die passenden Kacheln erscheinen. Eine plausible
Sprachantwort allein reicht nicht. Bei fehlendem Werkzeug keine Ersatzschaltung.

### Mehrere Geräte: bekannte Grenzen

Dot und Show melden sich getrennt an, teilen aber die Gateway-User-ID
`techo5-household`. Das ist keine getrennte Gesprächsspeicherung je Gerät.

Der Semaphore schützt nur den Agent-Pfad; der Resolver läuft davor. Ein zweiter
Agent-Turn bekommt **429** statt einer Warteschlange. **Belegter Effekt bei zwei
Echos:** Beide hören das Wakeword, beide senden; der zweite Request erhält 429 und
das Gerät beendet seinen Turn (Dot-Log: `pipeline error ... 429 Too Many Requests:
"voice turn already running"`). Das sieht wie „das schlechter hörende Gerät geht aus“
aus, ist aber die Reihenfolge am Relay. Bei Schaltbefehlen kann der Resolver vor der
Sperre auf **beiden** Geräten ausgeführt werden – Doppelaktionen durch Zustandsprüfung
vermeiden. Der Relay ist keine
Nearest-Device-Arbitrierung und verhindert nicht alle doppelten Smart-Home-Aktionen.
Bei echten Aktionsfehlern/Timeouts nicht blind wiederholen: eine Aktion könnte
bereits ausgeführt sein. Zustand prüfen, um Doppelschaltungen zu vermeiden.

### Abnahme

- Erreichbarkeit/Firewall nur im vertrauenswürdigen LAN; kein Portforwarding.
- Fehlendes oder falsches Token → 401, auch von einer bekannten IP. Nach DHCP-Wechsel mit gültigem Token dieselbe ID prüfen.
- Gültige Anfrage über das Gerät → hörbare Antwort; Status/Dauer im Relay prüfen.
- `GET /v1/models` ist **nicht** implementiert; dessen 501 ist kein Beweis für
  einen defekten `POST /v1/chat/completions`-Pfad.
- HTTP Gerät→Relay und normales Wyoming sind unverschlüsselt. Token/Audio sind
  daher im LAN nicht Ende-zu-Ende geschützt: Netz isolieren, keine fremden Clients.
- Geräte-/STT-Logs können Sprachinhalte enthalten, auch wenn der Relay keine Texte
  protokolliert. Vor dem Teilen bereinigen.

## Show: Nachhören bei Gesprächsende beenden

Optional in der privaten `proxy.json` neben `device_tokens` das Feld
`"silent_show_ids": ["echo-show-1", "echo-show-2"]` ergänzen. Nur tatsächlich eingerichtete
Show-IDs eintragen. Ohne Liste keine Änderung. Dienst nach Sicherung neu starten und mit
`systemctl --user status echo-dot-jarvis-proxy.service` den laufenden Pfad kontrollieren.
Bei letzter User-Nachricht auf dem Agentenweg erhält die KI die Regel `Still.`. Das Relay
ersetzt ausschließlich alleinstehende Schweigeantworten ohne Tool-Aufruf durch leeren Text
(`show_silent_end`). Reserviertes Signal: Auch absichtlich angefordertes „Still.“ wird ausgefiltert.
Keine Abschaltung laufender Audioausgabe. Eine Frage und danach eine belanglose Äußerung testen;
nur bei leerer Antwort darf kein weiteres Nachhören starten. Rückweg: Feld entfernen, neu starten.
Offline: `python3 tools/test_show_silence.py` aus dem Projektstamm.
