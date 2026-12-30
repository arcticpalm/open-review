#!/usr/bin/env python3
"""Check a small DOI bibliography against Crossref once. No articles are fetched."""

import argparse
import datetime as dt
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from urllib.error import HTTPError
from urllib.parse import quote, unquote, urlencode, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request

LIMIT = 100
MAX_REPLY = 4 << 20
SCHEMA = "open-review/watch-1"


def normalize(value):
    if not isinstance(value, str) or len(value) > 550 or not value.isprintable():
        raise ValueError("Invalid DOI")
    value = re.sub(r"^doi:\s*", "", value.strip(), flags=re.I)
    if value.lower().startswith(("http://", "https://")):
        url = urlsplit(value)
        if url.netloc.lower() not in {"doi.org", "dx.doi.org"} or url.query or url.fragment:
            raise ValueError("Expected a DOI resolver link")
        value = unquote(url.path[1:])
    if (len(value) > 240 or not re.fullmatch(r"10\.[0-9]{4,9}/[-._;()/:A-Za-z0-9]+", value)
            or any(p in ("", ".", "..") for p in value.split("/"))):
        raise ValueError("Unsupported DOI")
    return value.lower()


def bibliography(text):
    result = {}
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        try:
            result[normalize(line.strip())] = None
        except ValueError as exc:
            raise ValueError(f"Invalid or unsupported DOI on line {number}") from exc
    if not 1 <= len(result) <= LIMIT:
        raise ValueError(f"Supply 1 to {LIMIT} distinct DOIs")
    return list(result)


def endpoint(doi):
    return "https://api.crossref.org/works/" + quote(doi, safe="/")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def live_loader(mailto):
    opener = build_opener(NoRedirect())
    query = "?" + urlencode({"mailto": mailto}) if mailto else ""

    def load(doi):
        request = Request(endpoint(doi) + query, headers={
            "User-Agent": "OpenReviewWatch/1.0 (+https://github.com/arcticpalm/open-review)",
            "Accept": "application/json"})
        with opener.open(request, timeout=15) as response:
            data = response.read(MAX_REPLY + 1)
            if response.status != 200 or len(data) > MAX_REPLY:
                raise ValueError("Incomplete or oversized response")
            return json.loads(data)
    return load


def clean(text):
    if not isinstance(text, str):
        raise ValueError("Expected text")
    # Plain-text reports cannot contain terminal control sequences or extra lines.
    text = " ".join(text.split())
    return "".join(c for c in text if c.isprintable())


def notices(message):
    grouped = {}
    for key in ("updated-by", "update-to"):
        items = message.get(key, [])
        if not isinstance(items, list):
            raise ValueError("Malformed updates")
        for item in items:
            kind = clean(item.get("type") or item.get("label") or "").lower()
            related = normalize(item["DOI"]) if item.get("DOI") else ""
            date = clean(item.get("updated", {}).get("date-time", ""))[:10]
            fallback = "" if related else clean(str(item.get("record-id") or date))
            if not kind or not (related or fallback):
                raise ValueError("Incomplete update")
            identity = (key, kind, related, fallback)
            sources, dates = grouped.setdefault(identity, (set(), set()))
            sources.add(clean(item.get("source") or "Crossref"))
            if date:
                dates.add(date)
    return [{"direction": key, "type": kind, "doi": related, "fallback": fallback,
             "sources": sorted(sources), "dates": sorted(dates)}
            for (key, kind, related, fallback), (sources, dates) in sorted(grouped.items())]


def record(payload, doi, stamp):
    message = payload["message"]
    titles = message["title"]
    if (payload["status"] != "ok" or normalize(message["DOI"]) != doi
            or not isinstance(titles, list) or not titles or not clean(titles[0])):
        raise ValueError("Unusable Crossref record")
    return {"asOf": stamp, "title": clean(titles[0]), "notices": notices(message)}


def scan(dois, previous, stamp, load, offline=False):
    rows = {}
    stopped = None
    for i, doi in enumerate(dois):
        old = previous.get(doi)
        row = rows[doi] = {"endpoint": endpoint(doi), "status": "unknown", "lastGood": old}
        if stopped:
            row["error"] = f"Skipped after {stopped}"
            continue
        if i and not offline:
            time.sleep(1.1)
        try:
            new = record(load(doi), doi, stamp)
        except HTTPError as exc:
            row["error"] = f"HTTP {exc.code}"
            if exc.code in (403, 429):
                stopped = row["error"]
        except (OSError, HTTPException):
            row["error"] = "Network failure"
        except (ValueError, KeyError, AttributeError, TypeError, RecursionError):
            row["error"] = "Missing, malformed or mismatched metadata"
        else:
            changes = [f for f in ("title", "notices") if old and old[f] != new[f]]
            row.update(status="changed" if changes else "unchanged" if old else "new",
                       lastGood=new, changes=changes)
            if changes:
                row["previous"] = old
    return {"schema": SCHEMA, "asOf": stamp, "offline": offline, "items": rows}


