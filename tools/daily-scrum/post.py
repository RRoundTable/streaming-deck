#!/usr/bin/env python3
"""데일리 스크럼 댓글을 만들고 게시한다. 보드 밖 GitHub 활동(PR·이슈)도 댓글에 넣는다.

사용: post.py --focus <focus.json> --plan            # ADR식 요약을 쓸 묶음
      post.py --focus <focus.json> [--themes <json>] [--apply]

플러그인 스크립트(daily-scrum.py comment)는 팀 보드에 있는 항목만 댓글에 쓴다.
보드 밖에서 끝낸 일(off_board)과 아직 열린 내 PR·이슈는 빠지므로 여기서 줄로 만들어 넘긴다.

1. 초안을 한 번 만든다 (MIT는 --today).
2. 초안이 이미 이름을 대지 않은 항목만 줄로 만든다.
   - 보드 밖 완료(off_board, 병합 PR·닫힌 이슈) -> --extra (기타 추가사항)
   - 열린 내 PR, 보드 밖 열린 내 이슈 (기간 안에 갱신) -> --today (오늘 할 일)
   - 줄마다 check-refs.sh를 따로 돌려 형식 위반 줄은 뺀다.
   - 완료 항목을 Epic(보드)이나 레포(보드 밖)로 묶어 --plan으로 낸다. --themes 파일의
     결정·이유 문장을 검사해 "[결정] <영역>: <결정> (이유: <이유>) (repo#N 외 N건)" 줄로 --extra 맨 앞에 둔다.
3. 그 줄들을 붙여 초안을 다시 만들고, --apply면 그 초안의 expect·until로 게시한다.
   draft_changed면 1단계부터 한 번만 다시 한다.

결과는 JSON 한 개로 stdout에 낸다. 플러그인 스크립트가 2로 끝나면 2, 결정이 필요하면(3) 3으로 끝낸다.
"""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from focus import graphql, plugin_root  # noqa: E402

MAX_EXTRA = 40   # 보드 밖 완료 줄 상한
MAX_OPEN = 10    # 열린 PR, 열린 이슈 각각의 줄 상한
TITLE_LIMIT = 80

PR_STATE = {"APPROVED": "승인됨", "CHANGES_REQUESTED": "수정 요청", "REVIEW_REQUIRED": "리뷰 대기"}


def run_comment(script, draft_file, today, extra, apply_args=()):
    args = [sys.executable, script, "comment", "--draft-file", draft_file]
    for t in today:
        args += ["--today", t]
    for e in extra:
        args += ["--extra", e]
    args += list(apply_args)
    p = subprocess.run(args, capture_output=True, text=True)
    try:
        out = json.loads(p.stdout) if p.stdout.strip() else {}
    except json.JSONDecodeError:
        out = {}
    return p.returncode, out, p.stderr.strip()


def named(text, repo, number):
    """초안이 이 항목을 이미 이름 대는지: owner/repo#N, repo#N, 또는 URL."""
    n = str(number)
    pat = r"(?<![\w.-])(?:[\w.-]+/)?%s#%s(?!\d)|/%s/(?:issues|pull)/%s(?!\d)" % (
        re.escape(repo), n, re.escape(repo), n)
    return re.search(pat, text) is not None


def short(title):
    t = " ".join((title or "").split())
    if len(t) <= TITLE_LIMIT:
        return t
    # 참조(#N, repo#N)나 URL 가운데서 자르면 다른 번호가 되므로 그 토큰째 뺀다.
    cut = re.sub(r"\S*(?:#\d*|https?://\S*)$", "", t[:TITLE_LIMIT])
    return cut.rstrip(" (") + "..."


def off_board_lines(draft):
    text = draft.get("draft") or ""
    lines, skipped = [], []
    for e in draft.get("off_board") or []:
        repo, number = e["ref"].split("/", 1)[1].split("#")
        if named(text, repo, number):
            skipped.append(e["ref"])
            continue
        pr = "PR " if e.get("kind") == "PullRequest" else ""
        lines.append("보드 밖 완료: %s%s (%s#%s, %s)" % (pr, short(e["title"]), repo, number, e.get("label") or "완료"))
    return lines, skipped


