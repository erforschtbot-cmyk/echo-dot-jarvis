# Resolver → Geräteanzeige

Der [Installer](../../scripts/install-smarthome-panel.sh) ergänzt beim Kopieren der
festgelegten Quellen den [synchronen Hook](../../scripts/prepare-echo-resolver.py).
Keine zweite Kopie einsetzen. Bei eigenem Resolver zuerst sichern, die Änderungen
an `control.py` und `smarthome_cli.py` einzeln vergleichen und manuell übernehmen.
Nicht den OpenClaw-Programmcode ändern.

`smarthome_cli.py` übermittelt `out` einmal vor der JSON-Ausgabe an
`http://127.0.0.1:18094/show` (Timeout 1,5 s). Kein Daemon-Thread: Der CLI-Prozess
endet unmittelbar danach. `DEVICE_DISPLAY_URL` leer deaktiviert die Anzeige, etwa
für den Dot ohne Show oder beim Rückruf aus einer bereits offenen Bedienseite.
Ein Anzeigefehler darf keine Wiederholung der Geräteaktion auslösen.

Prüfen: erfolgreicher Einzelauftrag mit `device` und passendem `datapoint`;
bei `query` nur frischer numerischer Wert. Keine Anzeige bei Dry-Run, Gruppen,
Fehlern oder veralteter Messung. Die Frage selbst schreibt nichts. Den direkten
und den [KI-Weg](../../relay/README.md#geräteaufträge-des-sprachagenten) getrennt
prüfen. Bei `journalctl --user -u echo-show-device` auf `show:` und `Tessera active`
achten. [Einrichtung und Touch-Abnahme](../../docs/show-panel.md#native-gerätekacheln-mit-tessera).
