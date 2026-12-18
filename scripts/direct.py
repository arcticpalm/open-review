"""Daily first-party notices, kept separate from verified research records."""
import argparse
import datetime as dt
import json
import re
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from http.client import HTTPException
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from monitor import ROOT, FIELDS, text, words
from research import TEAMS, read, source_id

SOURCES = ROOT / "monitor/sources.json"
SIGNAL = re.compile(r"\b(retract\w*|withdraw\w*|correction to|failed|replication|replicated|"
                    r"deployed|field trial|pilot study|clinical trial|"
                    r"grants?|funding|open catalog|open problem|launches|introducing)\b", re.I)


class Articles(HTMLParser):
    """Read only visible article heading links and dates. Ignore navigation and scripts."""
    def __init__(self):
        super().__init__()
        self.rows = []
        self.article = self.heading = False
        self.part = None

    def handle_starttag(self, tag, attrs):
        if tag == "article":
            self.article = True
            self.title = self.date = self.link = ""
        elif self.article:
            if tag in ("h2", "h3"):
                self.heading = True
            if tag == "a" and self.heading:
                self.link = dict(attrs).get("href")
                self.part = "title"
            elif tag == "time":
                self.part = "date"

    def handle_data(self, data):
        if self.part == "title":
            self.title += data
        if self.part == "date":
            self.date += data

    def handle_endtag(self, tag):
        if tag in ("a", "time"):
            self.part = None
        if tag in ("h2", "h3"):
            self.heading = False
        if tag == "article" and self.article:
            self.article = False
            self.rows.append((self.title, self.link, self.date, ""))


def parse(source, payload):
    fmt = source.get("format", "rss")
    if fmt == "articles":
        parser = Articles()
        parser.feed(payload.decode())
        return parser.rows
    if fmt == "rss":
        if re.search(br"<!DOCTYPE|<!ENTITY", payload, re.I):
            raise ValueError("Unsupported XML")
        root = ET.fromstring(payload)
        # arXiv has scheduled days with no new announcements.
        if (source["url"].startswith("https://rss.arxiv.org/") and root.tag == "rss"
                and root.findtext("channel/title") and root.findtext("channel/lastBuildDate")
                and not root.findall("channel/item")):
            return []
        if not root.findall("channel/item"):
            raise ValueError("Unrecognized feed")
        return [(item.findtext("title"), item.findtext("link"), item.findtext("pubDate"),
                 item.findtext("guid", "")) for item in root.findall("channel/item")]
    data = json.loads(payload)
    if fmt == "papers":
        return [(p["title"], "https://arxiv.org/abs/" + p["paper"]["id"], p["publishedAt"], "")
                for p in data]
    if fmt == "osf":
        return [(p["attributes"]["title"], p["links"]["html"], p["attributes"]["date_published"], "")
                for p in data["data"]]
    if fmt == "rxiv" and data["messages"][0]["status"] == "ok":
        return [(p["title"], "https://doi.org/" + p["doi"], p["date"], str(p["version"]))
                for p in data["collection"]]
    raise ValueError("Unsupported response")


def entry(source, row):
    title, url, stamp, version = row
    if not url or not stamp or not title or not all(isinstance(v, str) for v in row):
        raise ValueError("Incomplete notice")
    url = urljoin(source["url"], url).split("#")[0]
    key = source_id(url)
    host = urlsplit(source["url"]).hostname
    expected = {"papers":"arxiv.org", "osf":"osf.io", "rxiv":"doi.org"}.get(source.get("format"), host)
    expected = expected.removeprefix("www.").removeprefix("rss.")
    if not (urlsplit(url).hostname == expected or urlsplit(url).hostname.endswith("." + expected)):
        raise ValueError("Off-domain notice")
    if source.get("format") == "articles":
        date = dt.datetime.strptime(stamp.strip(), "%b %d, %Y").date()
    elif source.get("format", "rss") == "rss":
        date = parsedate_to_datetime(stamp).date()
    else:
        date = dt.date.fromisoformat(stamp[:10])
    title = text(title)[:350]
    if not title:
        raise ValueError("Empty headline")
    # Status announcements can share a permanent link. Stable GUIDs identify repeat listings.
    return key, {"title": title, "url": url, "date": date.isoformat(),
                 "version": version[:240], "from": [source["name"]], "kind": source["kind"]}


