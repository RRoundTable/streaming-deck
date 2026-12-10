#!/usr/bin/env python3
"""최근 활동으로 중점 프로젝트를 찾고, 보드에 끊긴 묶음을 Epic·팀 보드에 잇는다.

사용: focus.py [--days 7] [--note <Daily 노트>] [--apply]

1. 최근 N일 동안 내게 배정된 이슈와 내가 쓴 PR(닫는 이슈로 대체)을 모은다.
2. 각 항목을 부모 체인으로 올라가 가장 가까운 Epic(없으면 최상위 이슈)으로 묶는다.
3. 묶음별 활동량(항목 수 + 기간 안 완료 수)으로 중점 묶음을 고른다.
4. Epic이 팀 보드에 없는 묶음은 루트와 같은 레포의 이슈들이 속한 Epic을 세어 후보를 낸다.
   표가 3개 이상이고 80% 이상이 한 Epic이며 루트가 내 이슈일 때만 "확실"로 본다.
5. --apply면 확실한 묶음만 쓴다: 루트를 Epic의 sub-issue로 잇고, 루트와 묶음 항목을
   Epic의 프로젝트 보드에 넣고, 닫힌 항목은 issue-record.py done으로 Done을 맞춘다.

결과는 JSON 한 개로 stdout에 낸다. 조회 실패는 종료 코드 2로 끝낸다.
"""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys

PLUGIN_KEY = "serving-team@a2sys-claude"

BASE = """fragment Base on Issue {
  number title url state closedAt databaseId
  repository { name }
  issueType { name }
  assignees(first: 10) { nodes { login } }
  projectItems(first: 10) { nodes { isArchived project { number } } }
}"""
CHAIN = "...Base parent { ...Base parent { ...Base parent { ...Base parent { ...Base parent { ...Base } } } } }"


def gh(args, check=True):
    p = subprocess.run(["gh"] + args, capture_output=True, text=True)
    if check and p.returncode != 0:
        sys.stderr.write("gh %s 실패: %s\n" % (" ".join(args[:3]), p.stderr.strip()))
        sys.exit(2)
    return p


def graphql(query, **variables):
    args = ["api", "graphql", "-f", "query=" + query]
    for k, v in variables.items():
        args += ["-F" if isinstance(v, int) else "-f", "%s=%s" % (k, v)]
    return json.loads(gh(args).stdout)["data"]


def plugin_root():
    path = os.path.expanduser("~/.claude/plugins/installed_plugins.json")
    entries = json.load(open(path))["plugins"].get(PLUGIN_KEY)
    if not entries:
        sys.stderr.write("%s 플러그인이 설치되어 있지 않습니다\n" % PLUGIN_KEY)
        sys.exit(2)
    return entries[0]["installPath"]


def chain_of(node):
    out = []
    while node:
        out.append(node)
        node = node.get("parent")
    return out


def ref(node):
    return "%s#%d" % (node["repository"]["name"], node["number"])


def is_epic(node):
    return (node.get("issueType") or {}).get("name") == "Epic"


def boards_of(node, team_boards):
    return sorted({i["project"]["number"] for i in node["projectItems"]["nodes"]
                   if not i["isArchived"] and i["project"]["number"] in team_boards})


def pick_board(boards, ops_board):
    """Epic이 여러 보드에 있으면 프로젝트 보드 하나를 고른다. 못 고르면 None."""
    project_boards = [b for b in boards if b != ops_board]
    if len(project_boards) == 1:
        return project_boards[0]
    if not project_boards and boards:
        return boards[0]
    return None


def search(query, pages=5):
    q = BASE + """
query($q: String!, $after: String) {
  search(query: $q, type: ISSUE, first: 100, after: $after) {
    issueCount
    pageInfo { hasNextPage endCursor }
    nodes {
      ... on Issue { %s }
      ... on PullRequest {
        number title url state mergedAt repository { name }
        closingIssuesReferences(first: 5) { nodes { %s } }
      }
    }
  }
}""" % (CHAIN, CHAIN)
    nodes, after = [], None
    for _ in range(pages):
        data = graphql(q, q=query, **({"after": after} if after else {}))["search"]
        nodes += data["nodes"]
        if not data["pageInfo"]["hasNextPage"]:
            return nodes, False
        after = data["pageInfo"]["endCursor"]
    return nodes, True


