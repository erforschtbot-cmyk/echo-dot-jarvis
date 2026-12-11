# Hook: Schaltbefehl → Geräteanzeige

Der Geräte-Dienst wird aus dem bestehenden Resolver-Prozess benachrichtigt, nicht
aus dem Show. In `alexa-direct/smarthome_cli.py` steht nach dem Aufbau von
`out` und vor der JSON-Ausgabe:

```python
display_url = os.environ.get("DEVICE_DISPLAY_URL", "http://127.0.0.1:18094/show")
if display_url and out.get("ok") and not dry and not out.get("query") and out.get("device"):
    try:
        req = urllib.request.Request(
            display_url,
            data=json.dumps(out, ensure_ascii=False).encode(),
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        urllib.request.urlopen(req, timeout=1.5).close()
    except Exception:
        pass
```

Wichtig: **synchron vor der Ausgabe**, nicht in einem Daemon-Thread. Der
CLI-Prozess endet direkt nach dem JSON; ein Daemon-Thread würde den POST nicht
mehr abschicken.

Der Geräte-Dienst antwortet auf `/show` mit einer fullscreen Szene und hält den
Bildzyklus über `/tmp/techo5-image-cycle/device-hold` an.
