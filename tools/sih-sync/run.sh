#!/bin/bash
# T3가 띄우는 self-improving-harness local-agent를 Mac과 VM(agent-sandbox) 모두 origin/main 최신으로 올린다.
# 실제 일(fetch → checkout → build → 옛 어댑터 정리)은 각 머신의 sih-sync-main이 한다.
#   Mac: ~/.local/bin/sih-sync-main   VM: /opt/sih/bin/sih-sync-main
# 이 스크립트는 둘을 동시에 돌리고, 중복 실행을 막고, 로그를 남기고, 결과를 머신마다 알린다.
set -uo pipefail
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"

mac_sync="$HOME/.local/bin/sih-sync-main"
mac_checkout="$HOME/.local/share/sih/main"
vm_host="${SIH_SYNC_VM_HOST:-agent-sandbox}"
vm_sync="/opt/sih/bin/sih-sync-main"
vm_checkout="/opt/sih/repo"
logs="$HOME/Library/Logs/sih-sync"
lock="$logs/sih-sync.lock"
notify() { osascript -e "display notification \"$1\" with title \"Harness sync\"" >/dev/null; }
# 알림 문자열에 넣어도 AppleScript가 깨지지 않게 따옴표와 역슬래시를 뺀다.
last_line() { grep -v -i -E 'numpy|tcp_upload|tunnel|^WARNING|^$' "$1" | tail -1 | tr -d '"\\'; }

mkdir -p "$logs"
# 같은 버튼을 두 번 눌러도 한 번만 돈다.
if ! mkdir "$lock" 2>/dev/null; then
  notify "이미 실행 중입니다"
  exit 1
fi
trap 'rmdir "$lock"' EXIT

stamp="$(date +%Y%m%d-%H%M%S)"

# $1=이름 $2=로그 $3=종료 코드 $4=이전 SHA $5=이후 SHA
report() {
  if [ "$3" -ne 0 ]; then
    notify "$1 실패 (종료 코드 $3): $(last_line "$2")"
  elif [ "$4" = "$5" ]; then
    notify "$1 이미 최신입니다 ($5), 다시 빌드했습니다"
  elif grep -q '^restart scheduled' "$2"; then
    notify "$1 $4 → $5. 도는 turn이 끝나면 어댑터를 새로 띄웁니다"
  else
    notify "$1 $4 → $5. 다음 turn부터 새 코드로 돕니다"
  fi
}

sync_mac() {
  local out="$logs/sih-sync-$stamp.mac.log" before after rc
  if [ ! -x "$mac_sync" ]; then
    notify "Mac: $mac_sync 이 없습니다"
    return 1
  fi
  before="$(git -C "$mac_checkout" rev-parse --short HEAD 2>/dev/null || echo '?')"
  "$mac_sync" >"$out" 2>&1
  rc=$?
  after="$(git -C "$mac_checkout" rev-parse --short HEAD 2>/dev/null || echo '?')"
  report "Mac:" "$out" "$rc" "$before" "$after"
  return "$rc"
}

sync_vm() {
  local out="$logs/sih-sync-$stamp.vm.log" rc before after
  # 한 번의 ssh로 이전 SHA, sync, 이후 SHA를 모두 받는다. IAP 터널이라 연결에 수십 초 걸릴 수 있다.
  ssh -o BatchMode=yes -o ConnectTimeout=90 "$vm_host" \
    "echo \"before: \$(git -C $vm_checkout rev-parse --short HEAD)\"; $vm_sync; rc=\$?; echo \"after: \$(git -C $vm_checkout rev-parse --short HEAD)\"; exit \$rc" \
    </dev/null >"$out" 2>&1
  rc=$?
  before="$(sed -n 's/^before: //p' "$out" | tail -1)"
  after="$(sed -n 's/^after: //p' "$out" | tail -1)"
  report "VM:" "$out" "$rc" "${before:-?}" "${after:-?}"
  return "$rc"
}

notify "Mac과 VM에서 origin/main 받아서 빌드합니다"
sync_mac &
mac_pid=$!
sync_vm &
vm_pid=$!
wait "$mac_pid"; mac_rc=$?
wait "$vm_pid"; vm_rc=$?
[ "$mac_rc" -eq 0 ] && [ "$vm_rc" -eq 0 ]