def collect(org, since):
    issues, capped_i = search("org:%s is:issue assignee:@me updated:>=%s" % (org, since))
    prs, capped_p = search("org:%s is:pr author:@me updated:>=%s" % (org, since))
    items = {}
    for n in issues:
        items[n["url"]] = {"node": n, "done": bool(n["closedAt"] and n["closedAt"][:10] >= since), "prs": 0}
    for pr in prs:
        merged = bool(pr.get("mergedAt") and pr["mergedAt"][:10] >= since)
        closing = pr["closingIssuesReferences"]["nodes"]
        if not closing:
            items.setdefault(pr["url"], {"node": None, "pr": pr, "done": merged, "prs": 1})
            continue
        for n in closing:
            it = items.setdefault(n["url"], {"node": n, "done": False, "prs": 0})
            it["prs"] += 1
            it["done"] = it["done"] or merged
    return items, capped_i or capped_p


def cluster(items, team_boards):
    clusters = {}
    for url, it in items.items():
        node = it["node"]
        if node is None:
            pr = it["pr"]
            key, head, chain = pr["url"], {"ref": "%s#%d" % (pr["repository"]["name"], pr["number"]),
                                           "title": pr["title"], "url": pr["url"], "kind": "PR",
                                           "repository": pr["repository"]["name"]}, []
        else:
            chain = chain_of(node)
            epic = next((c for c in chain if is_epic(c)), None)
            top = epic or chain[-1]
            key, head = top["url"], {"ref": ref(top), "title": top["title"], "url": top["url"],
                                     "kind": "Epic" if epic else "Issue", "repository": top["repository"]["name"]}
        c = clusters.setdefault(key, {"head": head, "head_node": None, "items": [], "done": 0})
        if chain:
            c["head_node"] = next((x for x in chain if x["url"] == key), None)
        c["items"].append({"ref": ref(node) if node else head["ref"], "url": url,
                           "state": node["state"] if node else it["pr"]["state"], "done": it["done"],
                           "prs": it["prs"], "boards": boards_of(node, team_boards) if node else [],
                           "node": node})
        c["done"] += 1 if it["done"] else 0
    for c in clusters.values():
        c["score"] = len(c["items"]) + c["done"]
        hn = c["head_node"]
        c["head"]["boards"] = boards_of(hn, team_boards) if hn else []
        c["linked"] = c["head"]["kind"] == "Epic" and bool(c["head"]["boards"])
    return sorted(clusters.values(), key=lambda c: -c["score"])


def epic_votes(org, repo, team_boards):
    q = BASE + """
query($o: String!, $r: String!) {
  repository(owner: $o, name: $r) {
    issues(first: 100, orderBy: {field: UPDATED_AT, direction: DESC}) { nodes { %s } }
  }
}""" % CHAIN
    votes = {}
    for n in graphql(q, o=org, r=repo)["repository"]["issues"]["nodes"]:
        epic = next((c for c in chain_of(n) if is_epic(c)), None)
        if epic and epic["url"] != n["url"] and boards_of(epic, team_boards):
            v = votes.setdefault(epic["url"], {"epic": epic, "count": 0})
            v["count"] += 1
    return sorted(votes.values(), key=lambda v: -v["count"])


