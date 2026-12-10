#!/bin/bash
# T3가 띄우는 self-improving-harness local-agent를 origin/main 최신으로 올린다.
# 실제 일(fetch → checkout → cargo build → 옛 어댑터 정리)은 ~/.local/bin/sih-sync-main이 한다.
# 이 스크립트는 중복 실행을 막고, 로그를 남기고, 결과를 알림으로 알린다.
set -uo pipefail
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"

sync="$HOME/.local/bin/sih-sync-main"
checkout="$HOME/.local/share/sih/main"
logs="$HOME/Library/Logs/sih-sync"
lock="$logs/sih-sync.lock"
notify() { osascript -e "display notification \"$1\" with title \"Harness sync\"" >/dev/null; }

if [ ! -x "$sync" ]; then
  notify "$sync 이 없습니다"
  exit 1
fi

mkdir -p "$logs"
# 같은 버튼을 두 번 눌러도 한 번만 돈다.
if ! mkdir "$lock" 2>/dev/null; then
  notify "이미 실행 중입니다"
  exit 1
fi
trap 'rmdir "$lock"' EXIT

out="$logs/sih-sync-$(date +%Y%m%d-%H%M%S).log"
before="$(git -C "$checkout" rev-parse --short HEAD 2>/dev/null || echo '?')"

notify "origin/main 받아서 빌드합니다"
"$sync" >"$out" 2>&1
rc=$?
after="$(git -C "$checkout" rev-parse --short HEAD 2>/dev/null || echo '?')"

if [ "$rc" -ne 0 ]; then
  notify "실패했습니다 (종료 코드 $rc): $(tail -1 "$out" | tr -d '"\\')"
  exit "$rc"
fi
if [ "$before" = "$after" ]; then
  notify "이미 최신입니다 ($after), 다시 빌드했습니다"
elif grep -q '^restart scheduled' "$out"; then
  notify "$before → $after. 도는 turn이 끝나면 어댑터를 새로 띄웁니다"
else
  notify "$before → $after. 다음 turn부터 새 코드로 돕니다"
fi
