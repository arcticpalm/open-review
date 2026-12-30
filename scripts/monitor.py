"""Collect literature leads. This read-only scout never edits catalogue records."""
import argparse
import datetime as dt
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ROOT / "monitor/fields.json"
CATALOGUE = ROOT / "docs/catalogue/records.json"
WINDOW = 45
RETENTION = 90
DOI = re.compile(r"10\.\d{4,9}/[-._;()/:a-z0-9]+", re.I)
EXCLUDE = re.compile(r"\b(retract\w*|withdrawn|erratum|editorial|corrigendum|correction to|"
                     r"expression of concern|review|protocol for|book chapter)\b", re.I)
EVIDENCE = re.compile(r"\b(trial|field|pilot|commercial|deployment|operational|scale|cost|"
                      r"durability|failure|validation|replication|negative|limitation|real.world)\b", re.I)


def text(value):
    return " ".join(re.sub(r"<[^>]*>", "", html.unescape(value)).split())


def words(value):
    return set(re.findall(r"[a-z0-9]+", value.lower().replace("fibre", "fiber").replace("isation", "ization")))


def plan(fields, data, today):
    """Use UTC calendar dates so retries select the same work."""
    day = today.toordinal()
    uses = {a["id"]: (d, a) for d in data["discoveries"] for a in d["applications"] if "ratings" in a}
    watched = [key for field in fields.values() for key in field["watch"]]
    if len(fields) != 24 or len(watched) != len(set(watched)) or set(watched) != uses.keys():
        raise ValueError("Each ranked application needs exactly one watch across the 24 fields")
    for i, (name, config) in enumerate(fields.items()):
        if not config["watch"] or not config["topics"] or not all(
                q.strip() for q in [*config["topics"], *config["watch"].values()]):
            raise ValueError(f"Missing search for {name}")
        topics, watch = config["topics"], list(config["watch"])
        key = watch[(day+i) % len(watch)]
        d, a = uses[key]
        yield {"field": name, "topic": topics[(day+i) % len(topics)],
               "watch": config["watch"][key], "use": key, "application": a["title"],
               "study": d["title"], "baseline": a["evidence"], "barrier": a["constraint"],
               "test": a["test"], "reference": a["source"]["url"],
               "studySource": d["source"]["url"], "milestones": a.get("history", [])}


def search(query, start, end):
    params = urllib.parse.urlencode({
        "query.title": query, "rows": 24,
        "filter": f"from-pub-date:{start},until-pub-date:{end},type:journal-article",
        "select": "DOI,title,published,container-title,update-to"
    })
    request = urllib.request.Request("https://api.crossref.org/works?" + params,
        headers={"User-Agent": "OpenReviewScout/1.0 (+https://github.com/arcticpalm/open-review)"})
    for attempt in range(3):
        time.sleep(1.1 if not attempt else 2 ** attempt)
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                data = json.loads(response.read(1024*1024))
            items = data["message"]["items"]
            if data["status"] != "ok" or not isinstance(items, list):
                raise ValueError("malformed index response")
            return items
        except urllib.error.HTTPError as error:
            if error.code not in (408, 429, 500, 502, 503, 504) or attempt == 2:
                raise
            if error.code == 429:
                delay = error.headers.get("Retry-After", "8")
                if not delay.isdigit() or int(delay) > 60:
                    raise
                time.sleep(int(delay))
        except (OSError, ValueError):
            if attempt == 2:
                raise


def candidate(item, query, start, today):
    """Dates and titles are metadata only. Never form a factual claim from them."""
    try:
        title = text(item["title"][0])
        doi = item["DOI"].strip().lower()
        parts = item["published"]["date-parts"][0]
        if len(parts) not in (2, 3):
            return
        published = dt.date(*parts) if len(parts) == 3 else dt.date(*parts, 1)
        if not start <= published <= today or not DOI.fullmatch(doi):
            return
        if item.get("update-to") or EXCLUDE.search(title) or not 16 <= len(title) <= 350:
            return
        terms = words(query)
        hits = terms.intersection(words(title))
        if not terms or hits != terms:
            return
        venue = text((item.get("container-title") or [""])[0])[:150]
        stamp = published.isoformat()[:7 if len(parts) == 2 else 10]
        return {"title": title, "doi": doi, "url": "https://doi.org/"+doi, "venue": venue,
                "published": stamp, "priority": (len(hits), bool(EVIDENCE.search(title)), stamp)}
    except (KeyError, TypeError, IndexError, AttributeError, ValueError, OverflowError):
        return


def scan(fields, data, today, previous=None, fetch=search):
    previous = previous or {}
    if previous.get("failed") or previous.get("date","") > today.isoformat():
        raise ValueError("Expected a successful scan from today or earlier")
    start = today - dt.timedelta(days=WINDOW)
    cutoff = (today - dt.timedelta(days=RETENTION)).isoformat()
    seen = {doi: stamp for doi, stamp in previous.get("seen", {}).items() if stamp >= cutoff}
    known = {x.lower() for x in DOI.findall(json.dumps(data))}
    # Some publishers use an article suffix rather than the DOI in their URL.
    for suffix in re.findall(r"nature.com/articles/([a-zA-Z0-9-]+)", json.dumps(data)):
        known.add("10.1038/"+suffix.lower())
    used = set()
    titles = {text(d["title"]).casefold() for d in data["discoveries"]}
    jobs = []
    failed = 0
    for spec in plan(fields, data, today):
        for lane in ("watch","topic"):
            query = spec[lane]
            job = {"field":spec["field"],"lane":lane,"query":query,"leads":[]}
            if lane == "watch":
                job["use"] = spec["use"]
            jobs.append(job)
            try:
                matches = [m for item in fetch(query, start, today)
                           if (m := candidate(item, query, start, today))]
            except (OSError, ValueError, KeyError, TypeError) as error:
                failed += 1
                job["error"] = type(error).__name__
                print(f"{spec['field']} {lane} unavailable ({job['error']})", file=sys.stderr)
                continue
            # Prefer unseen titles within this search, preserving the first-seen date on retries.
            for m in sorted(matches, key=lambda m: (seen.get(m["doi"], "") in ("", today.isoformat()),
                                                    m["priority"], m["doi"]), reverse=True):
                doi = m["doi"]
                if doi in known or doi in used or m["title"].casefold() in titles:
                    continue
                titles.add(m["title"].casefold())
                used.add(doi)
                m.pop("priority")
                m["firstSeen"] = seen.setdefault(doi,today.isoformat())
                job["leads"].append(m)
                if len(job["leads"]) == 2:
                    break
    return {"date": today.isoformat(), "windowStart": start.isoformat(), "failed": failed,
            "jobs": jobs, "seen": seen}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.previous and args.previous.resolve() == args.out.resolve():
        parser.error("Keep the previous successful scan in a separate file")
    today = dt.datetime.now(dt.timezone.utc).date()
    previous = json.loads(args.previous.read_text()) if args.previous else None
    report = scan(json.loads(FIELDS.read_text()), json.loads(CATALOGUE.read_text()), today, previous)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    temp = args.out.with_suffix(".tmp")
    temp.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    temp.replace(args.out)
    jobs = report["jobs"]
    leads = [x for j in jobs for x in j["leads"]]
    print(f"{len(jobs)-report['failed']}/{len(jobs)} searches completed · {len(leads)} leads · "
          f"{sum(x['firstSeen']==report['date'] for x in leads)} first seen today")
    if report["failed"] or not leads:
        sys.exit("Incomplete coverage. Retain the previous successful scan and retry.")


if __name__ == "__main__":
    main()
