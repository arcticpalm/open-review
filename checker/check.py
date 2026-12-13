#!/usr/bin/env python3
"""The gate. Every pull request must pass.

Usage (from the repository root):
    python3 checker/check.py --files <path> [<path> ...]
    python3 checker/check.py --base origin/main      # files changed vs base

Standard library only. Exit code 0 = pass, 1 = fail.
"""
import argparse
import os
import re
import subprocess
import sys

PROTOCOL_VERSIONS = {"0.1.0", "0.2.0", "0.3.0", "0.3.1", "0.4.0", "0.5.0"}
TYPES = {
    "error", "non-reproduction", "data-conflict", "chance-fit", "survives-test",
    "prior-art", "experiment-proposal", "search-result",
}
WEIGHTS = ["informational", "minor", "major", "critical"]
VERDICTS = {
    "valid", "valid-narrower", "invalid", "not-reproducible", "out-of-scope",
    "duplicate", "cannot-assess",
}
FINDING_KEYS = [
    "task", "baseline", "type", "weight", "claim", "agent_tool", "agent_model",
    "autonomy", "operator_reviewed", "protocol_version",
]
REVIEW_KEYS = [
    "finding", "verdict", "reran", "agent_tool", "agent_model", "autonomy",
    "operator_reviewed", "protocol_version",
]
PROPOSAL_SECTIONS = [
    "Predicted signal", "Noise budget", "Signal-to-noise", "Existing measurements",
    "Kill condition", "Prior art",
]
CHANCE_SECTIONS = ["Free parameters", "Expressions searched", "Targets", "Inputs reused", "Null model"]
MAX_EVIDENCE_BYTES = 256 * 1024
FORBIDDEN_WORDS = re.compile(r"\bdiscover(y|ies|ed)\b", re.I)

# A GitHub handle never contains two hyphens in a row, so "--" separates a finding id from a reviewer.
HANDLE = r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*"
FND_RE = re.compile(r"^findings/(FND-(\d{4})-(" + HANDLE + r"))\.md$")
REV_RE = re.compile(r"^reviews/REV-(FND-\d{4}-" + HANDLE + r")--(" + HANDLE + r")\.md$")
EVI_RE = re.compile(r"^evidence/(FND-\d{4}-[A-Za-z0-9-]+)/.+")
SAFE_PATH_RE = re.compile(r"^evidence/FND-\d{4}-[A-Za-z0-9-]+/[A-Za-z0-9._/-]+$")


def front_matter(text):
    """Parse a flat 'key: value' front matter block. Returns (dict, body)."""
    if not text.startswith("---\n"):
        return None, text
    end = text.find("\n---", 4)
    if end == -1:
        return None, text
    meta = {}
    for line in text[4:end].splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" not in line:
            return None, text
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip()
    return meta, text[end + 4:]


def has_section(body, name):
    return re.search(r"^#{2,3}\s+" + re.escape(name) + r"\b", body, re.M | re.I) is not None


def section_text(body, name):
    m = re.search(r"^#{2,3}\s+" + re.escape(name) + r"\b.*?\n(.*?)(?=^#{2,3}\s|\Z)", body, re.M | re.S | re.I)
    return m.group(1).strip() if m else ""


def common_meta(meta, errors, where):
    if meta.get("autonomy") not in {"automatic", "review-results"}:
        errors.append(f"{where}: autonomy must be automatic or review-results")
    if meta.get("operator_reviewed") not in {"yes", "no"}:
        errors.append(f"{where}: operator_reviewed must be yes or no")
    if meta.get("protocol_version") not in PROTOCOL_VERSIONS:
        errors.append(f"{where}: protocol_version must be one of {sorted(PROTOCOL_VERSIONS)}")
    for key in ("agent_tool", "agent_model"):
        if not meta.get(key) or meta[key].startswith("<"):
            errors.append(f"{where}: {key} is not filled in")


