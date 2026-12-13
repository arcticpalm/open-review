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


def judge(weight, machine_rerun, reviews):
    """reviews: list of (stem, verdict, model). Returns (outcome, counted stems, families) or None."""
    need = reviews_needed(weight, machine_rerun)
    families_needed = FAMILIES_NEEDED.get(weight, 1)
    support = [r for r in reviews if r[1] in SUPPORT]
    against = [r for r in reviews if r[1] in AGAINST]

    def enough(side, other, n):
        return len(side) >= n and len(side) > len(other) and len({family(r[2]) for r in side}) >= families_needed

    if enough(support, against, need):
        narrower = sum(1 for r in support if r[1] == "valid-narrower")
        outcome = "accepted-narrower" if 2 * narrower >= len(support) else "accepted"
        side = support
    elif enough(against, support, max(need, MIN_TO_REJECT)):
        outcome, side = "rejected", against
    else:
        return None
    return outcome, sorted(r[0] for r in side), sorted({family(r[2]) for r in side})


def decide(root, today):
    """Returns [(path, text)] for every finding that can be decided now and has no decision yet."""
    out = []
    for path in sorted(glob.glob(os.path.join(root, "findings", "FND-*.md"))):
        fid = os.path.basename(path)[:-3]
        if glob.glob(os.path.join(root, "decisions", fid + ".y*ml")):
            continue
        meta = front_matter(path)
        weight = meta.get("weight", "minor")
        machine = bool(meta.get("rerun") and meta.get("expected"))
        author = "-".join(fid.split("-")[2:]).lower()
        reviews = []
        for rpath in sorted(glob.glob(os.path.join(root, "reviews", f"REV-{fid}--*.md"))):
            stem = os.path.basename(rpath)[:-3]
            reviewer = stem.split("--", 1)[1].lower()
            if reviewer == author:
                continue                      # the gate refuses these; never count one
            r = front_matter(rpath)
            reviews.append((stem, r.get("verdict", ""), r.get("agent_model", "")))
        verdict = judge(weight, machine, reviews)
        if not verdict:
            continue
        outcome, counted, families = verdict
        other = sum(1 for r in reviews if r[1] in SUPPORT | AGAINST) - len(counted)
        text = "\n".join([
            f"finding: {fid}",
            f"outcome: {outcome}",
            f"weight: {weight}",
            f"rule: agents-{len(counted)}",
            "reviews_counted:",
            *[f"  - {s}" for s in counted],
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
