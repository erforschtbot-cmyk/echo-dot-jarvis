#!/bin/sh
# Run on a TECHO5 Show only, after validating and installing vendor-wake.
set -eu
case "$(cat /run/techo5/board)" in checkers|cronos) ;; *) exit 1;; esac
grep -q 'rootfs v1.6.83 ' /etc/techo5-release
grep -qx good "/store/slots/$(cat /run/techo5/slot).state"
cd /data/misc/techo5
test -f vendor-wake/system/local/models/keyword/de-DE/COMPUTER/pryon.manifest
test ! -e wake83-prep/before.json
test ! -e /run/techo5/hold
test "$(grep -c '"id": "hey_jarvis"' state.json)" = 1
pid=$(pidof techo5)
touch /run/techo5/hold
trap 'unlink /run/techo5/hold' EXIT
kill -TERM "$pid"
for n in $(seq 1 20); do pidof techo5 >/dev/null || break; sleep 1; done
if pidof techo5 >/dev/null; then exit 1; fi
cp -p state.json wake83-prep/before.json
sed -i 's/"id": "hey_jarvis"/"id": "vendor_computer"/' state.json
grep '"id": "vendor_computer"' state.json
sync
