#!/bin/bash
# 데일리 스크럼을 사람 없이 끝까지 돌린다.
# 1) focus.py가 중점 프로젝트를 찾고 확실한 묶음만 Epic·보드에 잇는다.
# 2) claude -p (Haiku, 로컬 로그인)가 serving-team:write-daily-scrum으로 댓글을 쓴다.
# 결과는 ~/Library/Logs/claude-task/에 남기고 알림을 띄운다.
set -uo pipefail
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
# 로컬 맥북 계정만 쓴다: claude는 키체인 로그인, gh는 keyring 계정.
unset ANTHROPIC_API_KEY ANTHROPIC_AUTH_TOKEN CLAUDE_CONFIG_DIR GH_TOKEN GITHUB_TOKEN GH_REPO

here="$(cd "$(dirname "$0")" && pwd)"
model="${DAILY_SCRUM_MODEL:-haiku}"
logs="$HOME/Library/Logs/claude-task"
lock="$logs/daily-scrum.lock"
note="$HOME/workspace/personal/record-vault/Daily/$(TZ=Asia/Seoul date +%F).md"
notify() { osascript -e "display notification \"$1\" with title \"Claude: daily-scrum\"" >/dev/null; }

if [ "$(TZ=Asia/Seoul date +%u)" -ge 6 ]; then
  notify "주말이라 건너뜁니다"
  exit 0
fi

mkdir -p "$logs"
# 같은 버튼을 두 번 눌러도 한 번만 돈다.
if ! mkdir "$lock" 2>/dev/null; then
  notify "이미 실행 중입니다"
  exit 1
fi
trap 'rmdir "$lock"' EXIT

stamp="$(date +%Y%m%d-%H%M%S)"
out="$logs/daily-scrum-$stamp.md"
focus="$logs/daily-scrum-$stamp.focus.json"
plugin_root="$(python3 -c 'import json,os; print(json.load(open(os.path.expanduser("~/.claude/plugins/installed_plugins.json")))["plugins"]["serving-team@a2sys-claude"][0]["installPath"])')" || {
  notify "serving-team 플러그인을 찾지 못했습니다"
  exit 1
}

notify "시작했습니다"
if ! python3 "$here/focus.py" --note "$note" --apply >"$focus" 2>"$focus.err"; then
  notify "중점 프로젝트 조회 실패: $(tail -1 "$focus.err")"
  exit 1
fi

prompt="$(sed -e "s|{{FOCUS_JSON}}|$focus|g" -e "s|{{PLUGIN_ROOT}}|$plugin_root|g" -e "s|{{DAILY_NOTE}}|$note|g" -e "s|{{HERE}}|$here|g" "$here/prompt.md")"
cd "$HOME"
# 사람 없이 끝까지 가야 하므로 권한 확인을 끈다.
claude -p --model "$model" --permission-mode bypassPermissions "$prompt" </dev/null >"$out" 2>&1
rc=$?

if [ "$rc" -eq 0 ]; then
  notify "완료했습니다"
else
  notify "실패했습니다 (종료 코드 $rc)"
fi
exit "$rc"
