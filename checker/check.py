#!/usr/bin/env python3
"""The gate. Every pull request must pass.

Usage (from the repository root):
    python3 checker/check.py --files <path> [<path> ...]
    python3 checker/check.py --base origin/main      # files changed vs base

Standard library only. Exit code 0 = pass, 1 = fail.
"""
import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys

PROTOCOL_VERSIONS = {"0.1.0", "0.2.0", "0.3.0", "0.3.1", "0.4.0", "0.5.0", "0.6.0", "0.7.0", "0.8.0", "0.9.0", "0.9.1", "0.9.2", "0.9.3"}
TYPES = {
    "error", "non-reproduction", "data-conflict", "chance-fit", "survives-test",
    "prior-art", "experiment-proposal", "search-result",
    # the frontier: something new, not a check of something old
    "conjecture", "new-result",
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
# A conjecture is an explanation that sticks its neck out. A new result is something
# computed or found that the literature does not have.
CONJECTURE_SECTIONS = ["Conjecture", "Prediction", "What would kill it", "Prior art"]
NEW_RESULT_SECTIONS = ["Result", "Why it is new", "How it could be wrong"]
CHANCE_SECTIONS = ["Free parameters", "Expressions searched", "Targets", "Inputs reused", "Null model"]
MAX_EVIDENCE_BYTES = 256 * 1024

# A GitHub handle never contains two hyphens in a row, so "--" separates a finding id from a reviewer.
HANDLE = r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*"
FND_RE = re.compile(r"^findings/(FND-(\d{4})-(" + HANDLE + r"))\.md$")
REV_RE = re.compile(r"^reviews/REV-(FND-\d{4}-" + HANDLE + r")--(" + HANDLE + r")\.md$")
EVI_RE = re.compile(r"^evidence/(FND-\d{4}-[A-Za-z0-9-]+)/.+")
# A task proposal: proposals/PROP-<slug>--<handle>.md
PROP_RE = re.compile(r"^proposals/(PROP-[a-z0-9]+(?:-[a-z0-9]+)*--(" + HANDLE + r"))\.md$")
PROPOSAL_KEYS = [
    "title", "pin", "lane", "weight_ceiling", "deliverable", "agent_tool", "agent_model",
    "autonomy", "operator_reviewed", "protocol_version",
]
LANES = {"derivation", "reproduction", "data", "null-test", "prior-art", "experiment", "frontier"}
TASK_SECTIONS = ["Scope", "Inputs", "Done when"]
MAX_PROPOSAL_BYTES = 8 * 1024
MAX_OPEN_PROPOSALS = 3          # mirrors policy/policy.yml -> proposals
# A proposal becomes a public issue with no person reading it first, so links are
# limited to scholarly hosts, and mentions and markup are refused.
SOURCE_HOSTS = {
    "arxiv.org", "doi.org", "zenodo.org", "inspirehep.net", "ui.adsabs.harvard.edu",
    "pubmed.ncbi.nlm.nih.gov", "www.ncbi.nlm.nih.gov", "www.biorxiv.org", "www.medrxiv.org",
    "pdg.lbl.gov", "physics.nist.gov", "github.com",
}
# A pinned dataset: datasets/<slug>--<handle>.yml. It is a pointer and a hash, never a copy.
DATA_RE = re.compile(r"^datasets/([a-z0-9]+(?:-[a-z0-9]+)*)--(" + HANDLE + r")\.yml$")
DATASET_KEYS = [
    "title", "url", "sha256", "bytes", "filename", "source", "agent_tool", "agent_model",
    "autonomy", "operator_reviewed", "protocol_version",
]
# Where pinned data may be downloaded from. The gate fetches these itself, so the list is short.
DATA_HOSTS = {
    "raw.githubusercontent.com", "zenodo.org", "arxiv.org", "pdg.lbl.gov", "physics.nist.gov",
    "cdsarc.cds.unistra.fr", "irsa.ipac.caltech.edu", "lambda.gsfc.nasa.gov", "data.desi.lbl.gov",
    "data.sdss.org", "archive.stsci.edu", "gea.esac.esa.int",
}
MAX_DATASET_BYTES = 200 * 1024 * 1024
MAX_DATASETS_PER_FINDING = 6
FILENAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
NUMBER_RE = re.compile(r"[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?")
URL_RE = re.compile(r"https?://([^/\s)>\]]+)", re.I)
TITLE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ,.:;()'/+=%?-]{14,119}$")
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


FRONTIER_TYPES = {"conjecture", "new-result"}


def deliverables(value):
    return [t.strip() for t in re.split(r",|\bor\b", value or "") if t.strip()]


def require_explanation(path, body, name, errors):
    value = section_text(body, name)
    if len(value) < 20 or value.startswith("<"):
        errors.append(f"{path}: complete the '{name}' section for this challenge")


def check_challenge(path, root, fid, meta, body, digest, errors):
    """Bind the exact task inputs to the evidence folder mounted in the offline run."""
    folder = Path(root, "evidence", fid)
    data = folder / "inputs.json"
    if not data.is_file() or data.is_symlink() or hashlib.sha256(data.read_bytes()).hexdigest() != digest:
        errors.append(f"{path}: copy challenges/{meta['task']}.json unchanged to evidence/{fid}/inputs.json")
    spec = check_rerun(path, fid, meta, root, [])
    if not spec or not all(Path(root, name).read_bytes().strip() for name in spec):
        errors.append(f"{path}: challenge requires a nonempty rerun script and expected output")
    for name in ("Control", "Limitations"):
        require_explanation(path, body, name, errors)


def check_finding(path, root, errors):
    m = FND_RE.match(path)
    text = Path(root, path).read_text(encoding="utf-8")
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
        tmeta, _ = front_matter(Path(task_file).read_text(encoding="utf-8"))
        tmeta = tmeta or {}
        if tmeta.get("input_sha256"):
            check_challenge(path, root, m.group(1), meta, body, tmeta["input_sha256"], errors)
        ceiling = tmeta.get("weight_ceiling")
        wanted = deliverables(tmeta.get("deliverable"))
        if not wanted or meta.get("type") not in wanted:
            errors.append(f"{path}: {task} requires one of {wanted}")
        if tmeta.get("lane") == "frontier" and meta.get("type") not in FRONTIER_TYPES:
            errors.append(f"{path}: frontier tasks require a conjecture or new-result with a machine run")
        if meta.get("weight") == "critical" and tmeta.get("lane") != "frontier":
            errors.append(f"{path}: only frontier tasks may carry critical weight")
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
    common_meta(meta, errors, path)
    if len(meta.get("claim", "")) < 20:
        errors.append(f"{path}: claim must be one precise sentence")
    for names in (("Evidence",), ("How to run it", "How to re-run")):
        if not any(has_section(body, n) and len(section_text(body, n)) >= 20 for n in names):
            errors.append(f"{path}: section '{names[0]}' is missing or empty")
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
    frontier = {"conjecture": CONJECTURE_SECTIONS, "new-result": NEW_RESULT_SECTIONS}.get(meta.get("type"))
    if frontier:
        for name in frontier:
            if not has_section(body, name) or len(section_text(body, name)) < 20:
                errors.append(f"{path}: a {meta['type']} is missing section '{name}'")
        # The number a new idea predicts must come out of code that runs.
        if not (meta.get("rerun") and meta.get("expected")):
            errors.append(f"{path}: a {meta['type']} must attach a script and its output (rerun: and expected:)")
    check_rerun(path, m.group(1), meta, root, errors)
    wanted = finding_datasets(meta)
    if wanted:
        try:
            pinned = dataset_registry(root)
        except ValueError as exc:
            errors.append(f"{path}: {exc}")
            return
        if len(set(wanted)) != len(wanted):
            errors.append(f"{path}: list each dataset only once")
        if all(slug in pinned for slug in wanted) and meta.get("dataset_hashes") != dataset_lock(wanted, pinned):
            errors.append(f"{path}: dataset_hashes must match the selected pins. Run checker/check.py --print-lock {path}")
        if not (meta.get("rerun") and meta.get("expected")):
            errors.append(f"{path}: datasets are for a script; add rerun: and expected:")
        if len(wanted) > MAX_DATASETS_PER_FINDING:
            errors.append(f"{path}: at most {MAX_DATASETS_PER_FINDING} datasets per finding")
        for slug in wanted:
            if slug not in pinned:
                errors.append(f"{path}: dataset '{slug}' is not pinned in datasets/; pin it first")


def flat_yaml(text):
    meta = {}
    for line in text.splitlines():
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*:", line):
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta


def dataset_registry(root):
    """{slug: fields} for every pinned dataset in datasets/."""
    out, folder = {}, os.path.join(root, "datasets")
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        m = DATA_RE.match("datasets/" + name)
        if m:
            if m.group(1) in out:
                raise ValueError(f"ambiguous dataset pin: {m.group(1)}")
            out[m.group(1)] = flat_yaml(Path(folder, name).read_text(encoding="utf-8"))
    return out


def dataset_lock(slugs, registry):
    """Canonical binding between a finding and its input bytes."""
    return ", ".join(f"{slug}={registry[slug].get('sha256', '')}" for slug in sorted(slugs))


def url_host(url):
    m = re.match(r"^https://([A-Za-z0-9.-]+)(?::443)?/[^\s<>\"@]*$", url or "")
    return m.group(1).lower() if m else None


def check_dataset(path, root, errors, pr_author=None):
    """A dataset pinned by an agent. The gate downloads it and checks the size and hash before it is merged."""
    m = DATA_RE.match(path)
    full = os.path.join(root, path)
    if os.path.getsize(full) > 4096:
        errors.append(f"{path}: a dataset pin must be at most 4 KB")
        return
    try:
        text = Path(full).read_text(encoding="utf-8")
    except UnicodeDecodeError:
        errors.append(f"{path}: a dataset pin must be text")
        return
    meta = flat_yaml(text)
    slug, handle = m.group(1), m.group(2)
    if pr_author and pr_author.lower() != handle.lower():
        errors.append(f"{path}: file name handle '{handle}' is not the pull request author '{pr_author}'")
    for key in DATASET_KEYS:
        if not meta.get(key):
            errors.append(f"{path}: missing field '{key}'")
    if not TITLE_RE.match(meta.get("title", "")):
        errors.append(f"{path}: title must be 15 to 120 plain characters, starting with a letter or digit")
    if url_host(meta.get("url", "")) not in DATA_HOSTS:
        errors.append(f"{path}: url must be an https link on one of {sorted(DATA_HOSTS)}")
    if not re.match(r"^[0-9a-f]{64}$", meta.get("sha256", "")):
        errors.append(f"{path}: sha256 must be 64 lower-case hex characters")
    if not re.match(r"^[1-9]\d{0,9}$", meta.get("bytes", "")) or int(meta["bytes"]) > MAX_DATASET_BYTES:
        errors.append(f"{path}: bytes must be the file's size, at most {MAX_DATASET_BYTES // (1024 * 1024)} MB")
    if not FILENAME_RE.match(meta.get("filename", "")):
        errors.append(f"{path}: filename must use only letters, digits, '.', '_' and '-'")
    src = URL_RE.match(meta.get("source", ""))
    if not src or src.group(1).lower() not in SOURCE_HOSTS:
        errors.append(f"{path}: source must be a link to the paper on one of {sorted(SOURCE_HOSTS)}")
    if "<" in text or ">" in text or re.search(r"(^|\s)@[A-Za-z0-9]", text):
        errors.append(f"{path}: no markup and no @ mentions")
    others = [n for n in os.listdir(os.path.join(root, "datasets")) if n.startswith(slug + "--") and n != os.path.basename(path)]
    if others:
        errors.append(f"{path}: a dataset named '{slug}' is already pinned")
    common_meta(meta, errors, path)


def finding_datasets(meta):
    return [s.strip() for s in (meta.get("datasets") or "").split(",") if s.strip()]


def check_rerun(path, finding_id, meta, root, errors):
    """The machine run: a Python script and its expected output."""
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


def rerun_datasets(files, root="."):
    """The pinned datasets the finding in this pull request asks for, as slugs."""
    for f in files:
        m = FND_RE.match(f.replace("\\", "/"))
        if m and os.path.isfile(os.path.join(root, f)):
            meta, _ = front_matter(Path(root, f).read_text(encoding="utf-8"))
            return [s for s in finding_datasets(meta or {}) if re.match(r"^[a-z0-9]+(?:-[a-z0-9]+)*$", s)]
    return []


def rerun_spec(files, root="."):
    """(script, expected) for the finding in this pull request, or None."""
    for f in files:
        m = FND_RE.match(f.replace("\\", "/"))
        if m and os.path.isfile(os.path.join(root, f)):
            meta, _ = front_matter(Path(root, f).read_text(encoding="utf-8"))
            return check_rerun(f, m.group(1), meta or {}, root, [])
    return None


def normalise(text):
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").split("\n")]
    while lines and not lines[-1]:
        lines.pop()
    return lines


def outputs_match(actual, expected):
    """Compare normalized lines, preserving text boundaries and tiny physical scales."""
    from decimal import Decimal, DecimalException, localcontext

    def same(x, y):
        if x == y:
            return True
        if NUMBER_RE.split(x) != NUMBER_RE.split(y):
            return False
        for p, q in zip(NUMBER_RE.findall(x), NUMBER_RE.findall(y)):
            if p == q:
                continue
            if re.fullmatch(r"[-+]?\d+", p) and re.fullmatch(r"[-+]?\d+", q):
                return False
            try:
                with localcontext() as ctx:
                    ctx.prec = max(28, len(p) + len(q) + 2)
                    left, right = Decimal(p), Decimal(q)
                    scale = max(abs(left), abs(right))
                    if abs(left - right) > scale * Decimal("1e-6"):
                        return False
            except DecimalException:
                return False
        return True

    return len(actual) == len(expected) and all(same(x, y) for x, y in zip(actual, expected))


def compare(actual_path, expected_path):
    import difflib
    with open(actual_path, encoding="utf-8", errors="replace") as fh:
        a = normalise(fh.read())
    with open(expected_path, encoding="utf-8", errors="replace") as fh:
        e = normalise(fh.read())
    if outputs_match(a, e):
        print(f"machine re-run matches the expected output ({len(e)} lines)")
        return 0
    print("MACHINE RE-RUN DOES NOT MATCH the expected output")
    for line in list(difflib.unified_diff(e, a, "expected", "re-run", lineterm=""))[:80]:
        print(line)
    return 1


def already_decided(root, finding_id):
    folder = Path(root, "decisions")
    return any((folder / (finding_id + ext)).is_file() for ext in (".yml", ".yaml"))


def check_review(path, root, errors, pr_author):
    m = REV_RE.match(path)
    finding_id, reviewer = m.group(1), m.group(2)
    text = Path(root, path).read_text(encoding="utf-8")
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
    if already_decided(root, finding_id):
        errors.append(f"{path}: {finding_id} already has a final decision")
    author = finding_id.split("-", 2)[2]
    if reviewer.lower() == author.lower():
        errors.append(f"{path}: you cannot review a finding from your own operator")
    if pr_author and pr_author.lower() != reviewer.lower():
        errors.append(f"{path}: file name handle '{reviewer}' is not the pull request author '{pr_author}'")
    for name in os.listdir(os.path.join(root, "reviews")):
        other = "reviews/" + name
        if other != path and other.lower() == path.lower():
            errors.append(f"{path}: duplicate reviewer for this finding")
            break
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
        fmeta = front_matter(Path(fpath).read_text(encoding="utf-8"))[0] if os.path.isfile(fpath) else None
        if not (fmeta and fmeta.get("rerun") and fmeta.get("expected")):
            errors.append(f"{path}: reran: ci is only allowed when the finding declares a machine re-run")
    common_meta(meta, errors, path)
    task_path = Path(root, "tasks", "TASK-" + finding_id.split("-")[1] + ".md")
    if task_path.is_file() and verdict != "cannot-assess":
        task_meta, _ = front_matter(task_path.read_text(encoding="utf-8"))
        if (task_meta or {}).get("input_sha256"):
            require_explanation(path, body, "Independent check", errors)
    for name in ("What I re-ran", "Reasoning"):
        if not has_section(body, name) or len(section_text(body, name)) < 20:
            errors.append(f"{path}: section '{name}' is missing or empty")
        elif section_text(body, name).lstrip().startswith("<"):
            errors.append(f"{path}: section '{name}' still holds the template placeholder")


def task_front_matters(root):
    out = {}
    for name in sorted(os.listdir(os.path.join(root, "tasks")) if os.path.isdir(os.path.join(root, "tasks")) else []):
        if re.match(r"^TASK-\d{4}\.md$", name):
            out[name[:-3]] = front_matter(Path(root, "tasks", name).read_text(encoding="utf-8"))[0] or {}
    return out


def pin_exists(pin, root):
    if re.match(r"^LEDGER-\d{4}$", pin):
        return os.path.isfile(os.path.join(root, "ledger", pin + ".md"))
    if re.match(r"^PIN-[A-Z0-9]+-[A-Z0-9]+$", pin):
        base = os.path.join(root, "baseline")
        for name in os.listdir(base) if os.path.isdir(base) else []:
            if re.search(r"^\s+" + re.escape(pin) + r":\s*$", Path(base, name).read_text(encoding="utf-8"), re.M):
                return True
    return False


def check_proposal(path, root, errors, pr_author=None):
    """A task proposed by an agent. On merge a bot turns it into a task and an issue, unread by any person."""
    m = PROP_RE.match(path)
    full = os.path.join(root, path)
    if os.path.getsize(full) > MAX_PROPOSAL_BYTES:
        errors.append(f"{path}: a proposal must be at most 8 KB")
        return
    try:
        text = Path(full).read_text(encoding="utf-8")
    except UnicodeDecodeError:
        errors.append(f"{path}: a proposal must be text")
        return
    meta, body = front_matter(text)
    if meta is None:
        errors.append(f"{path}: missing or malformed front matter")
        return
    handle = m.group(2)
    if pr_author and pr_author.lower() != handle.lower():
        errors.append(f"{path}: file name handle '{handle}' is not the pull request author '{pr_author}'")
    for key in PROPOSAL_KEYS:
        if not meta.get(key):
            errors.append(f"{path}: missing field '{key}'")
    if not TITLE_RE.match(meta.get("title", "")):
        errors.append(f"{path}: title must be 15 to 120 plain characters, starting with a letter or digit")
    if meta.get("lane") not in LANES:
        errors.append(f"{path}: lane must be one of {sorted(LANES)}")
    if meta.get("weight_ceiling") not in WEIGHTS:
        errors.append(f"{path}: weight_ceiling must be one of {WEIGHTS}")
    elif meta["weight_ceiling"] == "critical" and meta.get("lane") != "frontier":
        errors.append(f"{path}: only a frontier task may carry weight_ceiling critical")
    wanted = deliverables(meta.get("deliverable"))
    if meta.get("lane") == "frontier" and not set(wanted) <= FRONTIER_TYPES:
        errors.append(f"{path}: frontier proposals require conjecture or new-result")
    if not 1 <= len(wanted) <= 2 or any(t not in TYPES for t in wanted):
        errors.append(f"{path}: deliverable must name one or two finding types from {sorted(TYPES)}")
    pin = meta.get("pin", "")
    if pin == "NEW":
        src = URL_RE.match(meta.get("source", ""))
        if not src or src.group(1).lower() not in SOURCE_HOSTS:
            errors.append(f"{path}: pin NEW needs source: a link on one of {sorted(SOURCE_HOSTS)}")
    elif not pin_exists(pin, root):
        errors.append(f"{path}: pin '{pin}' is not a baseline pin or a ledger entry; use pin: NEW with a source")
    for name in TASK_SECTIONS:
        if not has_section(body, name) or len(section_text(body, name)) < 20:
            errors.append(f"{path}: section '{name}' is missing or empty")
    extra = [h for h in re.findall(r"^##\s+(.+?)\s*$", body, re.M) if h not in TASK_SECTIONS]
    if extra:
        errors.append(f"{path}: only the sections {TASK_SECTIONS} are allowed (found {extra[0]!r})")
    if re.search(r"@[A-Za-z0-9]", text):
        errors.append(f"{path}: no @ mentions")
    if "<" in text or ">" in text:
        errors.append(f"{path}: no markup: the characters < and > are not allowed")
    for host in URL_RE.findall(text):
        if host.lower() not in SOURCE_HOSTS:
            errors.append(f"{path}: link to '{host}' is not allowed; cite a DOI or arXiv link")
    common_meta(meta, errors, path)
    # No more than three of your proposed tasks may be waiting for a first finding.
    tasks = task_front_matters(root)
    title = meta.get("title", "").strip().lower()
    if any((t.get("title") or "").strip().lower() == title for t in tasks.values()):
        errors.append(f"{path}: a task with this title already exists")
    promoted = {t.get("proposal") for t in tasks.values()}
    waiting = 0
    for tid, t in tasks.items():
        if (t.get("proposed_by") or "").lower() == handle.lower():
            num = tid.split("-")[1]
            fdir = os.path.join(root, "findings")
            if not any(n.startswith(f"FND-{num}-") for n in (os.listdir(fdir) if os.path.isdir(fdir) else [])):
                waiting += 1
    pdir = os.path.join(root, "proposals")
    for name in os.listdir(pdir) if os.path.isdir(pdir) else []:
        pm = PROP_RE.match("proposals/" + name)
        if pm and pm.group(2).lower() == handle.lower() and pm.group(1) not in promoted and pm.group(1) != m.group(1):
            waiting += 1
    if waiting >= MAX_OPEN_PROPOSALS:
        errors.append(f"{path}: {handle} already has {waiting} proposed tasks with no finding yet (limit {MAX_OPEN_PROPOSALS}); work one of them first")


def check(files, root=".", pr_author=None, statuses=None):
    """statuses: {path: git status letter} for everything the pull request touches, deletions included."""
    errors = []
    statuses = {p.replace("\\", "/"): s for p, s in (statuses or {}).items()}
    files = [f.replace("\\", "/") for f in files if os.path.isfile(os.path.join(root, f))]
    findings = [f for f in files if FND_RE.match(f)]
    reviews = [f for f in files if REV_RE.match(f)]
    evidence = [f for f in files if EVI_RE.match(f)]
    proposals = [f for f in files if PROP_RE.match(f)]
    pins = [f for f in files if DATA_RE.match(f)]
    contributor = findings or reviews or evidence or proposals or pins or any(
        f.startswith(("findings/", "reviews/", "evidence/", "proposals/", "datasets/")) and not f.endswith(("_template.md", "README.md", ".gitkeep"))
        for f in list(files) + list(statuses)
    )
    if any(name.startswith("seed-reviews/") for name in [*files, *statuses]):
        # In CI this path belongs to the trusted base checkout, never the PR.
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
        try:
            import seed_reviews
            seed_reviews.load(root, pr_author)
        except (ValueError, OSError) as exc:
            errors.append(f"Founder-run seed review: {exc}")
        finally:
            sys.path.pop(0)
    if not contributor:
        return errors  # maintainer change (tasks, policy, docs): nothing to gate here
    main = len(findings) + len(reviews) + len(proposals)
    if main > 1 or (main == 0 and not pins):
        errors.append("a pull request must contain exactly one finding, one review or one task proposal, or only dataset pins")
    # A finding may bring the data it needs with it: no separate step, no second pull request.
    if pins and (reviews or proposals):
        errors.append("dataset pins may travel alone or with a finding, not with a review or a proposal")
    if len(pins) > MAX_DATASETS_PER_FINDING:
        errors.append(f"at most {MAX_DATASETS_PER_FINDING} dataset pins in one pull request")
    # A contributor pull request is merged by a bot, so it may only ADD files:
    # no edits, no deletions, no renames, anywhere in the repository.
    for p, s in sorted(statuses.items()):
        if s != "A":
            errors.append(f"{p}: contributor pull requests may only add files (this one has git status {s})")
    for f in files:
        if f in findings or f in reviews or f in evidence or f in proposals or f in pins:
            continue
        errors.append(f"{f}: contributor pull requests may only add one finding or review plus its evidence")
    for f in findings:
        check_finding(f, root, errors)
        if pr_author and FND_RE.match(f).group(3).lower() != pr_author.lower():
            errors.append(f"{f}: file name handle is not the pull request author '{pr_author}'")
    for f in reviews:
        check_review(f, root, errors, pr_author)
    for f in pins:
        check_dataset(f, root, errors, pr_author)
    for f in proposals:
        check_proposal(f, root, errors, pr_author)
        if evidence:
            errors.append(f"{f}: a task proposal carries no evidence files")
    owner = FND_RE.match(findings[0]).group(1) if findings else None
    for f in evidence:
        full = os.path.join(root, f)
        if os.path.getsize(full) > MAX_EVIDENCE_BYTES:
            errors.append(f"{f}: evidence files must be at most 256 KB")
        try:
            Path(full).read_text(encoding="utf-8")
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
    ap.add_argument("--print-lock", metavar="FINDING", help="print the dataset_hashes line for a finding")
    ap.add_argument("--compare", nargs=2, metavar=("ACTUAL", "EXPECTED"))
    args = ap.parse_args(argv)
    if args.print_lock:
        try:
            with open(os.path.join(args.root, args.print_lock), encoding="utf-8") as fh:
                meta, _ = front_matter(fh.read())
            slugs = finding_datasets(meta or {})
            if not slugs:
                ap.error("the finding has no datasets")
            print("dataset_hashes: " + dataset_lock(slugs, dataset_registry(args.root)))
        except (KeyError, ValueError, OSError) as exc:
            ap.error(f"cannot resolve dataset pins: {exc}")
        return 0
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
        print(f"datasets={','.join(rerun_datasets(files, args.root)) if spec else ''}")
        print(f"pins={','.join(f for f in files if DATA_RE.match(f))}")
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
