#!/usr/bin/env bash
# Install only the shared Jarvis smart-home resolver and :8088 panel for Echoes.
# Does not install XiaoZhi firmware/bridge and does not modify OpenClaw config.
set -euo pipefail

PIN="229ee277e72afb49c76491af8b133a611deb0a5b"
REPO_URL="https://github.com/erforschtbot-cmyk/xiaozhi-openclaw-local-voice.git"
SOURCE_DIR=""
IOBROKER_URL="${IOBROKER_SIMPLE_API:-http://127.0.0.1:8087}"
PANEL_HOST="${PANEL_HOST:-0.0.0.0}"
PANEL_PORT="${PANEL_PORT:-8088}"
START=1
SKIP_VENV=0

usage() {
  cat <<USAGE
Usage: $0 [options]
  --iobroker-url URL   ioBroker Simple API, e.g. http://HOST:8087
  --panel-host HOST    bind address (default 0.0.0.0; use 127.0.0.1 for local only)
  --panel-port PORT    default 8088
  --source-dir DIR     existing canonical repo checkout at pinned commit
  --no-start           install files/unit, but do not enable or start service
  --skip-venv          test-only: do not create venv/install Python packages
USAGE
}

while (($#)); do
  case "$1" in
    --iobroker-url) IOBROKER_URL="$2"; shift 2 ;;
    --panel-host) PANEL_HOST="$2"; shift 2 ;;
    --panel-port) PANEL_PORT="$2"; shift 2 ;;
    --source-dir) SOURCE_DIR="$2"; shift 2 ;;
    --no-start) START=0; shift ;;
    --skip-venv) SKIP_VENV=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done

