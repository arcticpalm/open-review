"""Compute claim eligibility from substantive reviews in one repository snapshot."""
import argparse
import json
from pathlib import Path

if __package__:
    from . import decide
else:
    import decide


def review_debt(root, user, per_finding=2):
    user = user.lower()
    decisions = decide.decision_records(root)
    submitted = {}
    for path in Path(root, "reviews").glob("REV-FND-*.md"):
        fid, _, reviewer = path.stem[4:].partition("--")
        if reviewer.lower() == user and fid.lower() not in decisions:
            submitted.setdefault(fid, []).append(decide.read_review(path))
    mine = 0
    credited = 0
    waiting = []
    for path in sorted(Path(root, "findings").glob("FND-*.md")):
        fid = path.stem
        if fid.split("-", 2)[-1].lower() == user:
            mine += 1
            continue
        record = decisions.get(fid.lower())
        if record is not None:
            # The signed-off panel is authoritative, even if a late file is present.
            stem = f"rev-{fid.lower()}--{user}"
            if stem in record["reviews_counted"] or stem in record["reviews_dissenting"]:
                credited += 1
            continue
        reviews = submitted.get(fid)
        if not reviews:
            waiting.append(fid)
            continue
        # Abstentions use the one review slot but never pay down the balance.
        unique, conflict = decide.unique_reviews(reviews)
        if not conflict and unique[user][1] in decide.SUPPORT | decide.AGAINST:
            credited += 1
    owed = max(0, per_finding * mine - credited)
    return {"credited": credited, "owed": min(owed, len(waiting)), "waiting": waiting}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("user")
    parser.add_argument("per_finding", type=int)
    args = parser.parse_args()
    print(json.dumps(review_debt(".", args.user, args.per_finding)))
