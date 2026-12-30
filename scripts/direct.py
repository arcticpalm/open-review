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

from direct_versions import NOTICE, WATCH, check_versions, paced, revision
from monitor import ROOT, CATALOGUE, FIELDS, text, words
from research import TEAMS, history, read, source_id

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


def parse(source, payload, page=None):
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
        if page is not None:
            page.update(data["messages"][0])
        return [(p.get("title"), "https://doi.org/" + str(p.get("doi")), p.get("date"),
                 str(p.get("version")), str(p.get("type", ""))) if isinstance(p, dict) else ()
                for p in data["collection"]]
    raise ValueError("Unsupported response")


def entry(source, row, watched=()):
    title, url, stamp, version = row[:4]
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
    item = {"title": title, "url": url, "date": date.isoformat(),
            "version": version[:240], "from": [source["name"]], "kind": source["kind"]}
    if NOTICE.search(title):
        item["alert"] = "Check headline"
    if host == "rss.arxiv.org":
        revision(item, watched)
    elif source.get("format") == "rxiv":
        if not (re.fullmatch(r"https://doi.org/10\.[0-9]{4,9}/[-._a-zA-Z0-9]+", url)
                and re.fullmatch(r"[1-9][0-9]{0,3}", version)):
            raise ValueError("Missing DOI or version")
        item["versionUrl"] = (f"https://www.{host.removeprefix('api.')}/content/"
                              f"{url.removeprefix('https://doi.org/')}v{version}")
        if version != "1":
            item["revision"] = True
        if row[4].strip().casefold() in ("withdrawn", "retracted"):
            item["alert"] = "Feed marks " + row[4].strip().lower()
    return key, item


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


def retrieve(source, url, loader, page=None):
    for attempt in range(2):
        try:
            rows = parse(source, loader(url), page)
            if not rows and source.get("format", "rss") not in ("rss", "rxiv"):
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


def pages(src, today, loader, job):
    """Advance by the actual returned count. Never follow a feed-supplied URL."""
    if src.get("format") != "rxiv":
        return retrieve(src, job["url"], loader)
    rows, versions = [], set()
    for _ in range(src["maxPages"]):
        cursor, page = len(rows), {}
        url = src["url"].format(start=today-dt.timedelta(days=1), end=today, cursor=cursor)
        batch, error = retrieve(src, url, loader, page)
        if error:
            return rows, f"Cursor {cursor} · {error}"
        job["pages"] = job.get("pages", 0) + 1
        rows.extend(batch)
        if not all(re.fullmatch(r"[0-9]{1,10}", str(page.get(k))) for k in ("cursor", "count", "total")):
            return rows, f"Cursor {cursor} · pagination metadata missing"
        total = job.setdefault("expected", int(page["total"]))
        if (int(page["cursor"]) != cursor or int(page["count"]) != len(batch)
                or total != int(page["total"]) or len(rows) > total):
            return rows, f"Cursor {cursor} · inconsistent pagination"
        for row in batch:
            if not row:
                continue
            version = (row[1].casefold(), row[3])
            if version in versions:
                return rows, f"Cursor {cursor} · duplicate version"
            versions.add(version)
        if len(rows) == total:
            return rows, None
        if not batch:
            return rows, f"Cursor {cursor} · empty page before reported total"
    return rows, "Page limit reached"


