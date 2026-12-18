"""Prepare daily research assignments and validate private agent reports."""
import argparse
import datetime as dt
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

from monitor import CATALOGUE, FIELDS, plan

TEAMS = ("science", "materials", "methods", "observation")
BASE = "https://arcticpalm.github.io/open-review/catalogue/"
LABELS = {"lead": "Discovery lead", "follow-up": "Direct follow-up", "comparison": "Comparison",
          "context": "Added context", "no change": "No new evidence found", "blocked": "Blocked"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def source_id(url):
    parts = urlsplit(url)
    if (parts.scheme != "https" or not parts.hostname or parts.username is not None
            or re.search(r'[\s<>\\]', url)):
        raise ValueError("Expected a public HTTPS source")
    key = parts.hostname.lower().removeprefix("www.") + parts.path.rstrip("/")
    if key.startswith("nature.com/articles/"):
        key = key.replace("nature.com/articles/", "doi.org/10.1038/")
    if parts.query and not parts.query.startswith("utm_"):
        key += "?" + parts.query
    return key.casefold()


def history(archive, today, data):
    sources = set()
    def collect(value):
        if isinstance(value, dict):
            if "url" in value:
                sources.add(source_id(value["url"]))
            for child in value.values():
                collect(child)
        elif isinstance(value, list):
            for child in value:
                collect(child)
    collect(data)
    previous = []
    for path in sorted(archive.glob("????-??-??/report.json")):
        if path.parent.name >= today.isoformat():
            continue
        for item in read(path)["records"]:
            if item.get("source") and item["status"] not in ("blocked", "no change"):
                sources.add(source_id(item["source"]))
                previous.append(item)
    return sources, previous


def packets(fields, data, today, scan, previous, known):
    if scan.get("failed") or any("error" in job for job in scan["jobs"]) or not any(
            job["leads"] for job in scan["jobs"]):
        raise ValueError("Incomplete scan. Retry before preparing assignments")
    if scan["date"] != today.isoformat():
        raise ValueError("Stale scan. Fetch today's results or run a fresh search")
    jobs = {(j["field"], j["lane"]): j for j in scan["jobs"]}
    assignments = []
    for task in plan(fields, data, today):
        name = task["field"]
        for lane in ("topic", "watch"):
            job = jobs.get((name, lane))
            if not job or task[lane] != job["query"] or (lane == "watch" and job["use"] != task["use"]):
                raise ValueError(f"Missing or mismatched assignment for {name} {lane}")
            task[lane + "Leads"] = [lead for lead in job["leads"] if source_id(lead["url"]) not in known]
        task["priorReports"] = [r for r in previous if r["use"] == task["use"]][-3:]
        assignments.append(task)
    return {team: assignments[i*6:i*6+6] for i, team in enumerate(TEAMS)}


def validate(rows, fields, today, known):
    covered = set()
    seen = set(known)
    for r in rows:
        for key in ("field", "status", "title", "result"):
            if not isinstance(r.get(key), str) or not r[key].strip():
                raise ValueError(f"Missing {key}")
        name, status = r["field"], r["status"]
        if name not in fields or status not in LABELS:
            raise ValueError(f"Unknown field or status for {name}")
        covered.add(name)
        if status in ("blocked", "no change"):
            if not r.get("checked", "").strip():
                raise ValueError(f"Record what was checked or unavailable for {name}")
            continue
        for key in ("date", "source", "application", "barrier", "test"):
            if not isinstance(r.get(key), str) or not r[key].strip():
                raise ValueError(f"Missing {key} for {name}")
        if (status == "lead" and r["use"] != "") or (status != "lead" and r["use"] not in fields[name]["watch"]):
            raise ValueError(f"Invalid application link for {name}")
        if not re.fullmatch(r"\d{4}(-\d\d(-\d\d)?)?", r["date"]):
            raise ValueError(f"Invalid date for {name}")
        if dt.date.fromisoformat((r["date"] + "-01-01")[:10]) > today:
            raise ValueError(f"Future evidence for {name}")
        source = source_id(r["source"])
        if source in seen:
            raise ValueError(f"Duplicate source for {name}. Check for an existing report")
        seen.add(source)
    if covered != fields.keys():
        raise ValueError(f"Missing coverage for {sorted(fields.keys() - covered)}")


def check_assignments(rows, fields, data, today):
    checked = {(r["field"], r.get("use")) for r in rows}
    missing = [task["use"] for task in plan(fields, data, today)
               if (task["field"], task["use"]) not in checked]
    if missing:
        raise ValueError(f"Missing application checks: {missing}")


def render(report, data):
    rows = report["records"]
    links = {a["id"]: (d["id"], a["title"]) for d in data["discoveries"] for a in d["applications"]}
    counts = Counter(r["status"] for r in rows)
    lines = [f"# Open Review · Research watch · {report['date']}", "",
             "Private research notes for review. Proposed tests have not been run. "
             "Only direct follow-ups concern the original project. Comparisons concern other work.", "",
             " · ".join(f"{LABELS[k]} ({counts[k]})" for k in LABELS if counts[k]), ""]
    if "direct" in report:
        lines.extend(["[Direct source watch](direct.md) · " + report["direct"], "",
                      "Notices await source checks and carry no ranking or progress credit.", ""])
    if report.get("directReview"):
        lines.extend(["[What changed and what to check next](direct-review.md)", ""])
    order = ("follow-up", "blocked", "context", "comparison", "lead", "no change")
    for row in sorted(rows, key=lambda r: order.index(r["status"])):
        lines.extend([f"## {row['field']} · {row['title']}", "", f"**{LABELS[row['status']]}**", "",
                      row["result"], ""])
        if row["status"] in ("blocked", "no change"):
            if row.get("use") in links:
                discovery, title = links[row["use"]]
                lines.extend([f"[{title}]({BASE}#open={discovery}&use={row['use']})", ""])
            lines.extend([row["checked"], ""])
            continue
        lines.extend([f"- **Potential use** — {row['application']}", f"- **Barrier** — {row['barrier']}",
                      f"- **Proposed check** — {row['test']}", ""])
        link = f"[Source · {row['date']}](<{row['source']}>)"
        if row["use"]:
            discovery, title = links[row["use"]]
            link += f" · [{title}]({BASE}#open={discovery}&use={row['use']})"
        lines.extend([link, ""])
    return "\n".join(lines)


def timeline(archive, data):
    """Rebuild the application index from the dated notes, preserving source precision."""
    events = {}
    for path in sorted(archive.glob("????-??-??/report.json")):
        for r in read(path)["records"]:
            if r["status"] in ("follow-up", "comparison", "context"):
                events.setdefault(r["use"], []).append((path.parent.name, r))
    lines = ["# Application watch", "",
             "Private notes grouped by application. Dates below refer to the source. "
             "Open the daily brief for the proposed check and research date.", ""]
    for d in data["discoveries"]:
        for a in d["applications"]:
            key = a["id"]
            if key not in events:
                continue
            lines.extend([f"## [{a['title']}]({BASE}#open={d['id']}&use={key})", "",
                          f"**Catalogue baseline** — {a['evidence']}", "",
                          f"**Open question** — {a['constraint']}", ""])
            for day, r in sorted(events[key], key=lambda entry: entry[1]["date"], reverse=True):
                lines.extend([f"- {r['date']} · **{LABELS[r['status']]}** · "
                              f"[{r['title']}](<{r['source']}>) · [Brief]({day}/report.md)",
                              f"  {r['result']} {r['barrier']}", ""])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("step", choices=["prepare", "report"])
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--date", type=dt.date.fromisoformat, default=dt.datetime.now(dt.timezone.utc).date())
    args = parser.parse_args()
    today = args.date
    folder = args.archive / today.isoformat()
    fields, data = read(FIELDS), read(CATALOGUE)
    known, previous = history(args.archive, today, data)
    if args.step == "prepare":
        groups = packets(fields, data, today, read(folder / "scan.json"), previous, known)
        for team, tasks in groups.items():
            save(folder / f"{team}-tasks.json", tasks)
        print(f"{folder} · {len(groups)} teams · {len(fields)} fields")
        return
    rows = []
    for i, team in enumerate(TEAMS):
        batch = read(folder / f"{team}.json")
        if {r["field"] for r in batch} != set(list(fields)[6*i:6*i+6]):
            raise ValueError(f"Check coverage in {team}.json")
        rows.extend(batch)
    validate(rows, fields, today, known)
    check_assignments(rows, fields, data, today)
    report = {"date": today.isoformat(), "records": rows}
    if (folder / "direct.json").exists():
        direct = read(folder / "direct.json")
        if direct["date"] != report["date"]:
            raise ValueError("Stale direct source watch")
        report["direct"] = direct["summary"]
        report["directReview"] = (folder / "direct-review.md").is_file()
    markdown = render(report, data)
    save(folder / "report.json", report)
    (folder / "report.md").write_text(markdown, encoding="utf-8")
    (args.archive / "applications.md").write_text(timeline(args.archive, data), encoding="utf-8")
    print(folder / "report.md", dict(Counter(r["status"] for r in rows)))
    if any(r["status"] == "blocked" for r in rows):
        raise SystemExit("Report saved with coverage gaps. Retry blocked fields.")


if __name__ == "__main__":
    main()
