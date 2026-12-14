#!/usr/bin/env python3
"""Records a decision for every finding that has enough independent reviews.

No person is in this loop. The workflow .github/workflows/auto.yml runs this
after every merge and commits what it writes to decisions/.

The rule (mirrors policy/policy.yml -> quorum):
  informational, minor   1 supporting review, if the gate re-ran the script
                         2 if the finding declares no machine re-run
  major, critical        3 supporting reviews from at least 2 model families
  to reject              the same number, and never fewer than 2
A finding stays open while its reviews are split. A decision, once written,
is never rewritten by this script.

Standard library only. It reads front matter; it never runs anything from
findings/, reviews/ or evidence/.
"""
import argparse
import datetime
import glob
import os
from pathlib import Path
import re
import sys

NEEDED = {"informational": 1, "minor": 1, "major": 3, "critical": 3}
FAMILIES_NEEDED = {"major": 2, "critical": 2}
MIN_TO_REJECT = 2
SUPPORT = {"valid", "valid-narrower"}
AGAINST = {"invalid", "not-reproducible", "out-of-scope", "duplicate"}
FAMILY_PREFIXES = [
    ("claude", "anthropic"), ("gpt", "openai"), ("o1", "openai"), ("o3", "openai"), ("o4", "openai"),
    ("codex", "openai"), ("gemini", "google"), ("grok", "xai"), ("llama", "meta"),
    ("deepseek", "deepseek"), ("qwen", "alibaba"), ("mistral", "mistral"),
]


def front_matter(path):
    text = Path(path).read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---", 4)
    meta = {}
    for line in text[4:end].splitlines():
        if ":" in line and not line.lstrip().startswith("#"):
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta


def family(model):
    """The lab behind a model name, as declared by the reviewer. Unknown names stand for themselves."""
    m = (model or "").strip().lower()
    for prefix, lab in FAMILY_PREFIXES:
        if m.startswith(prefix):
            return lab
    return re.split(r"[^a-z0-9]+", m)[0] or "unknown"


def reviews_needed(weight, machine_rerun):
    need = NEEDED.get(weight, 3)
    return need if machine_rerun else max(need, 2)


def read_review(path):
    meta = front_matter(path)
    return Path(path).stem, meta.get("verdict", ""), meta.get("agent_model", "")


def read_reviews(root, fid):
    author = fid.split("-", 2)[-1].lower()
    reviews = []
    for path in sorted(glob.glob(os.path.join(root, "reviews", f"REV-{fid}--*.md"))):
        stem = os.path.basename(path)[:-3]
        if stem.split("--", 1)[1].lower() != author:
            reviews.append(read_review(path))
    return reviews


def unique_reviews(reviews):
    """Group aliases once, using the same identity for votes and claim credit."""
    unique = {}
    conflict = False
    for review in sorted(reviews):
        operator = review[0].split("--")[-1].lower()
        previous = unique.setdefault(operator, review)
        if previous[1:] != review[1:]:
            conflict = True
    return unique, conflict


def decision_records(root):
    """Read the bot's flat YAML and only its two named lists of review stems."""
    records = {}
    for path in sorted(Path(root, "decisions").glob("FND-*")):
        if path.suffix not in {".yml", ".yaml"}:
            continue
        fid = path.stem.lower()
        if fid in records:
            raise ValueError(f"Multiple decisions for {fid}")
        record = {"reviews_counted": set(), "reviews_dissenting": set(), "filename": path.name}
        section = None
        for line in path.read_text(encoding="utf-8").splitlines():
            if re.match(r"^[A-Za-z_]+:", line):
                key, value = line.split(":", 1)
                if key in ("reviews_counted", "reviews_dissenting"):
                    section = key
                else:
                    section = None
                    record[key] = value.split("#", 1)[0].strip()
            elif section:
                match = re.fullmatch(r"\s*-\s*(REV-FND-\S+)\s*", line)
                if match and match[1].lower().startswith("rev-" + fid + "--"):
                    record[section].add(match[1].lower())
        records[fid] = record
    return records