def fetch(url):
    request = urllib.request.Request(url, headers={
        "User-Agent": "OpenReviewScout/1.0 (+https://github.com/arcticpalm/open-review)"})
    with urllib.request.urlopen(request, timeout=18) as response:
        if urlsplit(response.url).scheme != "https":
            raise ValueError("Insecure redirect")
        data = response.read(10_000_001)
    if len(data) > 10_000_000:
        raise ValueError("Response too large")
    return data


def retrieve(source, url, loader):
    for attempt in range(2):
        try:
            rows = parse(source, loader(url))
            if not rows and source.get("format", "rss") != "rss":
                return [], "Empty or unrecognized feed"
            return rows, None
        except (OSError, HTTPException, ValueError, ET.ParseError, KeyError, IndexError,
                AttributeError, TypeError) as error:
            if isinstance(error, urllib.error.HTTPError):
                # Leave rate limits to the next run.
                if error.code < 500 or attempt:
                    return [], "HTTP " + str(error.code)
            if attempt:
                return [], type(error).__name__
            time.sleep(2)


def collect(config, today, prior, loader=fetch):
    cutoff = (today - dt.timedelta(days=30)).isoformat()
    seen = {k:v for k,v in prior.get("seen", {}).items() if v >= cutoff}
    jobs, items = [], {}
    for src in config:
        url = src["url"].format(start=today-dt.timedelta(days=1), end=today)
        job = dict(name=src["name"], kind=src["kind"], url=url, received=0, rejected=0, recent=0)
        jobs.append(job)
        rows, error = retrieve(src, url, loader)
        if error:
            job["error"] = error
            continue
        job["received"] = len(rows)
        job["sample"] = bool(src.get("limit") and len(rows) >= src["limit"])
        for row in rows:
            try:
                key, item = entry(src, row)
            except (ValueError, TypeError, AttributeError, OverflowError, IndexError):
                job["rejected"] += 1
                continue
            if not cutoff <= item["date"] <= today.isoformat():
                continue
            job["recent"] += 1
            # Preserve separate status events for the same record on a platform.
            if src.get("events"):
                key += "|" + item["version"] + "|" + item["date"]
            if key in items:
                if src["name"] not in items[key]["from"]:
                    items[key]["from"].append(src["name"])
                continue
            items[key] = item
        if rows and job["rejected"] == len(rows):
            job["error"] = "Empty or unrecognized feed"
    # An introduction and a first catalogue can point to different URLs.
    # Merge only explicit same-day launch headings, never other status notices.
    for src in config:
        if not src.get("events"):
            continue
        launches = [i for i in items.values() if i["kind"] == "lab" and
                    i["title"].casefold() == "introducing " + src["name"].casefold()]
        for launch in launches:
            for key, item in list(items.items()):
                if (src["name"] in item["from"] and item["date"] == launch["date"]
                        and item["version"].startswith("collection/")):
                    launch.setdefault("related", []).append(item["url"])
                    launch["from"].extend(item["from"])
                    del items[key]
    fresh = []
    for key, item in items.items():
        event = key + "|" + item["date"] + "|" + item["title"]
        if item.get("related"):
            # Collection membership survives a temporarily missing launch page.
            for link in item["related"]:
                seen[source_id(link) + "|launch|" + item["date"]] = item["date"]
        if item["version"].startswith("collection/") and source_id(item["url"]) + "|launch|" + item["date"] in seen:
            continue
        if event not in seen:
            fresh.append(item)
        seen[event] = item["date"]
    return {"date": today.isoformat(), "jobs": jobs, "items": fresh, "seen": seen}


