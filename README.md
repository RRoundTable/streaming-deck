# streaming-deck

키보드 단축키(나중에 Stream Deck)로 업무 모드를 바꾸고 Obsidian 기록 볼트에 로그를 남긴다. 목표와 설계는 [docs/GOAL.md](docs/GOAL.md), [docs/reference/design.md](docs/reference/design.md).

## 동작

| 키 | 명령 | 하는 일 |
|---|---|---|
| ⌃⌥1 | `bin/sd start-day` | 데일리 노트·오늘 로그 생성 → Google Calendar·Tasks·노트 열기 |
| ⌃⌥2 | `bin/sd deep [완료 조건]` | 선택창(MIT leaf 항목만. 새로 입력하면 로그에만 기록) → 방해금지 → 로그 → Slack·Mail 숨김 → 50분 동안 Discord·KakaoTalk 차단 → 종료 시 방해금지 해제·알림 |
| ⌃⌥3 | `bin/sd deep25 [완료 조건]` | ⌃⌥2와 같고 블록 길이만 25분. 로그는 `deep25`, 진행도에 25분 더함 |
| ⌃⌥2·⌃⌥3 (블록 중) | `bin/sd stop` | 블록 중단: 방해금지 해제 → 로그에 `interrupt — 다음: 하던 작업` (진행 분에는 안 더함) |
| ⌃⌥0 | `bin/sd shutdown` | 블록 해제·방해금지 해제 → 로그 → 노트 열기 |
| | `bin/sd status` | 상태 한 줄 (메뉴 막대·HUD가 표시) |
| | `bin/sd timer` | 진행 중인 블록의 끝나는 시각·길이 (HUD 타이머가 표시) |
| | `bin/sd agenda` | 다음 자리 비움 한 줄: 가까운 공백과 다음 긴 공백(미팅·식사·퇴근·휴일) (Stream Deck 자리 비움 키가 표시). 일정·공휴일은 macOS 캘린더에서 읽는다 |
| | `bin/sd calendar` | Google Calendar 오늘 보기 열기 (자리 비움 키를 누르면 실행) |
| | `bin/vault-sync` | record-vault·round-vault를 커밋 → `pull --rebase` → push, 결과 알림 (Stream Deck: System > Open `~/Applications/Vault Sync.app`) |

- 키, 메뉴 막대(`🎯 32m`), 화면 오른쪽 아래 HUD(전체 문구, 블록 중에는 줄어드는 링 + `MM:SS`. 블록 사이에는 `📌 1/6 · 다음 MIT`로 체크한 MIT 수), 알림은 Hammerspoon(`hammerspoon/sd.lua`)이 맡는다.
- 방해금지는 단축어 `SD Focus On`/`SD Focus Off`를 `bin/sd`가 부른다.
- 기록 볼트: `~/workspace/personal/record-vault`. 데일리 노트는 `Daily/`, 로그는 `Logs/`(노트에 임베드).

## 도구 (`tools/`)

`sd`와 독립된 Stream Deck 도구. 각 폴더의 README에 키와 설치 방법이 있다.

- [sih-sync](tools/sih-sync/README.md): self-improving-harness local-agent를 Mac·VM 모두 origin/main 최신으로 받아 다시 빌드 (`sih-sync-main`)
- [polish](tools/polish/README.md): ⌃⌥E로 선택한 텍스트(없으면 입력창 전체)를 자연스러운 업무 영어로 교체 (`claude -p`)

## 새 Mac에 설치

```bash
brew install --cask hammerspoon
git clone git@github.com:RRoundTable/streaming-deck.git && cd streaming-deck && bin/setup
```

그다음 단축어 2개, 권한, 동작 확인은 [docs/reference/setup.md](docs/reference/setup.md). Claude Code에서는 이 저장소를 열고 "streaming-deck 설치해줘"라고 하면 `setup-streaming-deck` skill이 안내한다.