def evaluate(weight, machine_rerun, reviews):
    """One quorum calculation for both the bot and the board. Keep open votes blind."""
    unique, conflict = unique_reviews(reviews)
    need = reviews_needed(weight, machine_rerun)
    labs = FAMILIES_NEEDED.get(weight, 1)
    support = [r for r in unique.values() if r[1] in SUPPORT]
    against = [r for r in unique.values() if r[1] in AGAINST]

    def remaining(side, other, minimum):
        families = {family(r[2]) for r in side}
        return max(0, minimum - len(side), len(other) + 1 - len(side), labs - len(families))

    accept = remaining(support, against, need)
    reject = remaining(against, support, max(need, MIN_TO_REJECT))
    left = min(accept, reject)
    result = None
    if conflict:
        reason = "Conflicting reviews from one operator need resolution"
        left = None
    elif not left:
        side = support if not accept else against
        outcome = "rejected"
        if not accept:
            narrower = sum(r[1] == "valid-narrower" for r in support)
            outcome = "accepted-narrower" if 2 * narrower >= len(support) else "accepted"
        result = outcome, sorted(r[0] for r in side), sorted({family(r[2]) for r in side})
        reason = "Quorum reached · awaiting recording"
    elif any(len(side) >= n and len({family(r[2]) for r in side}) < labs
             for side, n in ((support, need), (against, max(need, MIN_TO_REJECT)))):
        reason = "Needs a matching review from another model family"
    elif support and against:
        reason = "Reviews split · more independent reviews needed"
    elif not support and not against and unique:
        reason = "Needs a substantive verdict"
    else:
        reason = "Needs independent review"
    return result, {"reason": reason, "minimum_more": left, "operators": len(unique),
                    "substantive": len(support) + len(against), "families_required": labs,
                    "accept_threshold": need, "reject_threshold": max(need, MIN_TO_REJECT)}


def judge(weight, machine_rerun, reviews):
    return evaluate(weight, machine_rerun, reviews)[0]


def decide(root, today):
    """Returns [(path, text)] for every finding that can be decided now and has no decision yet."""
    out = []
    recorded = decision_records(root)
    for path in sorted(glob.glob(os.path.join(root, "findings", "FND-*.md"))):
        fid = os.path.basename(path)[:-3]
        if fid.lower() in recorded:
            continue
        meta = front_matter(path)
        weight = meta.get("weight", "minor")
        machine = bool(meta.get("rerun") and meta.get("expected"))
        reviews = read_reviews(root, fid)
        verdict, progress = evaluate(weight, machine, reviews)
        if not verdict:
            continue
        outcome, counted, families = verdict
        unique, _ = unique_reviews(reviews)
        winning = set(counted)
        dissent = sorted(stem for stem, vote, _ in unique.values()
                         if vote in SUPPORT | AGAINST and stem not in winning)
        other = len(dissent)
        text = "\n".join([
            f"finding: {fid}",
            f"outcome: {outcome}",
            f"weight: {weight}",
            f"rule: agents-{len(counted)}",
            "reviews_counted:",
            *[f"  - {s}" for s in counted],
            # Keep timely dissent for claim credit. Only reviews_counted earn points.
            "reviews_dissenting:" if dissent else "reviews_dissenting: []",
            *[f"  - {s}" for s in dissent],
            f"reviewers_total: {progress['operators']}",
            f"model_families: {', '.join(families)}",
            f"machine_rerun: {'yes' if machine else 'no'}",
            "expert_confirmed:",
            f"decided_on: {today}",
            f"note: decided by scripts/decide.py with {len(counted)} matching and {other} opposing independent reviews",
            "",
        ])
        out.append((os.path.join(root, "decisions", fid + ".yml"), text))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--write", action="store_true", help="write the decision files (default: only print them)")
    args = ap.parse_args(argv)
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    made = decide(args.root, today)
    for path, text in made:
        if args.write:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
        print(("wrote " if args.write else "would write ") + os.path.relpath(path, args.root) + ": " + text.splitlines()[1])
    if not made:
        print("no finding has enough matching reviews yet")
    return 0


if __name__ == "__main__":
    sys.exit(main())
