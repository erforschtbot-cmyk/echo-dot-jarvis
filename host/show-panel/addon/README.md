# techo5-roompanel: nativer Thin-Client für den Show

Dieser Ordner enthält das Go-Add-on, das den Bildschirm des Show als reine
Anzeige- und Touch-Fläche bereitstellt. Es speichert **keine Geräte und keine
Inhalte**; der Host schickt nur die aktuelle Szene.

## Fähigkeiten

- `screen`: Seite und Karte des Add-ons
- `screen.full`: Vollbild ohne Name-Bar, X bleibt
- `look1` / Canvas: Hintergrundbild plus frei platzierte Buttons
- `commands`: `show`, `close`
- HTTP `:18090` zum Empfang von `/scene` und `/image`
- Touch-/Change-Events gehen an die in `state/config.json` eingetragene URL

## Bauen

Voraussetzung: TECHO5-Checkout mit `echod/pkg/addonapi`.

```bash
cp go.mod.example go.mod
# replace-Pfad in go.mod auf .../techo5/echod setzen
go mod tidy
CGO_ENABLED=0 GOOS=linux GOARCH=arm64 \
  go build -trimpath -ldflags='-s -w' -o roompanel-arm64 .
```

## Installieren

Siehe die vollständige Anleitung in
[`docs/show-panel.md`](../../../docs/show-panel.md). Kurzfassung:

1. `roompanel-arm64` nach `/data/techo5-addons/techo5-roompanel/bin/roompanel`
2. `addon.json` und ein angepasstes `installed.example.json` daneben
3. `state/config.json` mit `event_url`, `token`, `port`
4. Daemon neu starten
5. Host schickt `POST /image` und `POST /scene`

Das Add-on ist **nicht katalog-signiert**. Nur auf einem vertrauenswürdigen Gerät
im eigenen LAN betreiben.
