#!/bin/bash
set -euo pipefail
src=$(cd "$1/echod" && pwd)
here=$(cd "$(dirname "$0")" && pwd)
[[ $2 =~ ^[a-zA-Z0-9.-]+$ ]]
test "$(git -C "$src" rev-parse HEAD)" = b212b1c0864bac2e60b3f6b02abd69bd7033fa8d
test -z "$(git -C "$src" status --porcelain -- pkg/addonapi go.mod go.sum)"
out=$(mktemp -d); mkdir "$out/bin"; cd "$src"
go test "$here/main.go" "$here/stream.go" "$here/main_test.go" >&2
GOOS=linux GOARCH=arm64 CGO_ENABLED=0 go build -trimpath -ldflags "-s -w -X main.endpoint=$2:18447" -o "$out/bin/onset" "$here/main.go" "$here/stream.go"
cp "$here/addon.json" "$out/";cd "$out";sha256sum addon.json bin/onset > checks;tar cf package.tar addon.json bin/onset checks;echo "$out/package.tar"