def propose(org, c, me, team_boards, ops_board, vote_cache):
    root = c["head_node"]
    if root is None or c["head"]["kind"] == "PR":
        return {"certain": False, "reason": "이슈 없이 병합된 PR 묶음"}
    if is_epic(root):
        return {"certain": False, "reason": "Epic이 팀 보드에 없음: Epic 보드 등록은 사람이 정함"}
    if root.get("parent"):
        return {"certain": False, "reason": "부모가 Epic이 아닌 다른 이슈: 재배치는 사람이 정함"}
    repo = root["repository"]["name"]
    if repo not in vote_cache:
        vote_cache[repo] = epic_votes(org, repo, team_boards)
    votes = vote_cache[repo]
    total = sum(v["count"] for v in votes)
    if not votes:
        return {"certain": False, "reason": "같은 레포에 보드에 연결된 Epic이 없음 (Epic 필요)"}
    top = votes[0]
    epic = top["epic"]
    board = pick_board(boards_of(epic, team_boards), ops_board)
    out = {"epic": ref(epic), "epic_title": epic["title"], "board": board,
           "votes": "%d/%d" % (top["count"], total)}
    mine = me.lower() in [a["login"].lower() for a in root["assignees"]["nodes"]]
    if top["count"] < 3 or top["count"] < 0.8 * total:
        out.update(certain=False, reason="같은 레포의 Epic이 갈림")
    elif board is None:
        out.update(certain=False, reason="Epic이 프로젝트 보드 여러 곳에 있음")
    elif not mine:
        out.update(certain=False, reason="루트가 내 이슈가 아님")
    else:
        out.update(certain=True)
    return out


def apply_link(org, c, prop, issue_record, me):
    """Epic 밖 루트면 sub-issue로 잇고, 루트와 보드에 없는 내 항목을 Epic 보드에 넣는다."""
    root = c["head_node"]
    epic_repo, epic_num = prop["epic"].split("#")
    writes, errors = [], []

    def run(desc, args):
        p = gh(args, check=False)
        (writes if p.returncode == 0 else errors).append(desc if p.returncode == 0 else "%s: %s" % (desc, p.stderr.strip()))
        return p.returncode == 0

    targets = {}
    if not is_epic(root):
        if not run("%s 를 %s 의 sub-issue로" % (ref(root), prop["epic"]),
                   ["api", "-X", "POST", "repos/%s/%s/issues/%s/sub_issues" % (org, epic_repo, epic_num),
                    "-F", "sub_issue_id=%d" % root["databaseId"]]):
            return {"writes": writes, "errors": errors}
        targets[root["url"]] = root
    for it in my_off_board(c, me):
        targets[it["url"]] = it["node"]
    for url, node in targets.items():
        if run("%s 를 보드 %d에" % (ref(node), prop["board"]),
               ["project", "item-add", str(prop["board"]), "--owner", org, "--url", url]) and node["state"] == "CLOSED":
            p = subprocess.run([sys.executable, issue_record, "done", "--repo", "%s/%s" % (org, node["repository"]["name"]),
                                "--issue", str(node["number"])], capture_output=True, text=True)
            if p.returncode == 0:
                writes.append("%s Status Done 확인" % ref(node))
            else:
                errors.append("%s done (exit %d): %s" % (ref(node), p.returncode, (p.stdout or p.stderr).strip()[-300:]))
    return {"writes": writes, "errors": errors}


def my_off_board(c, me):
    return [i for i in c["items"] if i["node"] is not None and not i["boards"]
            and me.lower() in [x["login"].lower() for x in i["node"]["assignees"]["nodes"]]]