def collect(config, today, prior, loader=fetch, watched=(), retry=None):
    if loader is fetch:
        loader = paced(loader)
    cutoff = (today - dt.timedelta(days=30)).isoformat()
    seen = {k:v for k,v in prior.get("seen", {}).items() if v >= cutoff}
    jobs, items = [], {}
    for src in config:
        url = src["url"].format(start=today-dt.timedelta(days=1), end=today, cursor=0)
        job = dict(name=src["name"], kind=src["kind"], url=url, received=0, rejected=0, recent=0)
        jobs.append(job)
        rows, error = pages(src, today, loader, job)
        if error:
            job["error"] = error
        job["received"] = len(rows)
        job["sample"] = bool(src.get("limit") and len(rows) >= src["limit"])
        for row in rows:
            try:
                key, item = entry(src, row, watched)
            except (ValueError, TypeError, AttributeError, OverflowError, IndexError):
                job["rejected"] += 1
                continue
            if not cutoff <= item["date"] <= today.isoformat():
                continue
            job["recent"] += 1
            # Preserve separate status events for the same record on a platform.
            if src.get("events"):
                key += "|" + item["version"] + "|" + item["date"]
            if item.get("versionUrl"):
                # A platform can link to an unversioned arXiv page first.
                if key in items:
                    item["from"].extend(items.pop(key)["from"])
                key += "|" + item["version"]
            if key in items:
                if item.get("alert") and (not items[key].get("alert") or item["alert"].startswith("Feed marks ")):
                    items[key]["alert"] = item["alert"]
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
        if item.get("alert"):
            event += "|" + item["alert"]
        if item.get("related"):
            # Collection membership survives a temporarily missing launch page.
            for link in item["related"]:
                seen[source_id(link) + "|launch|" + item["date"]] = item["date"]
        if item["version"].startswith("collection/") and source_id(item["url"]) + "|launch|" + item["date"] in seen:
            continue
        if event not in seen:
            fresh.append(item)
        seen[event] = item["date"]
    result = {"date": today.isoformat(), "jobs": jobs, "items": fresh, "seen": seen}
    if retry:
        # Same-day retries can straddle changing feed windows. Keep earlier
        # versions in the queue even if a replacement has left the index.
        lost = {j["name"] for j in jobs if j.get("error") or j["rejected"]}
        ids = {(i["url"], i["version"]) for i in fresh}
        fresh.extend(i.copy() for i in retry["items"]
                     if (i.get("versionUrl") or lost.intersection(i["from"]))
                     and (i["url"], i["version"]) not in ids)
        seen.update(retry["seen"])
    check_versions(result, loader, retry)
    return result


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
        # Alerts and watched versions first. Keep potentially hundreds of other
        # replacements together at the end without using ordinary source slots.
        if item.get("alert") in ("arXiv withdrawal banner", "Feed marks withdrawn", "Feed marks retracted"):
            priority = 3
        elif item.get("alert") or item.get("watched"):
            priority = 2
        else:
            priority = -1 if item.get("revision") else 0
        candidates.append(((priority, bool(item.get("related")), item["date"] >= recent, important, score, item["date"]),
                           dict(item, team=team)))
    count = Counter()
    for rank, item in sorted(candidates, key=lambda pair: pair[0], reverse=True):
        name = item["from"][0]
        if rank[0] or by_name[name].get("events") or item["kind"] == "funding":
            yield item
        elif count[name] < 3:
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
    alerts = sum(bool(i.get("alert")) for i in result["items"])
    if alerts:
        line += f" · {alerts} notices to inspect"
    if checks := result.get("versionChecks"):
        metadata = checks["total"] - checks["unchecked"] - checks["pages"]
        line += (f" · arXiv replacements {checks['total']} · {checks['unchecked']} unchecked · {metadata} metadata only"
                 f" · {checks['pages']} version pages read · {checks['pending']} priority pages outstanding")
        if checks["errors"]:
            failures.append("arXiv version checks")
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
        if "expected" in job:
            notes.append(f"{job['pages']} pages · {job['expected']} expected")
        lines.append(f"| [{job['name']}]({job['url']}) | {job['kind']} | {job['received']} | "
                     f"{job['recent']} | {', '.join(notes) or 'Read'} |")
    if checks := result.get("versionChecks"):
        lines += ["", "## arXiv replacements", "",
                  "Metadata alone cannot rule out a withdrawal. Inspect the exact version page. "
                  "A flag may concern one result only. It does not establish misconduct.", ""]
        lines.extend("- " + issue for issue in checks["errors"])
    lines += ["", "## Review queue", ""]
    others = False
    for item in result["queue"]:
        if item.get("revision") and not item.get("alert") and not item.get("watched") and not others:
            lines += ["", "<details><summary>Other revised preprints</summary>", ""]
            others = True
        title = re.sub(r"[][<>*_!\\`]", " ", item["title"])
        source = " + ".join(item["from"])
        related = "".join(f" · [Catalogue](<{link}>)" for link in item.get("related", []))
        link = item.get("versionUrl", item["url"])
        flags = [item.get("alert"), "watched" if item.get("watched") else "",
                 "revision" if item.get("revision") else "", item.get("versionStatus")]
        if item.get("versionUrl"):
            flags.append("v" + link.rsplit("v", 1)[-1])
        label = "".join(flag + " · " for flag in flags if flag)
        lines.append(f"- {label}{item['date']} · {source} · [{title}](<{link}>)"
                     f"{related} · {item['team']}")
    if others:
        lines += ["", "</details>"]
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
    return (any(j.get("error") or j["rejected"] for j in result["jobs"])
            or bool(result.get("versionChecks", {}).get("errors")))


def watchlist(archive, today, prior):
    sources, _ = history(archive, today, read(CATALOGUE))
    # Previous operator reports and catalogue citations matter more than raw feed hits.
    sources.update(i["url"] for i in prior.get("queue", []) if not i.get("revision"))
    for path in sorted(archive.glob("????-??-??/direct-review.md")):
        if path.parent.name < today.isoformat():
            sources.add(path.read_text(encoding="utf-8"))
    return {paper.casefold() for value in sources for paper in WATCH.findall(value)}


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
        result = collect(config, today, prior, loader, watchlist(archive, today, prior), result)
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