[[ "$IOBROKER_URL" =~ ^https?://[^[:space:]]+$ ]] || { echo "Invalid --iobroker-url" >&2; exit 2; }
[[ "$PANEL_HOST" != *[[:space:]]* && -n "$PANEL_HOST" ]] || { echo "Invalid --panel-host" >&2; exit 2; }
[[ "$PANEL_PORT" =~ ^[0-9]+$ ]] && ((PANEL_PORT > 0 && PANEL_PORT < 65536)) || { echo "Invalid --panel-port" >&2; exit 2; }

if [[ -z "$SOURCE_DIR" ]]; then
  SOURCE_DIR="$HOME/.cache/echo-dot-jarvis/xiaozhi-openclaw-local-voice-$PIN"
  if [[ ! -d "$SOURCE_DIR/.git" ]]; then
    command -v git >/dev/null || { echo "git is required" >&2; exit 1; }
    mkdir -p "$(dirname "$SOURCE_DIR")"
    git clone --filter=blob:none --no-checkout "$REPO_URL" "$SOURCE_DIR"
  fi
  git -C "$SOURCE_DIR" fetch --depth 1 origin "$PIN"
  git -C "$SOURCE_DIR" checkout --detach --force "$PIN"
fi
SOURCE_DIR="$(cd "$SOURCE_DIR" && pwd)"
[[ "$(git -C "$SOURCE_DIR" rev-parse HEAD)" == "$PIN" ]] || {
  echo "Source checkout is not pinned commit $PIN" >&2; exit 1;
}

SRC="$SOURCE_DIR/local-smarthome"
DEST="$HOME/.local/share/alexa-direct"
RUNTIME="$HOME/.local/share/echo-jarvis-smarthome"
ROOM_ROOT="$HOME/.local/share/jarvis-realtime-bridge"
UNIT_DIR="$HOME/.config/systemd/user"
for f in catalog.py control.py fuzzy.py groups.py hassil_router.py localmap.py lookup.py overrides.py panel.py resolver.py rooms.py settings.py smarthome_cli.py NOTICE.md; do
  [[ -f "$SRC/$f" ]] || { echo "Missing pinned source: $SRC/$f" >&2; exit 1; }
done
[[ -d "$SRC/hassil-data" ]] || { echo "Missing pinned HassIL data" >&2; exit 1; }

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
cp "$SRC/control.py" "$SRC/smarthome_cli.py" "$SRC/panel.py" "$SRC/hassil_router.py" "$STAGE/"
python3 "$HERE/prepare-echo-resolver.py" "$STAGE"
python3 "$HERE/prepare-echo-fixed-list.py" "$STAGE"
for f in control.py smarthome_cli.py panel.py hassil_router.py; do
  if [[ -e "$DEST/$f" ]] && ! cmp -s "$DEST/$f" "$SRC/$f" && ! cmp -s "$DEST/$f" "$STAGE/$f"; then
    echo "Local changes in $DEST/$f; back up and merge manually" >&2; exit 1
  fi
done
mkdir -p "$DEST" "$RUNTIME" "$ROOM_ROOT" "$UNIT_DIR"
for f in catalog.py control.py fuzzy.py groups.py hassil_router.py localmap.py lookup.py overrides.py panel.py resolver.py rooms.py settings.py smarthome_cli.py NOTICE.md; do
  from="$SRC"
  if [[ -f "$STAGE/$f" ]]; then from="$STAGE"; fi
  install -m 0644 "$from/$f" "$DEST/$f"
done
(umask 077; printf '%s\n' "$IOBROKER_URL" > "$RUNTIME/api-url")
for f in deviceindex.py devices_export.py geraete_seed.py; do
  install -m 0644 "$HERE/../host/show-panel/$f" "$DEST/$f"
done
install -m 0755 "$HERE/echo-home" "$RUNTIME/echo-home"
rm -rf "$DEST/hassil-data.new"
cp -a "$SRC/hassil-data" "$DEST/hassil-data.new"
rm -rf "$DEST/hassil-data"
mv "$DEST/hassil-data.new" "$DEST/hassil-data"

# Neutral first-run data only. Never copy the reference house's datapoints/rooms.
[[ -e "$DEST/bridges.json" ]] || printf '{}\n' > "$DEST/bridges.json"
[[ -e "$DEST/rooms_overrides.json" ]] || printf '{"rooms": {}}\n' > "$DEST/rooms_overrides.json"
[[ -e "$ROOM_ROOT/room-map.json" ]] || printf '{"rooms": {}}\n' > "$ROOM_ROOT/room-map.json"

# The pinned panel had one reference-host absolute room-map path. Replace only
# that exact expression; fail if upstream changes instead of silently guessing.
python3 - "$DEST/panel.py" <<'PY'
from pathlib import Path
import sys
p = Path(sys.argv[1])
s = p.read_text()
old = '''    pfad = os.path.join(
        "/home/openclaw/.local/share/jarvis-realtime-bridge", "room-map.json")'''
new = '''    pfad = os.environ.get(
        "JARVIS_ROOM_MAP",
        os.path.join(os.path.expanduser("~/.local/share/jarvis-realtime-bridge"), "room-map.json"),
    )'''
if old not in s:
    raise SystemExit("Pinned panel portability anchor not found; stop and review upstream")
p.write_text(s.replace(old, new, 1))
PY

if ((SKIP_VENV == 0)); then
  python3 -m venv "$RUNTIME/.venv"
  "$RUNTIME/.venv/bin/python" -m pip install --disable-pip-version-check \
    'hassil==3.12.1' 'pyyaml==6.0.3'
  "$RUNTIME/.venv/bin/python" -c 'import hassil, yaml'
else
  mkdir -p "$RUNTIME/.venv/bin"
fi

cat > "$UNIT_DIR/geraeteverwaltung.service" <<EOF_UNIT
[Unit]
Description=Jarvis device management panel for Echo/XiaoZhi smart-home names and groups
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory=$DEST
Environment=IOBROKER_SIMPLE_API=$IOBROKER_URL
Environment=JARVIS_IOBROKER_URL=$IOBROKER_URL
Environment=PANEL_HOST=$PANEL_HOST
Environment=PANEL_PORT=$PANEL_PORT
Environment=PYTHONPATH=$DEST
Environment=JARVIS_ROOM_MAP=$ROOM_ROOT/room-map.json
ExecStart=$RUNTIME/.venv/bin/python $DEST/panel.py
Restart=on-failure
RestartSec=5
UMask=0077
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=default.target
EOF_UNIT

if ((START)); then
  systemctl --user daemon-reload
  cat > "$UNIT_DIR/echo-devices-export.service" <<EOF_EXPORT
[Unit]
Description=Write the device list for the voice path
After=network-online.target

[Service]
Type=oneshot
WorkingDirectory=$DEST
Environment=PYTHONPATH=$DEST
ExecStart=$RUNTIME/.venv/bin/python $DEST/devices_export.py
Nice=10
EOF_EXPORT
cat > "$UNIT_DIR/echo-devices-export.timer" <<EOF_TIMER
[Unit]
Description=Refresh the device list every ten minutes

[Timer]
OnBootSec=3min
OnUnitActiveSec=10min
Unit=echo-devices-export.service

[Install]
WantedBy=timers.target
EOF_TIMER
systemctl --user daemon-reload
systemctl --user enable --now geraeteverwaltung.service
systemctl --user enable --now echo-devices-export.timer

# First run: take the current backend view as the fixed list, once.
if [[ ! -f "$DEST/geraete.json" ]]; then
  "$RUNTIME/.venv/bin/python" "$DEST/geraete_seed.py" \
    || echo "Could not seed geraete.json; open the page and adopt devices manually" >&2
  "$RUNTIME/.venv/bin/python" "$DEST/devices_export.py" >/dev/null 2>&1 || true
fi
  systemctl --user is-active --quiet geraeteverwaltung.service
  curl --fail --silent --show-error --output /dev/null "http://127.0.0.1:$PANEL_PORT/"
fi

cat <<EOF_DONE
Installed pinned smart-home source: $PIN
Resolver: $DEST
Panel unit: $UNIT_DIR/geraeteverwaltung.service
Room/assistant map: $ROOM_ROOT/room-map.json
Panel URL: http://<THIS-HOST-LAN-IP>:$PANEL_PORT/
Next: set the real ioBroker URL, add stable Echo ids to room-map.json and proxy.json,
then test with SMARTHOME_DRY_RUN=1 before any physical command.
EOF_DONE