def shortlist(result, config, fields):
    # Keep slots for every publisher even if a preprint server has thousands of hits.
    by_name = {s["name"]: s for s in config}
    queries = [(TEAMS[i//6], words(q)) for i, field in enumerate(fields.values())
               for q in [*field["topics"], *field["watch"].values()]]
    recent = (dt.date.fromisoformat(result["date"]) - dt.timedelta(days=7)).isoformat()
    candidates = []
    for item in result["items"]:
        src = by_name[item["from"][0]]
        terms = words(item["title"])
        matches = [(len(q), team) for team, q in queries if q and q <= terms]
        score, team = max(matches, default=(0, src["team"]))
        important = bool(src.get("events") or item.get("related") or SIGNAL.search(item["title"]))
        # Funding feeds already filter by type. Never demote a newer call
        # merely because the title lacks the word "grant".
        if src["kind"] == "funding":
            important, score = True, 0
        candidates.append(((bool(item.get("related")), item["date"] >= recent, important, score, item["date"]),
                           dict(item, team=team)))
    count = Counter()
    for _, item in sorted(candidates, key=lambda pair: pair[0], reverse=True):
        name = item["from"][0]
        if count[name] < 3 or by_name[name].get("events") or item["kind"] == "funding":
            yield item
            count[name] += 1


def summary(result):
    jobs = result["jobs"]
    failures = [j["name"] for j in jobs if j.get("error") or j["rejected"]]
    line = (f"{len(jobs)-len(failures)}/{len(jobs)} direct sources readable · "
            f"{len(result['items'])} first seen or changed · {len(result['queue'])} shortlisted")
    samples = sum(bool(j.get("sample")) for j in jobs)
    if samples:
        line += f" · {samples} limited samples"
    if failures:
        line += ". Coverage gaps at " + ", ".join(failures)
    return line


def digest(result):
    lines = [f"# Direct sources · {result['date']}", "", summary(result), "",
             "Unverified notices for review. Dates come from the feeds. Funding calls and "
             "preprints require separate checks. A first sighting can be older than today.", "",
             "## Coverage", "", "| Source | Type | Received | Recent | Status |",
             "|---|---|---:|---:|---|"]
    for job in result["jobs"]:
        notes = []
        if job.get("error"):
            notes.append(job["error"])
        elif not job["recent"]:
            notes.append("No dated entries in window")
        if job["rejected"]:
            notes.append(f"{job['rejected']} unreadable")
        if job.get("sample"):
            notes.append("Limited sample")
        lines.append(f"| [{job['name']}]({job['url']}) | {job['kind']} | {job['received']} | "
                     f"{job['recent']} | {', '.join(notes) or 'Read'} |")
    lines += ["", "## Review queue", ""]
    for item in result["queue"]:
        title = re.sub(r"[][<>*_!\\`]", " ", item["title"])
        source = " + ".join(item["from"])
        related = "".join(f" · [Catalogue](<{link}>)" for link in item.get("related", []))
        lines.append(f"- {item['date']} · {source} · [{title}](<{item['url']}>)"
                     f"{related} · {item['team']}")
    if not result["queue"]:
        lines.append("No new notices from the sources that responded.")
    return "\n".join(lines) + "\n"


def write_outputs(result, folder):
    if result["date"] != folder.name:
        raise ValueError("Direct scan is from another day")
    (folder / "direct.md").write_text(digest(result), encoding="utf-8")
    for team in TEAMS:
        entries = [item for item in result["queue"] if item["team"] == team]
        (folder / f"{team}-direct.json").write_text(
            json.dumps(entries, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def incomplete(result):
    return any(j.get("error") or j["rejected"] for j in result["jobs"])


def run(archive, today, loader=fetch):
    folder = archive / today.isoformat()
    folder.mkdir(exist_ok=True, parents=True)
    path = folder / "direct.json"
    result = read(path) if path.exists() else None
    if result is None or incomplete(result):
        earlier = sorted(p for p in archive.glob("????-??-??/direct.json")
                         if p.parent.name < folder.name)
        prior = read(earlier[-1]) if earlier else {}
        config = read(SOURCES)
        refreshed = collect(config, today, prior, loader)
        if result:
            # A retry must not erase successful notices when a different source goes offline.
            lost = {j["name"] for j in refreshed["jobs"] if j.get("error")}
            if lost:
                urls = {i["url"] for i in refreshed["items"]}
                refreshed["items"].extend(i for i in result["items"]
                                          if lost.intersection(i["from"]) and i["url"] not in urls)
                refreshed["seen"].update(result["seen"])
        result = refreshed
    result["queue"] = list(shortlist(result, read(SOURCES), read(FIELDS)))
    result["summary"] = summary(result)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(result, ensure_ascii=False) + "\n", encoding="utf-8")
    temp.replace(path)
    write_outputs(result, folder)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.archive, dt.datetime.now(dt.timezone.utc).date())
    print(report["summary"])
    if incomplete(report):
        sys.exit("Direct coverage incomplete. Usable notices were saved.")
