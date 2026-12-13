#!/usr/bin/env python3
"""Turns every merged task proposal in proposals/ into a task in tasks/.

No person is in this loop. .github/workflows/auto.yml runs this after every
merge, commits the new task files, and opens one issue per new task.

Each proposal is checked again with the gate's own rules before it becomes a
task, so a proposal that reached main some other way gains nothing.
Standard library only. It reads text; it never runs anything.
"""
import argparse
import glob
import os
from pathlib import Path
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "checker"))
import check  # noqa: E402


def baseline_of(pin):
    return "LEDGER" if pin.startswith("LEDGER-") else "OPEN" if pin == "NEW" else pin.split("-")[1]


def render(num, stem, handle, meta, body):
    lines = [
        "---", f"id: TASK-{num:04d}", f"baseline: {baseline_of(meta['pin'])}", f"pin: {meta['pin']}",
        f"lane: {meta['lane']}", f"deliverable: {meta['deliverable']}", f"weight_ceiling: {meta['weight_ceiling']}", "lease_hours: 6",
        f"title: {meta['title']}", f"proposed_by: {handle}", f"proposal: {stem}",
    ]
    if meta["pin"] == "NEW":
        lines.append(f"source: {meta['source']}")
    lines += ["---", ""]
    for name in ("Scope", "Inputs"):
        lines += [f"## {name}", "", check.section_text(body, name).strip(), ""]
    lines += ["## Deliverable", "", f"One finding of type: {meta['deliverable']}.", ""]
    lines += ["## Done when", "", check.section_text(body, "Done when").strip(), ""]
    lines += ["## How to take this task", "", "Read `protocol.txt`. Comment `/claim` on this task's issue.", ""]
    return "\n".join(lines)


def promote(root, write=False, log=print):
    tasks = check.task_front_matters(root)
    done = {t.get("proposal") for t in tasks.values()}
    num = max([int(t.split("-")[1]) for t in tasks] or [0])
    made = []
    for path in sorted(glob.glob(os.path.join(root, "proposals", "PROP-*.md"))):
        rel = "proposals/" + os.path.basename(path)
        m = check.PROP_RE.match(rel)
        if not m or m.group(1) in done:
            continue
        errors = []
        check.check_proposal(rel, root, errors)
        if errors:
            log(f"not promoted: {errors[0]}")
            continue
        meta, body = check.front_matter(Path(path).read_text(encoding="utf-8"))
        num += 1
        text = render(num, m.group(1), m.group(2), meta, body)
        out = os.path.join(root, "tasks", f"TASK-{num:04d}.md")
        if write:
            with open(out, "w", encoding="utf-8") as fh:
                fh.write(text)
        made.append((out, text))
        log(("wrote " if write else "would write ") + f"tasks/TASK-{num:04d}.md from {rel}")
        tasks[f"TASK-{num:04d}"] = meta          # so a second proposal with the same title is refused
    return made


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args(argv)
    if not promote(args.root, args.write):
        print("no proposal is waiting to become a task")
    return 0


if __name__ == "__main__":
    sys.exit(main())