OPEN_PR_Q = """query($q: String!) {
  search(query: $q, type: ISSUE, first: 50) {
    nodes { ... on PullRequest {
      number title url isDraft reviewDecision updatedAt repository { name }
      closingIssuesReferences(first: 5) { nodes { number repository { name } } }
    } }
  }
}"""

OPEN_ISSUE_Q = """query($q: String!) {
  search(query: $q, type: ISSUE, first: 50) {
    nodes { ... on Issue {
      number title url updatedAt repository { name } issueType { name }
      projectItems(first: 10) { nodes { isArchived project { number } } }
    } }
  }
}"""


def open_lines(org, draft, since, team_boards):
    """기간 안에 갱신된 열린 내 PR과, 팀 보드에 없는 열린 내 이슈를 오늘 할 일 줄로."""
    text = draft.get("draft") or ""
    day = since[:10]
    prs, issues = [], []
    for n in graphql(OPEN_PR_Q, q="org:%s is:pr is:open author:@me updated:>=%s sort:updated-desc" % (org, day))["search"]["nodes"]:
        if not n or n["updatedAt"] < since:
            continue
        repo = n["repository"]["name"]
        refs = [(repo, n["number"])] + [(c["repository"]["name"], c["number"]) for c in n["closingIssuesReferences"]["nodes"]]
        if any(named(text, r, k) for r, k in refs):
            continue
        state = "초안" if n["isDraft"] else PR_STATE.get(n["reviewDecision"] or "", "리뷰 대기")
        prs.append("진행 중 PR: %s (%s#%d, %s)" % (short(n["title"]), repo, n["number"], state))
    for n in graphql(OPEN_ISSUE_Q, q="org:%s is:issue is:open assignee:@me updated:>=%s sort:updated-desc" % (org, day))["search"]["nodes"]:
        if not n or n["updatedAt"] < since or (n.get("issueType") or {}).get("name") == "Epic":
            continue
        if any(not i["isArchived"] and i["project"]["number"] in team_boards for i in n["projectItems"]["nodes"]):
            continue  # 보드 항목은 플러그인 스크립트가 다룬다 (진행 중, status_candidates)
        repo = n["repository"]["name"]
        if named(text, repo, n["number"]):
            continue
        issues.append("진행 중 (보드 밖): %s (%s#%d)" % (short(n["title"]), repo, n["number"]))
    return prs, issues


def load_clean(root):
    """플러그인이 --today/--extra 줄에 쓰는 clean()을 그대로 가져온다."""
    from importlib import util
    scripts = os.path.join(root, "scripts")
    sys.path[:0] = [scripts, os.path.join(scripts, "lib")]
    spec = util.spec_from_file_location("daily_scrum", os.path.join(scripts, "daily-scrum.py"))
    mod = util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.clean


def check_lines(check_refs, clean, lines):
    """플러그인이 쓸 모양(- <clean된 줄>)으로 줄마다 check-refs.sh를 돌려 통과한 줄만 남긴다."""
    ok, bad = [], []
    for line in lines:
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
            f.write("- %s\n" % clean(line))
        p = subprocess.run(["bash", check_refs, f.name], capture_output=True, text=True)
        os.unlink(f.name)
        (ok if p.returncode == 0 else bad).append(line)
    return ok, bad


# ---------------------------------------------------------------- ADR식 요약
# 항목 줄은 자세하지만 길다. 같은 Epic(보드)이나 같은 레포(보드 밖)로 묶인 완료 항목 2건 이상은
# "무엇을 정했나(결정) / 왜(이유)" 한 줄로도 쓴다. 문장은 모델이 --themes 파일로 주고 여기서 검사한다.
MAX_THEMES = 8
THEME_LIMIT = 100
REF_RE = re.compile(r"(?<![\w.-])(?:[\w.-]+/)?([\w.-]+)#(\d+)")
LINK_RE = re.compile(r"\[([\w.-]+)#(\d+)\]\(")
BAD_THEME = re.compile(r"[`<>\[\]#@|\n\r—→]|https?:|www\.", re.I)


