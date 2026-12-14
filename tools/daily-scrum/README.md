# daily-scrum

버튼 하나로 서빙 팀 데일리 스크럼 댓글을 쓰고 게시한다. 팀 보드 항목에 더해 보드 밖 PR·이슈도 넣는다. 중점 프로젝트를 찾고, 보드에 끊긴 최근 이슈를 Epic·팀 보드에 잇는 일이 댓글보다 먼저 돈다.

| 키 | 하는 일 |
|---|---|
| Open 액션 → `Claude Daily Scrum.app` | `focus.py --apply` → `claude -p --model haiku`가 `post.py --apply`로 댓글 게시 → 알림 |

## 동작

1. **주말(Asia/Seoul)이면** 알림만 띄우고 끝낸다.
2. **`focus.py`가 결정적으로** 다음을 한다. 모델은 쓰지 않는다.
   - 최근 7일 동안 내게 배정된 이슈와 내가 쓴 PR을 모은다. PR은 그 PR이 닫는 이슈로 대체한다.
   - 각 항목을 부모 체인으로 올라가 가장 가까운 Epic으로 묶는다. Epic이 없으면 최상위 이슈로 묶는다.
   - 그 Epic이 있는 팀 보드 프로젝트 단위로 활동량(항목 수 + 기간 안 완료 수)을 합친다.
   - **중점 프로젝트**: 팀 보드 프로젝트 가운데 비중 20% 이상인 것, 최대 3개다. 없으면 1위 하나다.
     - 보드와 무관한 레포 활동(예: self-improving-harness)은 `outside_boards`로 따로 보인다.
     - Daily 노트의 `## MIT` 항목을 함께 낸다.
   - **보드 연결**: 보드에 없는 묶음은 루트와 같은 레포의 이슈들이 어느 Epic에 속하는지 세서 후보를 낸다.
     - **확실할 때만 쓴다**: 표 3개 이상, 한 Epic이 80% 이상, 루트가 내 이슈, Epic의 프로젝트 보드가 하나일 때다.
     - 이때 루트를 Epic의 sub-issue로 잇고, 루트와 보드에 없는 내 항목을 그 보드에 넣는다. 닫힌 항목은 `issue-record.py done`으로 Done을 맞춘다.
     - Epic 아래인데 보드에만 없는 내 항목은 보드에만 넣는다.
     - 그 밖의 묶음은 후보와 이유만 보고한다.
3. **`claude -p --model haiku`** (`prompt.md`)가 `post.py --plan`으로 묶음을 받아 ADR식 결정·이유 문장을 쓰고, `post.py --themes <파일> --apply`로 게시한 뒤 결과를 보고한다.
4. **`post.py`가 결정적으로** 댓글을 만든다. 플러그인 `daily-scrum.py comment`는 팀 보드 항목만 쓰므로 보드 밖 GitHub 활동을 줄로 더한다.
   - MIT는 `--today`로 넘긴다.
   - 보드 밖에서 기간 안에 병합한 PR·닫은 이슈(`off_board`)는 `--extra`로 **기타 추가사항**에 넣는다. 예: `보드 밖 완료: <제목> (repo#N, 완료, PR 1건 병합)`
   - 기간 안에 갱신된 열린 내 PR(초안·리뷰 대기·승인됨·수정 요청)과 팀 보드에 없는 열린 내 이슈는 `--today`로 **오늘 할 일**에 넣는다.
   - 댓글이 이미 `repo#N`·URL로 이름 대는 항목은 빼므로 다시 눌러도 같은 줄이 두 번 들어가지 않는다.
   - 줄마다 플러그인의 `check-refs.sh`로 형식을 보고 어긋난 줄은 빼고 결과에 남긴다. 상한은 완료 40줄, 열린 PR·이슈 각 10줄이다.
   - **ADR식 요약**: 완료 항목 2건 이상인 묶음(보드는 Epic, 보드 밖은 레포, 최대 8개)마다 한 줄을 **기타 추가사항** 맨 앞에 둔다. 예: `[결정] exp-platform: ... (이유: ...) (repo#N, repo#N, repo#N 외 24건)`
     - 문장은 모델이 쓰고 `post.py`가 검사한다: 각 100자 이하, 참조·링크·마크다운 없음, 두 자리 이상 숫자는 제목에 있는 것만. 어긋난 묶음은 `themes_rejected`로 빠진다.
     - 이미 `[결정]` 줄이 다룬 묶음은 다시 쓰지 않는다.
   - 그 초안의 `expect`·`until`로 게시한다. `draft_changed`면 한 번 다시 한다. 읽기가 불완전하면 게시하지 않는다.
5. **결과**는 `~/Library/Logs/claude-task/daily-scrum-<시각>.md`에, focus 결과는 같은 이름의 `.focus.json`에 남는다.

- **계정**: 로컬 맥북 계정만 쓴다. `ANTHROPIC_API_KEY`, `GH_TOKEN` 등을 지우고 `claude` 키체인 로그인과 `gh` keyring 계정으로 돈다.
- **모델**: 기본은 Haiku다. Haiku로 부족하면 앱 실행 환경에 `DAILY_SCRUM_MODEL=sonnet`을 준다.
- **보드 쓰기 권한**: `gh` 토큰에 `project` scope가 필요하다.

## 손으로 확인

```bash
python3 tools/daily-scrum/focus.py --note ~/workspace/personal/record-vault/Daily/$(date +%F).md > /tmp/focus.json   # 쓰기 없이 결과만
python3 tools/daily-scrum/post.py --focus /tmp/focus.json --plan   # ADR식 요약을 쓸 묶음
python3 tools/daily-scrum/post.py --focus /tmp/focus.json --themes themes.json   # 게시 없이 초안과 더할 줄만
```

## 설치

```bash
tools/daily-scrum/build.sh
```

`~/Applications/Claude Daily Scrum.app`을 새로 만든다. Stream Deck: **System → Open** 액션의 App/File에 이 앱을 지정한다.
