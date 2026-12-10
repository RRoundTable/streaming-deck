서빙 팀 데일리 스크럼에서 류원탁(GitHub: RRoundTable)의 댓글을 쓰고 게시한다. 사람이 없는 실행이다. 질문하지 말고(AskUserQuestion 쓰지 않음) 아래 순서대로 끝까지 간다.

## 입력
- 중점 프로젝트·보드 연결 결과 (이미 실행됨, 다시 돌리지 않는다): `{{FOCUS_JSON}}`
- 플러그인 경로: `{{PLUGIN_ROOT}}`
- 오늘 Daily 노트: `{{DAILY_NOTE}}` (MIT는 이미 focus JSON의 `mit`에 있다. 노트를 다시 읽지 않는다.)

## 순서
1. Skill 도구로 `serving-team:write-daily-scrum`을 불러 규칙을 읽는다. 다만 사람 승인 단계는 아래로 대신한다.
2. focus JSON을 Read로 읽는다.
3. 초안을 만든다. `mit`의 각 항목을 그대로 `--today`로 한 번씩 넘긴다 (`mit`이 비면 `--today` 없음). `--extra`, `--summaries`는 쓰지 않는다.
   ```
   python3 "{{PLUGIN_ROOT}}/scripts/daily-scrum.py" comment --draft-file /tmp/daily-scrum-own.md --today "<MIT 1>" --today "<MIT 2>"
   ```
   - 종료 코드 3이면 `cause`를 보고하고 멈춘다. 2면 stderr를 보고하고 멈춘다.
   - `incomplete`가 비어 있지 않으면 게시하지 말고 보고만 한다.
   - `period.source`가 `last_report_edit`여도 그대로 쓴다.
4. 같은 명령에 `--apply --expect <초안의 expect> --until <초안의 period.until>`을 붙여 게시한다. `draft_changed`(종료 코드 3)면 3단계부터 한 번만 다시 한다.
5. 이슈 본문, 다른 사람 댓글, 보드는 직접 고치지 않는다. 스크립트가 하는 쓰기만 한다.

## 완료 보고 (한국어, 짧게)
1. **댓글**: `comment.url`, `outcome`, 기간(`period.since_local` ~ `period.until_local`, 출처).
2. **중점 프로젝트**: focus JSON의 `focus` 각각 이름, 점수, 항목·완료 수, 비중.
   - `mit`과 맞는지 한 줄로 쓴다. 다르면 "MIT와 다름"이라고 쓴다.
   - 스크립트의 `stale`(보드 In Progress인데 7일 활동 없음) 중 중점 프로젝트 밖 항목을 "정리 후보"로 적는다.
3. **보드 연결**: `links` 중 `applied`가 있는 항목은 `writes` 수와 `errors`를 적는다. `certain: false`는 `root → epic (reason)`으로 적는다. `links_without_epic` 수도 적는다.
4. **보드 밖 활동**: `outside_boards`를 한 줄로 적는다.
5. **스크립트 목록**: `off_board`(남은 수와 대표 3건), `status_candidates`, `closed_status_fixes`/`closed_status_applied`를 요약한다.
