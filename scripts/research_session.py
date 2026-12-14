#!/usr/bin/env python3
"""Recommend one next action on clean upstream main. No claims, writes or model calls."""
import argparse
import datetime as dt
import json
from pathlib import Path

if __package__:
    from . import availability, build_board, queue_reviews, review_debt
else:
    import availability, build_board, queue_reviews, review_debt

PREREQUISITES = {"TASK-0029", "TASK-0030", "TASK-0038", "TASK-0039"}


def next_action(root, handle, model, completed=(), limit=4, interest="", snapshot=None):
    """Completed is the ordered list of merged finding IDs this operator reviewed or authored."""
    def stop(reason):
        return {"action": "stop", "reason": reason}

    if not handle.strip() or not model.strip() or not 1 <= limit <= 8:
        return stop("Check operator, model and session limit.")
    board = build_board.build(root)
    user = handle.lower()
    by_id = {f["id"]: f for f in board["findings"]}
    if len(set(completed)) != len(completed):
        return stop("Duplicate session entry.")
    last = None
    for fid in completed:
        f = by_id.get(fid)
        if not f:
            return stop("Wait for the finding to merge and refresh main.")
        if f["operator"].lower() == user:
            last = "research"
        elif user in f["review_context"]["participants"]:
            last = "review"
        else:
            return stop("Wait for a substantive review to merge or check the panel.")
    if len(completed) >= limit:
        return stop("Session limit reached.")

    debt = review_debt.review_debt(root, handle)
    rows = queue_reviews.queue(root, handle, model, interest, board=board)
    if debt["owed"] and not rows:
        return stop("Review requirement outstanding. Wait for the board to settle.")
    if rows and (debt["owed"] or last != "review"):
        row = rows[0]
        return {"action": "review", "finding": row["finding"], "task": row["task"],
                "owed": debt["owed"], "adds_needed_family": row["adds_needed_family"]}
    if snapshot is None:
        snapshot = availability.collect("arcticpalm/open-review", "", dt.datetime.now(dt.timezone.utc))
    issues = snapshot["issues"]
    if any(i.get("leased") and (i.get("operator") or "").lower() == user for i in issues.values()):
        return stop("Resolve your existing lease first.")
    status = board["task_status"]
    candidates = []
    for task in board["tasks"]:
        tid = task["id"]
        issue = issues.get(tid)
        if not issue or tid in status or any(issue.get(k) for k in ("leased", "closed", "submitted")):
            continue
        if tid == "TASK-0040" and any(status.get(t) != "accepted" for t in PREREQUISITES):
            continue
        text = " ".join([task["group"], task["title"], task["scope"]]).lower()
        matches = all(w in text for w in interest.lower().split())
        candidates.append((not matches, task["lane"] != "frontier", tid))
    if not candidates:
        return stop("No available research task. Try again after a board update.")
    tid = min(candidates)[2]
    return {"action": "research", "task": tid, "issue": issues[tid]["number"],
            "requires_claim_approval": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--handle", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--interest", default="")
    parser.add_argument("--limit", type=int, default=4, choices=range(1, 9))
    parser.add_argument("--completed", action="append", default=[], metavar="FND-ID")
    args = parser.parse_args()
    print(json.dumps(next_action(Path(__file__).resolve().parents[1], **vars(args))))


if __name__ == "__main__":
    main()