def done_section(text):
    """초안의 **어제 한 일** 줄들."""
    out, inside = [], False
    for line in text.splitlines():
        if re.match(r"^\*\*[^*]+\*\*\s*$", line.strip()) and not line.startswith(" "):
            inside = line.strip() == "**어제 한 일**"
            continue
        if inside:
            out.append(line)
    return out


def theme_groups(draft):
    """완료 항목을 (프로젝트, Epic) 또는 보드 밖 레포로 묶는다. 이미 [결정] 줄이 다룬 묶음은 뺀다."""
    text = draft.get("draft") or ""
    covered = {(r, n) for line in text.splitlines() if "[결정]" in line for r, n in REF_RE.findall(line)}
    groups, project, epic = {}, None, None
    for line in done_section(text):
        depth = len(line) - len(line.lstrip(" "))
        body = line.strip()[2:] if line.strip().startswith("- ") else line.strip()
        if depth == 0:
            project, epic = body.strip("*"), None
        elif depth == 2:
            epic = body
        refs = LINK_RE.findall(line)
        if depth >= 4 and refs and project:
            title = re.sub(r"\s*\(\[[^\]]+\]\([^)]*\)\).*$", "", body)
            g = groups.setdefault("%s / %s" % (project, epic or "Epic 없음"),
                                  {"area": epic if epic and epic != "Epic 없음" else project, "items": []})
            g["items"].append({"ref": "%s#%s" % refs[0], "title": title})
    for e in draft.get("off_board") or []:
        repo, number = e["ref"].split("/", 1)[1].split("#")
        g = groups.setdefault("보드 밖 / " + repo, {"area": repo + " (보드 밖)", "items": []})
        g["items"].append({"ref": "%s#%s" % (repo, number), "title": e["title"]})
    out = []
    for gid, g in groups.items():
        refs = [tuple(i["ref"].split("#")) for i in g["items"]]
        if len(g["items"]) >= 2 and not any(r in covered for r in refs):
            out.append(dict(g, id=gid))
    out.sort(key=lambda g: -len(g["items"]))
    return out[:MAX_THEMES]


def theme_problem(text, titles):
    t = (text or "").strip()
    if not t:
        return "비어 있음"
    if len(t) > THEME_LIMIT:
        return "%d자 초과" % THEME_LIMIT
    if BAD_THEME.search(t):
        return "참조, 링크, 마크다운, 줄바꿈, em dash, 화살표는 쓰지 않는다"
    joined = " ".join(titles)
    for num in re.findall(r"\d{2,}", t):
        if num not in joined:
            return "제목에 없는 숫자 %s" % num
    return None


def theme_lines(groups, themes):
    lines, rejected = [], []
    by_id = {g["id"]: g for g in groups}
    for gid, th in (themes or {}).items():
        g = by_id.get(gid)
        if g is None:
            rejected.append({"id": gid, "reason": "plan에 없는 묶음"})
            continue
        th = th if isinstance(th, dict) else {}
        titles = [i["title"] for i in g["items"]]
        bad = theme_problem(th.get("decision"), titles) or theme_problem(th.get("why"), titles)
        if bad:
            rejected.append({"id": gid, "reason": bad})
            continue
        refs = [i["ref"] for i in g["items"]]
        tail = ", ".join(refs[:3]) + (" 외 %d건" % (len(refs) - 3) if len(refs) > 3 else "")
        lines.append("[결정] %s: %s (이유: %s) (%s)" % (g["area"], th["decision"].strip().rstrip("."),
                                                     th["why"].strip().rstrip("."), tail))
    return lines, rejected


