# sih-sync

버튼 하나로 T3 Code가 띄우는 self-improving-harness local-agent를 Mac과 VM(`agent-sandbox`) 모두 `origin/main` 최신으로 올린다. 둘은 동시에 돌고, 끝나면 머신마다 알림이 뜬다.

| 키 | 하는 일 |
|---|---|
| Open 액션 → `Harness Sync.app` | Mac·VM의 `sih-sync-main` 동시 실행 → 머신마다 알림 (`옛 SHA → 새 SHA`) |

## 동작

실제 일은 머신마다 있는 `sih-sync-main`이 한다 (이 레포 밖, 머신마다 따로 둔다).

| | Mac | VM (`ssh agent-sandbox`) |
|---|---|---|
| 스크립트 | `~/.local/bin/sih-sync-main` | `/opt/sih/bin/sih-sync-main` |
| checkout | `~/.local/share/sih/main` | `/opt/sih/repo` |
| 빌드 | `cargo build --release -p cli` | `scripts/build-static-docker.sh` (정적 musl binary) |
| 옛 어댑터 | 도는 turn이 있으면 `sih-sync-restart-watcher`가 끝난 뒤 끝낸다 | 바로 끝낸다 |

둘 다 `git fetch origin main` → `origin/main`을 detached checkout → 빌드 → 옛 local-agent 어댑터를 끝낸다. T3가 다음 turn에 새 코드로 다시 띄운다.

`run.sh`는 둘을 동시에 돌리고, 중복 실행을 막고(`mkdir` lock), 로그를 `~/Library/Logs/sih-sync/`에 `*.mac.log`·`*.vm.log`로 남기고, 결과를 머신마다 알린다.

- VM은 IAP 터널로 붙으므로 `gcloud` 로그인이 살아 있어야 한다. 끊겼으면 VM 알림이 실패로 뜬다 (`tools/gcloud-auth`로 다시 로그인).
- VM 호스트는 `SIH_SYNC_VM_HOST`로 바꿀 수 있다 (기본 `agent-sandbox`).

- 이미 최신이어도 다시 빌드한다. 알림에 "이미 최신입니다"가 뜬다.
- 빌드는 수십 초~몇 분 걸린다. 시작에 한 번, 끝에 머신마다 한 번 알림이 뜬다.

## 설치

```bash
tools/sih-sync/build.sh
```

`~/Applications/Harness Sync.app`이 만들어진다.

Stream Deck: **System → Open** 액션을 키에 올리고 App/File에 `~/Applications/Harness Sync.app`을 지정한다.
