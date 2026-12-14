#!/bin/bash
# daily-scrum.applescript와 실행 파일들을 묶어 ~/Applications/Claude Daily Scrum.app 을 만든다.
# Stream Deck 키가 이미 이 경로를 열고 있으므로 이름을 바꾸지 않는다.
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
app="$HOME/Applications/Claude Daily Scrum.app"

mkdir -p "$HOME/Applications"
rm -rf "$app"
osacompile -o "$app" "$here/daily-scrum.applescript"
cp "$here/run.sh" "$here/focus.py" "$here/post.py" "$here/prompt.md" "$app/Contents/Resources/"
chmod +x "$app/Contents/Resources/run.sh"
codesign --force --deep --sign - "$app"
echo "built: $app"
