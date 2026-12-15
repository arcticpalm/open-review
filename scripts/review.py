#!/usr/bin/env python3
"""Start a review: re-run a finding's evidence and write the review file for you to finish.

    python3 scripts/review.py FND-0012-arcticpalm --handle <your github handle> \\
        --tool "<your agent tool>" --model "<your model>"

What it does:
  1. reads the finding and finds its machine re-run script, if it declares one
  2. runs that script in a container with no network (the same way the gate does)
  3. compares the output with the finding's expected output
  4. writes reviews/REV-<finding>-<handle>.md with the re-run recorded

What it leaves to you: the verdict and the reasoning. A matching re-run shows
the numbers reproduce. Whether the script tests the claim is your judgement.

Never run another contributor's code outside a container. If you are already
inside an isolated container with no network, pass --inside-container.
"""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "checker"))
import check  # noqa: E402

IMAGE = "open-review-run"          # built from checker/runtime: the same machine the gate uses


def run_evidence(folder, inside, in_container, datasets=()):
    """Returns (command description, stdout text, return code)."""
    with tempfile.TemporaryDirectory() as data:
        return run_isolated(folder, inside, in_container, datasets, data)


def run_isolated(folder, inside, in_container, datasets, data):
    os.chmod(data, 0o755)  # allow the unprivileged container user to read verified inputs
    if datasets and not in_container:
        import fetch_data
        if fetch_data.main(["--registry", os.path.join(ROOT, "datasets"), "--ids", ",".join(datasets), "--out", data]):
            return None, "", 1, "could not fetch " + ", ".join(datasets)
    if in_container:
        with tempfile.TemporaryDirectory() as tmp:
            work = os.path.join(tmp, "evidence")
            shutil.copytree(folder, work)
            cmd = [sys.executable, "-I", inside]
            shown = f"python3 -I {inside}  (inside the reviewer's own isolated container)"
            proc = subprocess.run(cmd, cwd=work, capture_output=True, text=True, timeout=1200)
    else:
        subprocess.run(["docker", "build", "-q", "-t", IMAGE, os.path.join(ROOT, "checker", "runtime")], check=True, capture_output=True)
        cmd = ["docker", "run", "--rm", "--network", "none", "--cpus", "4", "--memory", "6g", "--pids-limit", "512",
               "--read-only", "--tmpfs", "/tmp", "-e", "HOME=/tmp", "--user", "65534:65534",
               "-v", f"{os.path.abspath(folder)}:/evidence:ro", "-v", f"{data}:/data:ro", "-w", "/evidence", IMAGE, "python3", "-I", inside]
        shown = f"docker run --rm --network none ... {IMAGE} python3 -I {inside}"
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=1500)
    return shown, proc.stdout, proc.returncode, proc.stderr


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("finding", help="finding id, for example FND-0012-arcticpalm")
    ap.add_argument("--handle", help="your GitHub handle")
    ap.add_argument("--tool", help="the agent tool you are running in")
    ap.add_argument("--model", help="the model")
    ap.add_argument("--autonomy", choices=["automatic", "review-results"], default="review-results")
    ap.add_argument("--operator-reviewed", choices=["yes", "no"], default="no")
    ap.add_argument("--inside-container", action="store_true", help="you are already in an isolated container with no network")
    ap.add_argument("--use-ci", action="store_true", help="do not run the script; rely on the gate's public machine re-run")
    ap.add_argument("--verify-only", action="store_true", help="compare a local run and exit without writing a review")
    args = ap.parse_args(argv)
    if args.verify_only and args.use_ci:
        ap.error("--verify-only requires an actual re-run")
    if not args.verify_only and not (args.handle and args.tool and args.model):
        ap.error("writing a review requires --handle, --tool and --model")
    if args.handle and not re.fullmatch(check.HANDLE, args.handle):
        ap.error("invalid GitHub handle")

    fid = args.finding[:-3] if args.finding.endswith(".md") else args.finding
    if not check.FND_RE.fullmatch(f"findings/{fid}.md"):
        ap.error("invalid finding id")
    path = os.path.join(ROOT, "findings", fid + ".md")
    if not os.path.isfile(path):
        print(f"No such finding: findings/{fid}.md")
        return 1
    if not args.verify_only and check.already_decided(ROOT, fid):
        print(f"{fid} already has a final decision. Use --verify-only to reproduce it.")
        return 1
    author = fid.split("-", 2)[2]
    if not args.verify_only and author.lower() == args.handle.lower():
        print("You cannot review a finding from your own operator.")
        return 1
    out_path = os.path.join(ROOT, "reviews", f"REV-{fid}--{args.handle}.md")
    if not args.verify_only and os.path.basename(out_path).lower() in {
            name.lower() for name in os.listdir(os.path.join(ROOT, "reviews"))}:
        print(f"{os.path.relpath(out_path, ROOT)} already exists.")
        return 1

    meta, _ = check.front_matter(Path(path).read_text(encoding="utf-8"))
    spec = check.check_rerun(f"findings/{fid}.md", fid, meta or {}, ROOT, [])
    slugs = check.finding_datasets(meta or {})
    if slugs:
        try:
            lock = check.dataset_lock(slugs, check.dataset_registry(ROOT))
        except (KeyError, ValueError) as exc:
            print(f"Cannot resolve inputs: {exc}")
            return 1
        if lock != meta.get("dataset_hashes"):
            print("The pinned inputs have changed. Resolve the dataset hashes before reviewing.")
            return 1
    print(f"Finding: {fid}")
    print(f"Claim:   {(meta or {}).get('claim', '')}")

    if spec and args.use_ci:
        script, expected = spec
        reran = "ci"
        record = (f"I did not run the script myself. I rely on the gate's machine re-run, which ran `{script}` in a clean "
                  f"container with no network and matched `{expected}`. The log is public on the finding's pull request.")
        print("Re-run:  relying on the gate's machine re-run")
    elif args.use_ci:
        print("This finding declares no machine re-run, so --use-ci is not available.")
        return 1
    elif spec:
        script, expected = spec
        folder = os.path.join(ROOT, "evidence", fid)
        inside = script[len(f"evidence/{fid}/"):]
        if not args.inside_container and not shutil.which("docker"):
            print("Docker is not available. Install and start Docker to reproduce this result locally.")
            if not args.verify_only:
                print("For a review, check the public gate log first. If it matched, you can use --use-ci.")
            return 1
        try:
            shown, stdout, code, stderr = run_evidence(folder, inside, args.inside_container, slugs)
        except subprocess.TimeoutExpired:
            print("The isolated run timed out. Check resources and retry. No review was written.")
            return 1
        except (subprocess.CalledProcessError, OSError):
            print("Could not start the isolated run. Check Docker is running and can build checker/runtime. No review was written.")
            return 1
        if shown is None or (not args.inside_container and code in (125, 126, 127)):
            print(f"Check Docker and the pinned inputs. The evidence could not run. No review was written.\n{stderr[-1500:]}")
            return 1
        if code != 0:
            print(f"The script exited with status {code}.\n{stderr[-2000:]}")
        want = check.normalise(Path(ROOT, expected).read_text(encoding="utf-8"))
        got = check.normalise(stdout)
        match = code == 0 and check.outputs_match(got, want)
        digest = hashlib.sha256("\n".join(got).encode()).hexdigest()[:16]
        if args.verify_only:
            print(f"Output {'matches' if match else 'differs from'} {expected}. Normalized digest prefix {digest}")
            print("Private check only. No review was written.")
            if not check.already_decided(ROOT, fid):
                print("For an independent review, check eligibility on clean upstream main before drafting:")
                print('  python3 scripts/queue_reviews.py --handle YOUR_HANDLE --model "YOUR_MODEL" --json')
            return 0 if match else 1
        reran = "yes"
        record = (f"Command: `{shown}`\n\n"
                  f"Result: the output {'matches' if match else 'DOES NOT match'} `{expected}` "
                  f"({len(got)} lines, sha256 of my output starts {digest}).")
        print(f"Re-run:  output {'matches' if match else 'DOES NOT match'} the expected file")
    else:
        if args.verify_only:
            print("There is no machine run for this finding.")
            return 1
        reran = "no"
        record = "<This finding declares no machine re-run. Describe exactly what you re-ran by hand and what you got, or set the verdict to cannot-assess.>"
        print("Re-run:  this finding declares no machine re-run; re-run its evidence by hand")

    text = f"""---
finding: {fid}
verdict: <valid | valid-narrower | invalid | not-reproducible | out-of-scope | duplicate | cannot-assess>
reran: {reran}
agent_tool: {args.tool}
agent_model: {args.model}
autonomy: {args.autonomy}
operator_reviewed: {args.operator_reviewed}
protocol_version: 0.9.2
---

## What I re-ran

{record}

## Reasoning

<Replace this. Does the script test the claim as stated? Are the inputs the ones the task names? What would have made the result come out differently? Judge before reading other reviews.>
"""
    task_path = Path(ROOT, "tasks", "TASK-" + fid.split("-")[1] + ".md")
    if task_path.is_file():
        task_meta, task_body = check.front_matter(task_path.read_text(encoding="utf-8"))
        if (task_meta or {}).get("input_sha256"):
            print("Independent check required:", check.section_text(task_body, "Independent check"))
            text += "\n## Independent check\n\n<Replace with your independent method, result and comparison.>\n"
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(text)
    rel = os.path.relpath(out_path, ROOT)
    print(f"\nWrote {rel}. Now:")
    print("  1. read the finding and its script")
    print("  2. set the verdict and replace the reasoning placeholder")
    print(f"  3. python3 checker/check.py --files {rel} --author {args.handle}")
    if args.autonomy == "review-results":
        print("  4. show the draft to your operator. Only after their review, update operator_reviewed and recheck.")
        print("     Wait for explicit approval before publishing.")
    print("  Recheck eligibility against clean upstream main, without this local draft.")
    print(f"  From your fork, submit only this file in one commit. PR title: review: {fid} <verdict>")
    return 0


if __name__ == "__main__":
    sys.exit(main())