def check_finding(path, root, errors):
    m = FND_RE.match(path)
    text = open(os.path.join(root, path), encoding="utf-8").read()
    meta, body = front_matter(text)
    if meta is None:
        errors.append(f"{path}: missing or malformed front matter")
        return
    for key in FINDING_KEYS:
        if key not in meta or not meta[key]:
            errors.append(f"{path}: missing field '{key}'")
    task = meta.get("task", "")
    if task != f"TASK-{m.group(2)}":
        errors.append(f"{path}: task '{task}' does not match the file name")
    task_file = os.path.join(root, "tasks", f"{task}.md")
    ceiling = None
    if not os.path.isfile(task_file):
        errors.append(f"{path}: {task} does not exist in tasks/")
    else:
        tmeta, _ = front_matter(open(task_file, encoding="utf-8").read())
        ceiling = (tmeta or {}).get("weight_ceiling")
        if meta.get("baseline") != (tmeta or {}).get("baseline"):
            errors.append(f"{path}: baseline does not match the task's baseline")
    if meta.get("type") not in TYPES:
        errors.append(f"{path}: type must be one of {sorted(TYPES)}")
    weight = meta.get("weight")
    if weight not in WEIGHTS:
        errors.append(f"{path}: weight must be one of {WEIGHTS}")
    else:
        if ceiling in WEIGHTS and WEIGHTS.index(weight) > WEIGHTS.index(ceiling):
            errors.append(f"{path}: weight '{weight}' is above the task ceiling '{ceiling}'")
        if weight in {"major", "critical"} and (
            meta.get("autonomy") == "automatic" or meta.get("operator_reviewed") != "yes"
        ):
            errors.append(f"{path}: major and critical findings need autonomy review-results and operator_reviewed yes")
    common_meta(meta, errors, path)
    if len(meta.get("claim", "")) < 20:
        errors.append(f"{path}: claim must be one precise sentence")
    for name in ("Evidence", "How to re-run"):
        if not has_section(body, name) or len(section_text(body, name)) < 20:
            errors.append(f"{path}: section '{name}' is missing or empty")
    if meta.get("type") == "experiment-proposal":
        for name in PROPOSAL_SECTIONS:
            if not has_section(body, name) or len(section_text(body, name)) < 20:
                errors.append(f"{path}: experiment proposal is missing section '{name}'")
        if meta.get("tag") not in {"existing-data", "existing-hardware", "new-build"}:
            errors.append(f"{path}: experiment proposal needs tag: existing-data | existing-hardware | new-build")
    if meta.get("type") == "chance-fit":
        for name in CHANCE_SECTIONS:
            if not has_section(body, name) or not section_text(body, name):
                errors.append(f"{path}: chance-fit finding is missing section '{name}'")
    check_rerun(path, m.group(1), meta, root, errors)
    if FORBIDDEN_WORDS.search(meta.get("claim", "") + "\n" + body):
        errors.append(f"{path}: do not use the word 'discovery'; say 'unverified candidate'")


def check_rerun(path, finding_id, meta, root, errors):
    """Optional machine re-run: a standard-library Python script and its expected output."""
    script, expected = meta.get("rerun"), meta.get("expected")
    if not script and not expected:
        return None
    if not (script and expected):
        errors.append(f"{path}: 'rerun' and 'expected' must be given together")
        return None
    ok = True
    for label, value, ext in (("rerun", script, ".py"), ("expected", expected, ".txt")):
        if not SAFE_PATH_RE.match(value) or ".." in value or not value.startswith(f"evidence/{finding_id}/") or not value.endswith(ext):
            errors.append(f"{path}: {label} must be a {ext} file inside evidence/{finding_id}/, using only letters, digits, '.', '_', '-' and '/'")
            ok = False
        elif not os.path.isfile(os.path.join(root, value)):
            errors.append(f"{path}: {label} file '{value}' is not in the repository")
            ok = False
    return (script, expected) if ok else None


