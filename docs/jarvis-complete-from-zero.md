# Echo Dot und Show von null einrichten

> Optional: [Show-Livefilter und Mehrgerätebetrieb](../host/show-guard/README.md) statt des einfachen Onset-Add-ons. Nicht beide Empfänger parallel starten.


> **Nur Echo-Direktbetrieb – OpenClaw nicht patchen.** Keine Programmdateien von
> OpenClaw ändern, keine XiaoZhi-Firmware, Bridge oder Patch-Skripte installieren.
> Auch bei weiteren Sprachgeräten bleibt der Echo-Weg unabhängig. Nur die reguläre
> Gateway-API und unterstützte Konfiguration für den Agenten `voice` verwenden.
> Fehlt eine Schnittstelle, anhalten und den Blocker melden, nicht den Code ändern.

Die verbindliche Reihenfolge steht in [START-HERE.md](START-HERE.md):
Bestand und Gerätequelle → Gateway → STT/TTS → Relay → Geräteverwaltung und Dry-Run
→ Geräteweg → Sprachtest → reale Gerätewirkung → beim Show komplettes Panel
→ Zeitfunktionen und weitere vorhandene Geräte → [Pflichtliste](START-HERE.md#pflichtliste).

### Echo-IDs für Räume/Gruppen

Beispiel – nur selbst gewählte IDs, keine Secrets:

`~/.config/echo-dot-jarvis/proxy.json` (nur passende Felder ergänzen):

```json
{
  "device_tokens": {
    "echo-dot-1": "<eigener-zufallsschluessel-dot>",
    "echo-show-1": "<anderer-zufallsschluessel-show>"
  }
}
```

`~/.local/share/jarvis-realtime-bridge/room-map.json` (historischer Verzeichnisname, kein Bridge-Dienst):

```json
{
  "rooms": {
    "echo-dot-1": "Raum A",
    "echo-show-1": "Raum A"
  }
}
```

Der Relay setzt diese ID als `OPENCLAW_VOICE_DEVICE_ID` nur für den Resolver.
Dadurch kann die Webseite beide Echos einer Gruppe zuordnen und „Licht an“
ohne Gerätenamen auflösen. Fehlt die Zuordnung, funktionieren benannte Befehle
weiterhin; raumlose Gruppenbefehle nicht.

## Echo Show 8

[Zusätzliches Geräteprofil und Bildkarten mit 1280 × 800 Pixeln](../host/show-guard/README.md#echo-show-8-crown-als-weiteres-gerät)
