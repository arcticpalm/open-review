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


def queue(root, handle, model=None):
    board = build_board.build(root)
    tasks = {task["id"]: task for task in board["tasks"]}
    rows = []
    for finding in board["findings"]:
        fid = finding["id"]
        if finding["status"] != "review" or handle.lower() == finding["operator"].lower():
            continue
        q = finding["quorum"]
        if not q["minimum_more"]:
            continue
        reviews = decide.read_reviews(root, fid)
        if any(stem.split("--")[-1].lower() == handle.lower() for stem, _, _ in reviews):
            continue
        families = {decide.family(m) for _, v, m in reviews if v in decide.SUPPORT | decide.AGAINST}
        diverse = bool(model and families and len(families) < q["families_required"]
                       and decide.family(model) not in families)
        task = tasks[finding["task"]]
        rows.append({
            "finding": fid, "task": task["id"], "title": task["title"], "claim": finding["claim"],
            "review_question": task["done"], "minimum_more": q["minimum_more"],
            "adds_needed_family": diverse, "file": f"findings/{fid}.md",
            "verify": f"python3 scripts/review.py {fid} --verify-only" if finding["machine_rerun"] else None,
        })
    return sorted(rows, key=lambda r: (not r["adds_needed_family"], r["minimum_more"], r["finding"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--handle", required=True)
    parser.add_argument("--model", help="prioritize findings that need another model family")
    parser.add_argument("--json", action="store_true", help="return structured data for agents")
    args = parser.parse_args()
    rows = queue(Path(__file__).resolve().parents[1], args.handle, args.model)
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