def describe(record):
    lines = [f"  {record['asOf']}   {record['title']}"]
    for item in record["notices"]:
        direction = "Updated by" if item["direction"] == "updated-by" else "Updates"
        target = endpoint(item["doi"]) if item["doi"] else "No linked DOI, key " + item["fallback"]
        details = ", ".join(item["sources"] + item["dates"])
        lines.append(f"  {direction} ({item['type']})   {target}   [{details}]")
    if not record["notices"]:
        lines.append("  No linked updates returned")
    return lines


def report(snapshot):
    items = snapshot["items"]
    order = ("changed", "unknown", "new", "unchanged")
    counts = {k: sum(row["status"] == k for row in items.values()) for k in order}
    linked = {doi for doi, row in items.items()
              if row["status"] != "unknown" and row["lastGood"]["notices"]}
    heading = "OFFLINE FIXTURE" if snapshot["offline"] else "Crossref bibliography check"
    lines = [f"{heading}   {snapshot['asOf']}",
             f"Coverage {len(items)-counts['unknown']}/{len(items)} usable records",
             "   ".join(f"{counts[k]} {k}" for k in order),
             f"{len(linked)} current records with linked updates (either direction)",
             "Registry links can be incomplete. Read the notices before drawing conclusions.",
             "Metadata alone cannot establish validity, misconduct or full-text availability."]
    for doi, row in sorted(items.items(), key=lambda pair: (order.index(pair[1]["status"]),
                                                           pair[0] not in linked)):
        lines.extend(["", f"{row['status'].upper()}   {doi}   {row['endpoint']}"])
        if row["status"] == "unknown":
            lines.append("  " + row["error"])
            if row["lastGood"]:
                lines.append("  Last successful check only (stale)")
        elif row["status"] == "changed":
            lines.append("  Changed " + ", ".join(row["changes"]))
            lines.append("  Before")
            lines.extend(describe(row["previous"]))
            lines.append("  Now")
        if row["lastGood"]:
            lines.extend(describe(row["lastGood"]))
    return "\n".join(lines) + "\n"


def history(folder, prefix, dois):
    # Find the last good record even for a DOI dropped and later added again.
    previous = {}
    for path in sorted(folder.glob(prefix + "-*.json"), reverse=True):
        snapshot = json.loads(path.read_text(encoding="utf-8"))
        if snapshot["schema"] != SCHEMA or snapshot["offline"] != (prefix == "fixture"):
            raise ValueError("Unexpected snapshot type")
        for doi in set(dois) - previous.keys():
            row = snapshot["items"].get(doi)
            if row and row["lastGood"]:
                previous[doi] = row["lastGood"]
        if len(previous) == len(dois):
            break
    return previous


def save(path, text):
    # A partial file must never become the baseline for the next check.
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False) as f:
        try:
            f.write(text)
            f.close()
            os.replace(f.name, path)
        finally:
            Path(f.name).unlink(missing_ok=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bibliography", type=Path, help="One DOI or DOI resolver URL per line")
    parser.add_argument("--out", type=Path, required=True, help="Private history directory")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--mailto", help="Optional contact email sent to Crossref")
    source.add_argument("--fixture", type=Path, help="Use a local DOI-to-response JSON map offline")
    args = parser.parse_args(argv)
    if args.mailto and not re.fullmatch(r"[^@\s]+@[^@\s]+", args.mailto):
        parser.error("Supply a contact email or omit --mailto")
    try:
        dois = bibliography(args.bibliography.read_text(encoding="utf-8-sig"))
        prefix = "fixture" if args.fixture else "watch"
        args.out.mkdir(mode=0o700, parents=True, exist_ok=True)
        previous = history(args.out, prefix, dois)
        if args.fixture:
            data = json.loads(args.fixture.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                raise ValueError("Expected a DOI-to-response map")
            load = data.get
        else:
            load = live_loader(args.mailto)
        now = dt.datetime.now(dt.timezone.utc)
        stamp = now.isoformat(timespec="microseconds").replace("+00:00", "Z")
        name = prefix + "-" + now.strftime("%Y%m%dT%H%M%S%fZ")
        result = scan(dois, previous, stamp, load, bool(args.fixture))
        summary = report(result)
        save(args.out / (name + ".txt"), summary)
        save(args.out / (name + ".json"), json.dumps(result, indent=2) + "\n")
        print(summary, end="")
        return int(any(row["status"] == "unknown" for row in result["items"].values()))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError) as exc:
        parser.error(f"Cannot run watch: {exc}")


if __name__ == "__main__":
    sys.exit(main())
