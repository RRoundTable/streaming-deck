서빙 팀 데일리 스크럼에서 류원탁(GitHub: RRoundTable)의 댓글을 쓰고 게시한다. 사람이 없는 실행이다. 질문하지 말고(AskUserQuestion 쓰지 않음) 아래 순서대로 끝까지 간다.

## 입력
- 중점 프로젝트·보드 연결 결과 (이미 실행됨, 다시 돌리지 않는다): `{{FOCUS_JSON}}`
- 플러그인 경로: `{{PLUGIN_ROOT}}`
- 이 도구 경로: `{{HERE}}`
- 오늘 Daily 노트: `{{DAILY_NOTE}}` (MIT는 이미 focus JSON의 `mit`에 있다. 노트를 다시 읽지 않는다.)

## 순서
1. focus JSON을 Read로 읽는다.
2. 댓글을 만들고 게시한다. 한 명령이 초안, 보드 밖 PR·이슈 줄 추가, 형식 검사, 게시, `draft_changed` 재시도까지 한다.
   ```
   python3 "{{HERE}}/post.py" --focus "{{FOCUS_JSON}}" --apply > /tmp/daily-scrum-post.json
   ```
   - 결과 JSON을 Read로 읽는다. 종료 코드 3이면 `cause`, 2면 `stderr`를 보고하고 멈춘다.
   - `stage`가 `incomplete`면 게시되지 않았다. `draft.incomplete`를 보고한다.
   - 명령을 손으로 나눠 돌리거나 `--today`, `--extra`를 따로 만들지 않는다.
3. 이슈 본문, 다른 사람 댓글, 보드는 직접 고치지 않는다. 스크립트가 하는 쓰기만 한다.

## 완료 보고 (한국어, 짧게)
1. **댓글**: `posted.comment.url`, `posted.outcome`, 기간(`draft.period.since_local` ~ `draft.period.until_local`, 출처).
   - **GitHub 반영**: `github_lines`의 `extra`(보드 밖 완료) 수, `today`(열린 PR·보드 밖 이슈) 수, `already_named` 수. `rejected_by_check_refs`와 `overflow`가 있으면 적는다.
2. **중점 프로젝트**: focus JSON의 `focus` 각각 이름, 점수, 항목·완료 수, 비중.
   - `mit`과 맞는지 한 줄로 쓴다. 다르면 "MIT와 다름"이라고 쓴다.
   - `draft.stale`(보드 In Progress인데 7일 활동 없음) 중 중점 프로젝트 밖 항목을 "정리 후보"로 적는다.
3. **보드 연결**: `links` 중 `applied`가 있는 항목은 `writes` 수와 `errors`를 적는다. `certain: false`는 `root → epic (reason)`으로 적는다. `links_without_epic` 수도 적는다.
4. **보드 밖 활동**: `outside_boards`를 한 줄로 적는다.
5. **스크립트 목록**: `draft.off_board` 수(댓글에는 들어갔고, 보드 등록 후보로 적는다), `draft.status_candidates`, `draft.closed_status_fixes`/`posted.closed_status_applied`를 요약한다.
