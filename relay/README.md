# Relay

Kleiner HTTP-Relay zwischen Echo Dot (TECHO5, direkter Sprachmodus) und dem OpenClaw-Gateway.

## Aufgabe

* nimmt OpenAI-kompatible `POST /v1/chat/completions` vom Dot an
* prüft Client-IP und Geräte-Token
* gibt jeden Satz zuerst an den lokalen Resolver `alexa-direct/smarthome_cli.py`
  (Fast-Path, kein LLM, kein Alexa-Umweg) und spricht dessen Bestätigung
* schickt alles andere als Agent-Turn an das Gateway (`openclaw/voice`)
* gibt die Antwort im OpenAI-Format zurück, damit TECHO5 sie per TTS sprechen kann

## Konfiguration

`~/.config/echo-dot-jarvis/proxy.json`:

```json
{
  "bind": "192.168.1.10",
  "port": 18791,
  "allowed_ips": ["192.168.1.50"],
  "device_token": "<zufallstoken>"
}
```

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
* `device_token` ist ein eigenes Geheimnis, nicht das Gateway-Token.
* Der Fast-Path schaltet nur, was der Resolver eindeutig auflöst; alles andere geht an den Agenten.
* Logs enthalten Status und Dauer, keine Sprachinhalte.

## Latenzmessung

`latency-trace.py` liest gleichzeitig das Daemon-Log des Dots (über SSH) und die
Relay-Latenzdatei `~/.local/state/echo-dot-relay/latency.jsonl`, rechnet beide auf
Wanduhr-Zeit um und zeigt nach Strg+C die Deltas je Stufe (Satzende → Anfrage →
Tool-Aufruf → Antwort).

```bash
python3 latency-trace.py <dot-ip>
```
