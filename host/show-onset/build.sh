#!/bin/bash
set -eu
src=$(cd "$1/echod" && pwd)
here=$(cd "$(dirname "$0")" && pwd)
test "$(git -C "$src" rev-parse HEAD)" = 3fe070ee109fcb56c4b5f52c537801b16c353634
test -z "$(git -C "$src" status --porcelain -- .)"
out=$(mktemp -d)
mkdir "$out/bin"
cd "$src"
go test "$here/main.go" "$here/main_test.go" >&2
GOOS=linux GOARCH=arm64 CGO_ENABLED=0 go build -trimpath -ldflags '-s -w' -o "$out/bin/onset" "$here/main.go"
cp "$here/addon.json" "$out/"
cd "$out"
sha256sum addon.json bin/onset >checks
tar cf package.tar addon.json bin/onset checks
echo "$out/package.tar"
