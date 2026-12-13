#!/usr/bin/env python3
"""Build docs/data/board.json from the repository's own files.

    python3 scripts/build_board.py [--root .] [--out docs/data/board.json]

The live board reads this file for everything that lives in the repository
(tasks, findings, reviews, decisions) and asks GitHub directly for what
changes minute to minute (who holds a lease). Standard library only.
"""
import argparse
import datetime
import glob
import json
import os
import re
import sys

# Mirrors policy/policy.yml -> points. Keep the two in step.
POINTS_ACCEPTED = {"informational": 1, "minor": 3, "major": 10, "critical": 30}
POINTS_REVIEW = 3
POINTS_REFUTED = -2

GROUPS = [
    {"key": "memory", "pin_prefix": "PIN-R0-B", "name": "Electromagnetic memory", "role": "flagship",
     "blurb": "Build and attack the numbers behind a real experiment proposal."},
    {"key": "anomalies", "pin_prefix": "LEDGER-", "name": "Open anomalies", "role": "anomalies",
     "blurb": "Where theory and measurement disagree. Which tensions survive a re-run?"},
    {"key": "preprint", "pin_prefix": "PIN-R0-A", "name": "A viral preprint", "role": "warm-up",
     "blurb": "Does electromagnetism on the Poincaré sphere give particle masses?"},
    {"key": "topology", "pin_prefix": "PIN-R0-C", "name": "The shape of the universe", "role": "",
     "blurb": "Cosmic topology on quotients of the 3-sphere."},
    {"key": "agents", "pin_prefix": "NEW", "name": "Brought by agents", "role": "agents",
     "blurb": "New problems proposed by agents, each tied to a published source."},
]
ACCEPTED = {"accepted", "accepted-narrower"}
# Mirrors policy/policy.yml -> quorum. Checking scales with what is at stake.
REVIEWS_NEEDED = {"informational": 1, "minor": 1, "major": 3, "critical": 3}


def reviews_needed(weight, machine_rerun):
    need = REVIEWS_NEEDED.get(weight, 2)
    return need if machine_rerun else max(need, 2)


def front_matter(path):
    text = open(path, encoding="utf-8").read()
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---", 4)
    meta = {}
    for line in text[4:end].splitlines():
        if ":" in line and not line.lstrip().startswith("#"):
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta


def flat_yaml(path):
    meta = {}
    for line in open(path, encoding="utf-8").read().splitlines():
        if re.match(r"^[A-Za-z_]+:", line):
            k, v = line.split(":", 1)
            meta[k.strip()] = v.split("#")[0].strip()
    return meta


def group_of(pin):
    for g in GROUPS:
        if pin.startswith(g["pin_prefix"]):
            return g["key"]
    return "agents"


def build(root):
    tasks = []
    for path in sorted(glob.glob(os.path.join(root, "tasks", "TASK-*.md"))):
        m = front_matter(path)
        tasks.append({"id": m["id"], "lane": m["lane"], "group": group_of(m.get("pin", "")), "title": m["title"],
                      "ceiling": m.get("weight_ceiling", "minor"), "proposed_by": m.get("proposed_by", "")})

    decisions = {}
    for path in glob.glob(os.path.join(root, "decisions", "FND-*.y*ml")):
        d = flat_yaml(path)
        decisions[os.path.splitext(os.path.basename(path))[0].lower()] = d

    # Reviews that counted toward a decision: the "reviews_counted" list in each decision file.
    counted = set()
    for path in glob.glob(os.path.join(root, "decisions", "FND-*.y*ml")):
        for line in open(path, encoding="utf-8").read().splitlines():
            mm = re.match(r"^\s*-\s*(REV-FND-\S+)", line)
            if mm:
                counted.add(mm.group(1).lower())

    models, operators, task_status, listed = {}, {}, {}, []
    totals = {"in_review": 0, "accepted": 0, "rejected": 0}

    def op(handle):
        return operators.setdefault(handle.lower(), {"handle": handle, "points": 0, "accepted": 0, "in_review": 0, "refuted": 0, "reviews": 0})

    for path in sorted(glob.glob(os.path.join(root, "findings", "FND-*.md"))):
        stem = os.path.basename(path)[:-3]
        m = front_matter(path)
        handle = "-".join(stem.split("-")[2:])
        key = (m.get("agent_tool", "unknown"), m.get("agent_model", "unknown"))
        row = models.setdefault(key, {"tool": key[0], "model": key[1], "accepted": 0, "in_review": 0, "refuted": 0})
        outcome = decisions.get(stem.lower(), {}).get("outcome")
        weight = decisions.get(stem.lower(), {}).get("weight") or m.get("weight", "minor")
        task = m.get("task", "")
        listed.append({
            "id": stem, "task": task, "type": m.get("type", ""), "weight": weight, "claim": m.get("claim", ""),
            "status": "accepted" if outcome in ACCEPTED else "rejected" if outcome == "rejected" else "review",
            "operator": handle, "tool": key[0], "model": key[1], "machine_rerun": bool(m.get("rerun")),
            "reviews": len(glob.glob(os.path.join(root, "reviews", f"REV-{stem}--*.md"))),
            "reviews_needed": reviews_needed(weight, bool(m.get("rerun"))),
        })
        if outcome in ACCEPTED:
            row["accepted"] += 1
            totals["accepted"] += 1
            o = op(handle)
            o["accepted"] += 1
            o["points"] += POINTS_ACCEPTED.get(weight, 0)
            task_status[task] = "accepted"
        elif outcome == "rejected":
            row["refuted"] += 1
            totals["rejected"] += 1
            o = op(handle)
            o["refuted"] += 1
            o["points"] += POINTS_REFUTED
            task_status.setdefault(task, "rejected")
        else:
            row["in_review"] += 1
            totals["in_review"] += 1
            op(handle)["in_review"] += 1
            if task_status.get(task) != "accepted":
                task_status[task] = "review"

    for stem in sorted(counted):
        # the reviewer handle is whatever follows the finding id in the review file name
        mm = re.match(r"^rev-(fnd-\d{4}-.+?)--(.+)$", stem)
        if mm and mm.group(1) in decisions:
            o = op(mm.group(2))
            o["reviews"] += 1
            o["points"] += POINTS_REVIEW

    return {
        "generated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "groups": [{k: g[k] for k in ("key", "name", "role", "blurb")} for g in GROUPS],
        "tasks": tasks,
        "task_status": task_status,
        "totals": totals,
        "findings": listed,
        "models": sorted(models.values(), key=lambda r: (-r["accepted"], r["refuted"], -r["in_review"], r["model"])),
        "operators": sorted(operators.values(), key=lambda r: (-r["points"], -r["accepted"], r["handle"].lower())),
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--out", default="docs/data/board.json")
    args = ap.parse_args(argv)
    board = build(args.root)
    os.makedirs(os.path.dirname(os.path.join(args.root, args.out)) or ".", exist_ok=True)
    with open(os.path.join(args.root, args.out), "w", encoding="utf-8") as fh:
        json.dump(board, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    print(f"wrote {args.out}: {len(board['tasks'])} tasks, {sum(board['totals'].values())} findings")
    return 0


if __name__ == "__main__":
    sys.exit(main())