def read_mit(note):
    if not note or not os.path.exists(note):
        return []
    mit, inside = [], False
    for line in open(note, encoding="utf-8"):
        if line.startswith("## "):
            inside = line.strip() == "## MIT"
            continue
        m = re.match(r"\s*- \[[ xX]\]\s*(.*\S)", line) if inside else None
        if m:
            mit.append(m.group(1))
    return mit


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--note", help="오늘 Daily 노트 (## MIT 항목을 읽는다)")
    ap.add_argument("--apply", action="store_true", help="확실한 묶음만 Epic·보드에 잇는다")
    a = ap.parse_args()

    root = plugin_root()
    team = json.load(open(os.path.join(root, "team.json")))
    org = team["org"]
    ops_board = team["boards"]["operations"]["number"]
    titles = {b["number"]: b["title"] for b in team["boards"]["projects"]}
    titles[ops_board] = team["boards"]["operations"]["title"]
    team_boards = set(titles)
    me = gh(["api", "user", "--jq", ".login"]).stdout.strip()
    since = (dt.date.today() - dt.timedelta(days=a.days)).isoformat()

    items, capped = collect(org, since)
    clusters = cluster(items, team_boards)

    # 묶음마다 링크 후보를 내고, 프로젝트(보드 또는 후보 Epic의 보드, 없으면 레포) 단위로 합친다.
    vote_cache, groups, links = {}, {}, []
    for c in clusters:
        board = pick_board(c["head"]["boards"], ops_board)
        if c["linked"]:
            name, basis = titles.get(board, c["head"]["ref"]), "board"
            off = my_off_board(c, me)
            if off:
                prop = {"certain": board is not None, "epic": c["head"]["ref"], "epic_title": c["head"]["title"],
                        "board": board, "project": titles.get(board), "kind": "board_only"}
                if board is None:
                    prop["reason"] = "Epic이 프로젝트 보드 여러 곳에 있음"
                if a.apply and prop["certain"]:
                    prop["applied"] = apply_link(org, c, prop, os.path.join(root, "scripts", "issue-record.py"), me)
                links.append(dict(prop, kind="parent_and_board", root=c["head"]["ref"], root_title=c["head"]["title"], score=c["score"],
                                  off_board=[i["ref"] for i in off]))
        else:
            prop = propose(org, c, me, team_boards, ops_board, vote_cache)
            if prop.get("board"):
                prop["project"] = titles.get(prop["board"])
            if a.apply and prop.get("certain"):
                prop["applied"] = apply_link(org, c, prop, os.path.join(root, "scripts", "issue-record.py"), me)
            off = [i["ref"] for i in c["items"] if i["node"] is not None and not i["boards"]]
            links.append(dict(prop, kind="parent_and_board", root=c["head"]["ref"], root_title=c["head"]["title"], score=c["score"], off_board=off))
            name, basis = (prop["project"], "candidate") if prop.get("project") else \
                ("repo:" + c["head"]["repository"], "repo")
        g = groups.setdefault(name, {"name": name, "basis": basis, "score": 0, "items": 0, "done": 0, "heads": []})
        if basis == "board":
            g["basis"] = "board"
        g["score"] += c["score"]
        g["items"] += len(c["items"])
        g["done"] += c["done"]
        g["heads"].append(c["head"]["ref"])

    # 중점은 팀 보드 프로젝트(이미 연결 또는 후보) 안에서만 고른다. 보드와 무관한 레포 활동은 따로 보인다.
    for g in groups.values():
        g["heads"] = g["heads"][:8]
    ranked = sorted((g for g in groups.values() if g["basis"] != "repo"), key=lambda g: -g["score"])
    outside = sorted((g for g in groups.values() if g["basis"] == "repo"), key=lambda g: -g["score"])
    total = sum(g["score"] for g in ranked) or 1
    for g in ranked:
        g["share"] = round(g["score"] / total, 2)
    focus = [g for g in ranked if g["score"] >= 3 and g["share"] >= 0.2][:3] or ranked[:1]
    links.sort(key=lambda l: (not l.get("certain"), -l["score"]))

    json.dump({"me": me, "since": since, "days": a.days, "applied": a.apply, "capped": capped,
               "mit": read_mit(a.note), "focus": focus, "others": ranked[len(focus):][:6],
               "outside_boards": [{k: g[k] for k in ("name", "score", "items", "done")} for g in outside[:6]],
               "links": [l for l in links if l.get("certain") or l.get("epic")][:15],
               "links_certain": len([l for l in links if l.get("certain")]),
               "links_without_epic": len([l for l in links if not l.get("epic")])},
              sys.stdout, ensure_ascii=False, indent=1)
    print()


if __name__ == "__main__":
    main()
