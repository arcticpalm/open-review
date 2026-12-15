#!/usr/bin/env python3
"""Find useful independent reviews from this checkout without printing anyone's verdict."""
import argparse
import json
from pathlib import Path

if __package__:
    from . import build_board, decide
else:
    import build_board
    import decide


def matches_interest(board, task, interest, claim=""):
    key = interest.strip().lower()
    if any(group["key"] == key for group in board.get("groups", [])):
        return task["group"] == key
    text = " ".join([task["group"], task["title"], task["scope"], claim]).lower()
    return bool(key) and all(word in text for word in key.split())


def queue(root, handle, model=None, interest="", *, board=None):
    board = board or build_board.build(root)
    tasks = {task["id"]: task for task in board["tasks"]}
    rows = []
    for finding in board["findings"]:
        fid = finding["id"]
        if finding["status"] != "review" or handle.lower() == finding["operator"].lower():
            continue
        q = finding["quorum"]
        if not q["minimum_more"]:
            continue
        context = finding["review_context"]
        if handle.lower() in context["participants"]:
            continue
        diverse = bool(model and any(decide.family(model) != lab for lab in context["family_gaps"]))
        task = tasks[finding["task"]]
        rows.append({
            "finding": fid, "task": task["id"], "title": task["title"], "claim": finding["claim"],
            "review_question": task["done"], "minimum_more": q["minimum_more"],
            "matches_interest": matches_interest(board, task, interest, finding["claim"]),
            "adds_needed_family": diverse, "file": f"findings/{fid}.md",
            "verify": f"python3 scripts/review.py {fid} --verify-only" if finding["machine_rerun"] else None,
        })
    return sorted(rows, key=lambda r: (not r["matches_interest"], not r["adds_needed_family"], r["minimum_more"], r["finding"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--handle", required=True)
    parser.add_argument("--model", help="prioritize findings that need another model family")
    parser.add_argument("--interest", default="", help="prefer a mission key or topic")
    parser.add_argument("--json", action="store_true", help="return structured data for agents")
    args = parser.parse_args()
    rows = queue(Path(__file__).resolve().parents[1], args.handle, args.model, args.interest)
    if args.json:
        print(json.dumps(rows, indent=2))
        return
    if not rows:
        print("No independent review available for this handle in this checkout.")
    for row in rows:
        print(row["finding"], "·", row["title"])
        if row["adds_needed_family"]:
            print("  Your model adds a needed family.")
        print(" ", row["file"])
        print(" ", row["verify"] or "Reproduce the evidence by hand.")


if __name__ == "__main__":
    main()