def attempt(script, check_refs, clean, org, team_boards, mit, apply, themes=None, plan=False):
    draft_file = os.path.join(tempfile.gettempdir(), "daily-scrum-own.md")
    rc, first, err = run_comment(script, draft_file, mit, [])
    if rc != 0:
        return rc, {"stage": "draft", "exit": rc, "stderr": err, "cause": first.get("cause"),
                    "decisions": first.get("decisions")}
    extra, skipped = off_board_lines(first)
    open_prs, open_issues = open_lines(org, first, first["period"]["since"], team_boards)
    overflow = {"extra": max(0, len(extra) - MAX_EXTRA), "open_prs": max(0, len(open_prs) - MAX_OPEN),
                "open_issues": max(0, len(open_issues) - MAX_OPEN)}
    extra, open_prs, open_issues = extra[:MAX_EXTRA], open_prs[:MAX_OPEN], open_issues[:MAX_OPEN]
    groups = theme_groups(first)
    if plan:
        return 0, {"stage": "plan", "themes": [{"id": g["id"], "area": g["area"], "items": g["items"]}
                                                for g in groups]}
    adr, theme_rejected = theme_lines(groups, themes)
    adr, bad_adr = check_lines(check_refs, clean, adr)
    extra, bad_extra = check_lines(check_refs, clean, extra)
    extra = adr + extra
    today_gh, bad_today = check_lines(check_refs, clean, open_prs + open_issues)

    rc, draft, err = run_comment(script, draft_file, mit + today_gh, extra)
    report = {"github_lines": {"extra": extra, "today": today_gh, "already_named": skipped,
                               "rejected_by_check_refs": bad_adr + bad_extra + bad_today, "overflow": overflow,
                               "adr": adr, "themes_open": [g["id"] for g in groups if g["id"] not in (themes or {})],
                               "themes_rejected": theme_rejected}}
    if rc != 0:
        return rc, dict(report, stage="draft_with_github", exit=rc, stderr=err, cause=draft.get("cause"))
    if draft.get("incomplete"):
        return 0, dict(report, stage="incomplete", draft=draft)
    if not apply:
        return 0, dict(report, stage="draft_only", draft=draft)
    rc, posted, err = run_comment(script, draft_file, mit + today_gh, extra,
                                  ["--apply", "--expect", draft["expect"], "--until", draft["period"]["until"]])
    return rc, dict(report, stage="applied" if rc in (0, 1) else "apply", exit=rc, stderr=err,
                    cause=posted.get("cause"), draft=draft, posted=posted)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--focus", required=True, help="focus.py 결과 JSON (mit을 읽는다)")
    ap.add_argument("--apply", action="store_true", help="게시한다 (없으면 초안만)")
    ap.add_argument("--plan", action="store_true", help="ADR식 요약을 쓸 묶음만 내고 끝낸다")
    ap.add_argument("--themes", help='{"<묶음 id>": {"decision": "...", "why": "..."}} JSON 파일')
    a = ap.parse_args()

    root = plugin_root()
    team = json.load(open(os.path.join(root, "team.json")))
    team_boards = {b["number"] for b in team["boards"]["projects"]} | {team["boards"]["operations"]["number"]}
    script = os.path.join(root, "scripts", "daily-scrum.py")
    check_refs = os.path.join(root, "skills", "dev-workflow", "assets", "check-refs.sh")
    mit = json.load(open(a.focus)).get("mit") or []
    clean = load_clean(root)
    themes = json.load(open(a.themes, encoding="utf-8")) if a.themes else None

    rc, out = attempt(script, check_refs, clean, team["org"], team_boards, mit, a.apply and not a.plan, themes, a.plan)
    if rc == 3 and out.get("cause") == "draft_changed":
        rc, out = attempt(script, check_refs, clean, team["org"], team_boards, mit, a.apply and not a.plan, themes, a.plan)
        out["retried"] = True
    json.dump(dict(out, at=dt.datetime.now().astimezone().isoformat(timespec="seconds")),
              sys.stdout, ensure_ascii=False, indent=1)
    print()
    sys.exit(rc)


if __name__ == "__main__":
    main()