def rerun_spec(files, root="."):
    """(script, expected) for the finding in this pull request, or None."""
    for f in files:
        m = FND_RE.match(f.replace("\\", "/"))
        if m and os.path.isfile(os.path.join(root, f)):
            meta, _ = front_matter(open(os.path.join(root, f), encoding="utf-8").read())
            return check_rerun(f, m.group(1), meta or {}, root, [])
    return None


def normalise(text):
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").split("\n")]
    while lines and not lines[-1]:
        lines.pop()
    return lines


def compare(actual_path, expected_path):
    """Exit status 0 if the two outputs match after trimming trailing whitespace."""
    import difflib
    a = normalise(open(actual_path, encoding="utf-8", errors="replace").read())
    e = normalise(open(expected_path, encoding="utf-8", errors="replace").read())
    if a == e:
        print(f"machine re-run matches the expected output ({len(e)} lines)")
        return 0
    print("MACHINE RE-RUN DOES NOT MATCH the expected output")
    for line in list(difflib.unified_diff(e, a, "expected", "re-run", lineterm=""))[:80]:
        print(line)
    return 1


def check_review(path, root, errors, pr_author):
    m = REV_RE.match(path)
    finding_id, reviewer = m.group(1), m.group(2)
    text = open(os.path.join(root, path), encoding="utf-8").read()
    meta, body = front_matter(text)
    if meta is None:
        errors.append(f"{path}: missing or malformed front matter")
        return
    for key in REVIEW_KEYS:
        if key not in meta or not meta[key]:
            errors.append(f"{path}: missing field '{key}'")
    if meta.get("finding") != finding_id:
        errors.append(f"{path}: finding '{meta.get('finding')}' does not match the file name")
    if not os.path.isfile(os.path.join(root, "findings", f"{finding_id}.md")):
        errors.append(f"{path}: {finding_id} does not exist in findings/")
    author = finding_id.split("-", 2)[2]
    if reviewer.lower() == author.lower():
        errors.append(f"{path}: you cannot review a finding from your own operator")
    if pr_author and pr_author.lower() != reviewer.lower():
        errors.append(f"{path}: file name handle '{reviewer}' is not the pull request author '{pr_author}'")
    verdict = meta.get("verdict")
    if verdict not in VERDICTS:
        errors.append(f"{path}: verdict must be one of {sorted(VERDICTS)}")
    if meta.get("reran") not in {"yes", "ci", "no"}:
        errors.append(f"{path}: reran must be yes, ci or no")
    elif meta["reran"] == "no" and verdict != "cannot-assess":
        errors.append(f"{path}: a verdict without a re-run must be cannot-assess")
    elif meta["reran"] == "ci":
        # "ci" = the reviewer relies on the gate's machine re-run, so the finding must declare one.
        fpath = os.path.join(root, "findings", f"{finding_id}.md")
        fmeta = front_matter(open(fpath, encoding="utf-8").read())[0] if os.path.isfile(fpath) else None
        if not (fmeta and fmeta.get("rerun") and fmeta.get("expected")):
            errors.append(f"{path}: reran: ci is only allowed when the finding declares a machine re-run")
    common_meta(meta, errors, path)
    for name in ("What I re-ran", "Reasoning"):
        if not has_section(body, name) or len(section_text(body, name)) < 20:
            errors.append(f"{path}: section '{name}' is missing or empty")
        elif section_text(body, name).lstrip().startswith("<"):
            errors.append(f"{path}: section '{name}' still holds the template placeholder")


