#!/bin/bash
# Only after owner consent. No firmware write. Never replace an existing package.
set -euo pipefail
test "$1" = --consent-mic-and-restart
host=$2; key=$3; package=$4
sshshow(){ ssh -o StrictHostKeyChecking=yes -o BatchMode=yes -i "$key" "root@$host" "$@"; }
stage=$(sshshow 'set -e; case $(cat /run/techo5/board) in checkers|cronos) ;; *) exit 1;; esac; test "$(uname -m)" = aarch64; test ! -e /data/techo5-addons/jarvis-onset; mktemp -d /data/onset.XXXXXX')
[[ $stage =~ ^/data/onset\.[a-zA-Z0-9]+$ ]]
echo "Staging: $stage"
sshshow "cd $stage && tar xf - && sha256sum -c checks" <"$package"
test "$(wc -c < "$5/client.secret")" -eq 64
sshshow "set -e; umask 077; mkdir $stage/state; cat >$stage/state/client.secret" < "$5/client.secret"
sshshow "cat >$stage/state/server.crt" < "$5/server.crt"
stamp=$(date -u +%FT%TZ)
sshshow "sh -s -- $stage $stamp" <<'REMOTE'
set -eu
cd /data/techo5-addons
test ! -e /run/techo5/hold
test ! -e jarvis-onset
old=$(pidof techo5)
touch /run/techo5/hold
trap 'rm -f /run/techo5/hold' EXIT
kill -TERM "$old"
for i in 1 2 3 4 5 6 7 8; do kill -0 "$old" 2>/dev/null || break; sleep 1; done
if kill -0 "$old" 2>/dev/null; then exit 1; fi
uid=30000
if test -f next-uid; then uid=$(cat next-uid); fi
case "$uid" in 30[0-9][0-9][0-9]) ;; *) exit 1;; esac
for f in */uid; do
 test -f "$f" || continue
 used=$(cat "$f")
 case "$used" in 30[0-9][0-9][0-9]) ;; *) exit 1;; esac
 if test "$used" -ge "$uid"; then uid=$((used+1)); fi
done
test "$uid" -le 30999
test ! -e jarvis-onset
echo "$uid" >"$1/uid"
cat >"$1/installed.json" <<JSON
{"id":"jarvis-onset","version":"0.2.0","name":"Jarvis Sprachbeginn","author":"OpenClaw","arch":"arm64","uid":$uid,"enabled":true,"agreed":{"ports":[],"root":false,"capabilities":["voice.events","mic.listen","entities","settings"],"entities":["sensor.signal","sensor.times"]},"agreed_at":"$2","installed_at":"$2","disk_mb":5,"requires":["api1","voice1","mic1"]}
JSON
test -s "$1/state/client.secret"
chown -R "$uid:$uid" "$1/state"
chmod 700 "$1/state"
chmod 755 "$1" "$1/bin" "$1/bin/onset"
echo $((uid+1)) >"next-uid.$$"
mv "next-uid.$$" next-uid
mv "$1" jarvis-onset
sync
rm -f /run/techo5/hold
trap - EXIT
sleep 8
pidof techo5
pidof onset
tail -5 jarvis-onset/log
REMOTE
