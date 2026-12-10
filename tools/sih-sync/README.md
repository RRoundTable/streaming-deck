# sih-sync

버튼 하나로 T3 Code가 띄우는 self-improving-harness local-agent를 `origin/main` 최신으로 올린다. 끝나면 알림이 뜬다.

| 키 | 하는 일 |
|---|---|
| Open 액션 → `Harness Sync.app` | `sih-sync-main` 실행 → 알림 (`옛 SHA → 새 SHA`) |

## 동작

실제 일은 `~/.local/bin/sih-sync-main`이 한다 (이 레포 밖, 머신마다 따로 둔다).

1. `~/.local/share/sih/main`에서 `git fetch origin main` → `origin/main`을 detached checkout
2. `cargo build --release -p cli`
3. 옛 local-agent 어댑터를 끝낸다. 도는 turn(`harness run`)이 있으면 바로 죽이지 않고 `sih-sync-restart-watcher`가 turn이 끝난 뒤 끝낸다. T3가 다음 turn에 새 코드로 다시 띄운다.

`run.sh`는 이것을 감싸 중복 실행을 막고(`mkdir` lock), 로그를 `~/Library/Logs/sih-sync/`에 남기고, 결과를 알린다.

- 이미 최신이어도 다시 빌드한다. 알림에 "이미 최신입니다"가 뜬다.
- 빌드는 수십 초~몇 분 걸린다. 시작과 끝에 알림이 한 번씩 뜬다.

## 설치

```bash
tools/sih-sync/build.sh
```

`~/Applications/Harness Sync.app`이 만들어진다.

Stream Deck: **System → Open** 액션을 키에 올리고 App/File에 `~/Applications/Harness Sync.app`을 지정한다.
