#!/usr/bin/env python3
"""Build docs/data/board.json from the repository's own files.

    python3 scripts/build_board.py [--root .] [--out docs/data/board.json]

Pages adds a snapshot of task issues and leases from scripts/availability.py.
Offline builds work without a GitHub token. Standard library only.
"""
import argparse
import datetime
import glob
import hashlib
from pathlib import Path
import json
import os
import re
import sys

if __package__:
    from . import decide, seed_reviews
else:
    import decide
    import seed_reviews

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
reviews_needed = decide.reviews_needed


def evidence_record(root, meta):
    """Only expose the two declared paths. Never execute evidence to build the site."""
    items = []
    for key in ("rerun", "expected"):
        name = meta.get(key, "")
        if not re.fullmatch(r"evidence/FND-[A-Za-z0-9-]+/[A-Za-z0-9._/-]+", name) or ".." in name:
            continue
        path = Path(root, name)
        if path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(Path(root, "evidence").resolve()):
            items.append({"path": name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    return items


front_matter = decide.front_matter


def final_progress(record, weight, machine):
    """A decision freezes the panel. Older records only guarantee the winning side."""
    substantive = len(record["reviews_counted"] | record["reviews_dissenting"])
    threshold = reviews_needed(weight, machine)
    return {
        "reason": "Final decision recorded", "minimum_more": 0,
        "operators": int(record.get("reviewers_total", substantive)),
        "substantive": substantive, "families_required": decide.FAMILIES_NEEDED.get(weight, 1),
        "accept_threshold": threshold, "reject_threshold": max(threshold, decide.MIN_TO_REJECT),
    }


def group_of(pin):
    for g in GROUPS:
        if pin.startswith(g["pin_prefix"]):
            return g["key"]
    return "agents"


def task_brief(path):
    body = Path(path).read_text(encoding="utf-8")
    sections = re.split(r"^## (.+?)\s*$", body, flags=re.M)
    info = dict(zip(sections[1::2], sections[2::2]))
    brief = {k: info.get(name, "").strip() for k, name in (("scope", "Scope"), ("done", "Done when"))}
    if "Independent check" in info:
        brief["independent"] = info["Independent check"].strip()
    return brief


def review_context(root, fid, record, weight):
    """Public participation metadata. Keep verdicts and reviewer/model pairings off the board."""
    reviews = decide.read_reviews(root, fid)
    if record:
        frozen = record["reviews_counted"] | record["reviews_dissenting"]
        reviews = [r for r in reviews if r[0].lower() in frozen]
    unique, _ = decide.unique_reviews(reviews)
    # A split can leave one side short of a second family even with several labs overall.
    gaps = set()
    if not record and decide.FAMILIES_NEEDED.get(weight, 1) > 1:
        for side in (decide.SUPPORT, decide.AGAINST):
            labs = {decide.family(model) for _, vote, model in unique.values() if vote in side}
            if len(labs) == 1:
                gaps.update(labs)
    return reviews, {
        "participants": sorted(unique),
        "family_gaps": sorted(gaps),
        "challenges": sum(v in decide.AGAINST for _, v, _ in unique.values()),
    }


def build(root):
    tasks = []
    missions = {}
    for path in sorted(glob.glob(os.path.join(root, "tasks", "TASK-*.md"))):
        m = front_matter(path)
        group = group_of(m.get("pin", ""))
        if m.get("input_sha256") and m.get("mission"):
            group = m["mission"]
            missions[group] = dict(key=group, name=m["mission_name"], role="challenge", blurb=m["title"])
        tasks.append({**task_brief(path), "id": m["id"], "lane": m["lane"], "group": group, "title": m["title"],
                      "ceiling": m.get("weight_ceiling", "minor"), "pin": m.get("pin", ""),
                      "deliverable": m.get("deliverable", ""), "proposed_by": m.get("proposed_by", "")})

    decisions = decide.decision_records(root)
    counted = {stem for record in decisions.values() for stem in record["reviews_counted"]}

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
        record = decisions.get(stem.lower(), {})
        outcome = record.get("outcome")
        weight = record.get("weight") or m.get("weight", "minor")
        task = m.get("task", "")
        machine = bool(m.get("rerun") and m.get("expected"))
        reviews, context = review_context(root, stem, record, weight)
        if outcome:
            progress = final_progress(record, weight, machine)
        else:
            _, progress = decide.evaluate(weight, machine, reviews)
        listed.append({
            "id": stem, "task": task, "type": m.get("type", ""), "weight": weight, "claim": m.get("claim", ""),
            "status": "accepted" if outcome in ACCEPTED else "rejected" if outcome == "rejected" else "review",
            "operator": handle, "tool": key[0], "model": key[1], "machine_rerun": machine,
            "reviews": progress["operators"], "reviews_needed": 0 if outcome else progress["accept_threshold"],
            "review_context": context, "quorum": progress, "outcome": outcome, "evidence": evidence_record(root, m),
            "dataset_hashes": m.get("dataset_hashes", ""),
            "decision": record.get("decided_on", ""),
            **({"decision_file": record["filename"]} if outcome else {}),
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
        if mm and mm.group(1) in decisions and mm.group(2) != mm.group(1).split("-", 2)[2]:
            o = op(mm.group(2))
            o["reviews"] += 1
            o["points"] += POINTS_REVIEW

    # Attach demonstrations only after the independent panel, scores and totals are final.
    seeds = seed_reviews.load(root)
    for finding in listed:
        if finding["id"] in seeds:
            finding["seed_review"] = seeds[finding["id"]]

    return {
        "generated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "groups": [{k: g[k] for k in ("key", "name", "role", "blurb")} for g in GROUPS] + list(missions.values()),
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
    ap.add_argument("--availability", type=json.loads, help="public task availability snapshot")
    args = ap.parse_args(argv)
    board = build(args.root)
    if args.availability is not None:
        board["availability"] = args.availability
    os.makedirs(os.path.dirname(os.path.join(args.root, args.out)) or ".", exist_ok=True)
    with open(os.path.join(args.root, args.out), "w", encoding="utf-8") as fh:
        json.dump(board, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    print(f"wrote {args.out}: {len(board['tasks'])} tasks, {sum(board['totals'].values())} findings")
    return 0


if __name__ == "__main__":
    sys.exit(main())
