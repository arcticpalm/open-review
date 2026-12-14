"""Collect just the public task fields used by the Pages board."""
import argparse
import datetime as dt
import json
import os
import re
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

UTC = dt.timezone.utc


def pages(endpoint):
    # gh authenticates to GitHub with the read-only job token. Never forward it to Pages.
    raw = subprocess.check_output(["gh", "api", "--paginate", "--slurp", endpoint])
    return (item for page in json.loads(raw) for item in page)


def collect(repo, revision, now, fetch=pages):
    issues = {}
    leased = {}
    for issue in fetch(f"repos/{repo}/issues?labels=task&state=all&per_page=100"):
        match = re.match(r"^(TASK-\d{4}):", issue["title"])
        if not match or "pull_request" in issue:
            continue
        task = match[1]
        labels = {label["name"] for label in issue["labels"]}
        entry = {"number": issue["number"]}
        if issue["state"] == "closed":
            entry["closed"] = True
        elif "submitted" in labels:
            entry["submitted"] = True
        elif "leased" in labels or issue["assignees"]:
            entry["leased"] = True
            if issue["assignees"]:
                entry["operator"] = issue["assignees"][0]["login"]
            leased[issue["number"]] = entry
        if task in issues:
            raise ValueError(f"Duplicate task issue for {task}")
        issues[task] = entry
    if not issues:
        raise ValueError("No task issues returned. Keeping the previous deployment.")

    if leased:
        # Six hours plus one extension. One paginated feed covers every active lease.
        since = (now - dt.timedelta(hours=13)).strftime("%Y-%m-%dT%H:%M:%SZ")
        for comment in fetch(f"repos/{repo}/issues/comments?sort=created&direction=desc&since={since}&per_page=100"):
            if (comment.get("user") or {}).get("login") != "github-actions[bot]":
                continue
            entry = leased.get(int(comment["issue_url"].rsplit("/", 1)[-1]))
            if entry is None or "expires" in entry:
                continue
            marker = re.search(r"<!-- lease:(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z)(?: extended)? -->", comment["body"] or "")
            if marker:
                entry["expires"] = marker[1]
    return {"revision": revision, "as_of": now.isoformat(timespec="seconds"), "issues": issues}


def changed(previous, current):
    # A periodic rebuild bounds the age shown to readers even on quiet days.
    if previous.get("revision") != current["revision"] or previous.get("issues") != current["issues"]:
        return True
    age = dt.datetime.fromisoformat(current["as_of"]) - dt.datetime.fromisoformat(previous["as_of"])
    return age >= dt.timedelta(hours=4)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--revision", required=True)
    args = parser.parse_args()
    repo = os.environ["GITHUB_REPOSITORY"]
    snapshot = collect(repo, args.revision, dt.datetime.now(UTC))
    publish = True
    if os.environ["GITHUB_EVENT_NAME"] == "workflow_run":
        owner, name = repo.split("/")
        url = f"https://{owner}.github.io/{name}/data/board.json?check={os.environ['GITHUB_RUN_ID']}"
        try:
            with urllib.request.urlopen(url, timeout=12) as response:
                publish = changed(json.load(response)["availability"], snapshot)
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError, TypeError):
            print("Previous snapshot unavailable. Publishing the fresh snapshot.")
    print(f"Collected {len(snapshot['issues'])} task issues. Publish: {publish}")
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as output:
        print(f"publish={str(publish).lower()}", file=output)
        print("snapshot=" + json.dumps(snapshot, separators=(",", ":")), file=output)


if __name__ == "__main__":
    main()
