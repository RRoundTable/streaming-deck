#!/bin/bash
# sih-sync.applescript와 run.sh를 묶어 ~/Applications/Harness Sync.app 을 만든다.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
app="$HOME/Applications/Harness Sync.app"

mkdir -p "$HOME/Applications"
rm -rf "$app"
osacompile -o "$app" "$here/sih-sync.applescript"
cp "$here/run.sh" "$app/Contents/Resources/"
chmod +x "$app/Contents/Resources/run.sh"
codesign --force --deep --sign - "$app"
echo "built: $app"
