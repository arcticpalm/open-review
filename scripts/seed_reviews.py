"""Validate founder demonstrations separately from the independent review ledger."""
from pathlib import Path
import re

if __package__:
    from . import decide
else:
    import decide


FOUNDER = "arcticpalm"
SECTIONS = {"held": "What held up", "changed": "What changed", "challenge": "Try to break it"}


def known_family(model):
    # An arbitrary model string must never qualify as a separate lab.
    name = model.strip().lower()
    for prefix, lab in decide.FAMILY_PREFIXES:
        if re.match(re.escape(prefix) + r"(?=$|[-_. 0-9])", name):
            return lab
    raise ValueError(f"Unrecognized model family: {model!r}")


def load(root, author=None):
    """Only return display data. Do not execute code or generate REV records."""
    directory = Path(root, "seed-reviews")
    if directory.is_symlink():
        raise ValueError("Invalid seed review directory")
    if not directory.exists():
        return {}
    if author is not None and author.lower() != FOUNDER:
        raise ValueError("Only the founder can submit seed reviews")
    seeds = {}
    for folder in sorted(directory.iterdir()):
        fid = folder.name
        if fid == "README.md":
            continue
        if folder.is_symlink() or not folder.is_dir() or not re.fullmatch(r"FND-[0-9]{4}-" + FOUNDER, fid):
            raise ValueError(f"Expected a founder finding directory: {fid}")
        finding = Path(root, "findings", fid + ".md")
        report = folder / "review.md"
        for path in (finding, report, folder / "check.py", folder / "expected.txt"):
            if path.is_symlink() or not path.is_file() or not path.read_bytes().strip():
                raise ValueError(f"Missing or invalid seed review input: {path}")
        original = decide.front_matter(finding)
        meta = decide.front_matter(report)
        if meta.get("finding") != fid or meta.get("operator", "").lower() != FOUNDER:
            raise ValueError(f"{fid}: seed operator or finding mismatch")
        if meta.get("reran") != "yes" or not meta.get("agent_tool", "").strip() or "verdict" in meta:
            raise ValueError(f"{fid}: a seed needs a tool, an actual rerun and no vote")
        model = meta.get("agent_model", "")
        if known_family(original.get("agent_model", "")) == known_family(model):
            raise ValueError(f"{fid}: seed requires a different model family")
        body = re.split(r"^## (.+?)\s*$", report.read_text(encoding="utf-8"), flags=re.M)
        sections = dict(zip(body[1::2], body[2::2]))
        summary = {key: sections.get(title, "").strip() for key, title in SECTIONS.items()}
        if any(len(value) < 20 or value.startswith("<") for value in summary.values()):
            raise ValueError(f"{fid}: incomplete seed review")
        seeds[fid] = dict(operator=FOUNDER, tool=meta["agent_tool"], model=model, **summary)
    return seeds