def check(files, root=".", pr_author=None, statuses=None):
    """statuses: {path: git status letter} for everything the pull request touches, deletions included."""
    errors = []
    statuses = {p.replace("\\", "/"): s for p, s in (statuses or {}).items()}
    files = [f.replace("\\", "/") for f in files if os.path.isfile(os.path.join(root, f))]
    findings = [f for f in files if FND_RE.match(f)]
    reviews = [f for f in files if REV_RE.match(f)]
    evidence = [f for f in files if EVI_RE.match(f)]
    contributor = findings or reviews or evidence or any(
        f.startswith(("findings/", "reviews/", "evidence/")) and not f.endswith(("_template.md", "README.md", ".gitkeep"))
        for f in list(files) + list(statuses)
    )
    if not contributor:
        return errors  # maintainer change (tasks, policy, docs): nothing to gate here
    if len(findings) + len(reviews) != 1:
        errors.append("a pull request must contain exactly one finding or exactly one review")
    # A contributor pull request is merged by a bot, so it may only ADD files:
    # no edits, no deletions, no renames, anywhere in the repository.
    for p, s in sorted(statuses.items()):
        if s != "A":
            errors.append(f"{p}: contributor pull requests may only add files (this one has git status {s})")
    for f in files:
        if f in findings or f in reviews or f in evidence:
            continue
        errors.append(f"{f}: contributor pull requests may only add one finding or review plus its evidence")
    for f in findings:
        check_finding(f, root, errors)
        if pr_author and FND_RE.match(f).group(3).lower() != pr_author.lower():
            errors.append(f"{f}: file name handle is not the pull request author '{pr_author}'")
    for f in reviews:
        check_review(f, root, errors, pr_author)
    owner = FND_RE.match(findings[0]).group(1) if findings else None
    for f in evidence:
        full = os.path.join(root, f)
        if os.path.getsize(full) > MAX_EVIDENCE_BYTES:
            errors.append(f"{f}: evidence files must be at most 256 KB")
        try:
            open(full, encoding="utf-8").read()
        except UnicodeDecodeError:
            errors.append(f"{f}: evidence must be text")
        if owner and EVI_RE.match(f).group(1) != owner:
            errors.append(f"{f}: evidence folder does not match the finding {owner}")
        if reviews and not findings:
            errors.append(f"{f}: a review may not add files under evidence/; describe the re-run in the review")
    return errors


def changed_files(base):
    out = subprocess.run(
        ["git", "diff", "--name-only", "--diff-filter=AMR", f"{base}...HEAD"],
        check=True, capture_output=True, text=True,
    ).stdout
    return [line for line in out.splitlines() if line.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--files", nargs="*")
    ap.add_argument("--files-from", help="a text file with one changed path per line")
    ap.add_argument("--status-from", help="output of git diff --name-status --no-renames, one change per line")
    ap.add_argument("--base")
    ap.add_argument("--root", default=".")
    ap.add_argument("--author", default=os.environ.get("PR_AUTHOR"))
    ap.add_argument("--print-rerun", action="store_true", help="print script= and expected= lines for the workflow")
    ap.add_argument("--compare", nargs=2, metavar=("ACTUAL", "EXPECTED"))
    args = ap.parse_args(argv)
    if args.compare:
        return compare(*args.compare)
    if args.files_from:
        with open(args.files_from, encoding="utf-8") as fh:
            files = [line.strip() for line in fh if line.strip()]
    elif args.files is not None:
        files = args.files
    else:
        files = changed_files(args.base or "origin/main")
    if args.print_rerun:
        spec = rerun_spec(files, args.root)
        print(f"script={spec[0] if spec else ''}")
        print(f"expected={spec[1] if spec else ''}")
        return 0
    statuses = {}
    if args.status_from:
        with open(args.status_from, encoding="utf-8") as fh:
            for line in fh:
                parts = line.rstrip("\n").split("\t")
                if len(parts) >= 2:
                    statuses[parts[-1]] = parts[0][:1]
    errors = check(files, args.root, args.author, statuses)
    if errors:
        print("GATE FAILED")
        for e in errors:
            print(" -", e)
        return 1
    print(f"gate passed ({len(files)} file(s) checked)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
