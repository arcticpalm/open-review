"""Bounded checks for revised arXiv notices. Keep only bibliographic flags."""
import re
import time
import urllib.error
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from http.client import HTTPException
from urllib.parse import urlsplit

ARXIV = "https://arxiv.org/abs/"
API = "https://export.arxiv.org/api/query"
IDENTIFIER = r"(?:[0-9]{4}\.[0-9]{4,5}|[A-Za-z][A-Za-z.-]*/[0-9]{7})"
WATCH = re.compile(r"(?:arxiv\.org/(?:abs|pdf|html)/|10\.48550/arxiv\.)(" + IDENTIFIER + r")", re.I)
# These phrases are leads only. An author may have withdrawn a single result.
NOTICE = re.compile(r"\b(withdraw\w*|withdrew|retract\w*|errat(?:um|a)|corrigend\w*|"
                    r"expression of concern|correction to|we correct(?:ed)? an error)\b", re.I)
BATCH = 50
MAX_BATCHES = 20
MAX_PAGES = 4


def paced(loader):
    """One connection at a time, including RSS, retries and version checks."""
    last, limited = {}, set()

    def load(url):
        host = urlsplit(url).hostname
        key, delay = {
            "arxiv.org": ("arxiv", 15.1),
            "rss.arxiv.org": ("arxiv", 3.1),
            "export.arxiv.org": ("arxiv", 3.1),
            "api.biorxiv.org": ("rxiv", 1),
            "api.medrxiv.org": ("rxiv", 1),
        }.get(host, (None, 0))
        if key in limited:
            raise urllib.error.HTTPError(url, 429, "Paused after rate limit", {}, None)
        if key in last:
            time.sleep(max(0, delay - (time.monotonic() - last[key])))
        try:
            return loader(url)
        except urllib.error.HTTPError as error:
            if key and error.code == 429:
                limited.add(key)
            raise
        finally:
            if key:
                last[key] = time.monotonic()
    return load


def revision(item, watched):
    guid = re.fullmatch(r"oai:arXiv.org:(" + IDENTIFIER + r")v([1-9][0-9]*)", item["version"])
    if not guid or item["url"] != ARXIV + guid[1]:
        raise ValueError("Invalid arXiv version identity")
    item["versionUrl"] = ARXIV + guid[1] + "v" + guid[2]
    if guid[2] != "1":
        item.update(revision=True, versionStatus="unchecked")
        if guid[1].casefold() in watched:
            item["watched"] = True


def screen(payload, batch):
    """Read exact-version Atom entries. A comment is a lead, never a verdict."""
    if re.search(br"<!DOCTYPE|<!ENTITY", payload, re.I):
        raise ValueError("Unsupported XML")
    root = ET.fromstring(payload)
    if root.tag != "{http://www.w3.org/2005/Atom}feed":
        raise ValueError("Expected arXiv Atom metadata")
    for row in root.findall("{*}entry"):
        url = row.findtext("{*}id", "").strip().replace("http://", "https://", 1)
        if url not in batch or not row.findtext("{*}title"):
            continue
        item = batch[url]
        item["versionStatus"] = "metadata only"
        if any(NOTICE.search(row.findtext("{*}" + key) or "") for key in ("title", "comment", "summary")):
            item["alert"] = "Check version notice"


class VersionPage(HTMLParser):
    """Only an arXiv banner before the title can identify a withdrawal."""
    def __init__(self):
        super().__init__()
        self.url = None
        self.heading = False
        self.banner = []
        self.comment = []
        self.in_comment = False
        self.skip = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta" and a.get("property") == "og:url":
            self.url = a.get("content")
        if tag == "h1" and "title" in (a.get("class") or "").split():
            self.heading = True
        if tag == "td" and "comments" in (a.get("class") or "").split():
            self.in_comment = True
        if tag in ("title", "script", "style"):
            self.skip = True

    def handle_endtag(self, tag):
        if tag == "td":
            self.in_comment = False
        if tag in ("title", "script", "style"):
            self.skip = False

    def handle_data(self, data):
        if not self.skip and not self.heading:
            self.banner.append(data)
        if not self.skip and self.in_comment:
            self.comment.append(data)

    def check(self, item, payload):
        self.feed(payload.decode())
        self.close()
        if self.url != item["versionUrl"] or not self.heading:
            raise ValueError("Version page missing or mismatched")
        item["versionStatus"] = "page checked"
        banner = " ".join(" ".join(self.banner).split())
        if re.search(r"\bThis paper has been withdrawn\b", banner, re.I):
            item["alert"] = "arXiv withdrawal banner"
        elif NOTICE.search(" ".join(self.comment)):
            item["alert"] = "Check version notice"


def check_versions(result, loader, retry=None):
    """Bulk metadata first, then a few targeted version pages. Never fetch PDFs."""
    revisions = [i for i in result["items"] if i.get("versionStatus")]
    if not revisions:
        return
    # Caching is per UTC day. Retry gaps without multiplying the page budget.
    old = {i["versionUrl"]:i for i in (retry or {}).get("items", []) if i.get("versionStatus")}
    for item in revisions:
        saved = old.get(item["versionUrl"])
        if saved:
            for field in ("versionStatus", "alert"):
                if field in saved:
                    item[field] = saved[field]
    checks = result["versionChecks"] = {"errors": []}
    revisions.sort(key=lambda i: (bool(i.get("watched")), bool(i.get("alert"))), reverse=True)
    pending = [i for i in revisions if i["versionStatus"] == "unchecked"]
    blocked = False
    for offset in range(0, min(len(pending), BATCH * MAX_BATCHES), BATCH):
        batch = {i["versionUrl"]:i for i in pending[offset:offset+BATCH]}
        ids = ",".join(url.removeprefix(ARXIV) for url in batch)
        try:
            screen(loader(f"{API}?id_list={ids}&max_results={len(batch)}"), batch)
        except (OSError, HTTPException, ValueError, ET.ParseError, TypeError) as error:
            checks["errors"].append("Metadata · " + reason(error))
            blocked = isinstance(error, urllib.error.HTTPError) and error.code in (403, 429)
            break
        missing = sum(i["versionStatus"] == "unchecked" for i in batch.values())
        if missing:
            checks["errors"].append(f"{missing} exact versions missing from metadata")
            if missing == len(batch):
                break
    if len(pending) > BATCH * MAX_BATCHES:
        checks["errors"].append("Metadata request limit reached")
    # Watchlist entries precede textual hints. Avoid indiscriminate page downloads.
    targets = [i for i in revisions if i.get("watched") or i.get("alert")]
    budget = MAX_PAGES - sum(i.get("versionStatus") == "page checked" for i in old.values())
    if not blocked:
        for item in [i for i in targets if i["versionStatus"] != "page checked"][:max(0, budget)]:
            try:
                VersionPage().check(item, loader(item["versionUrl"]))
            except (OSError, HTTPException, ValueError, AttributeError) as error:
                checks["errors"].append(item["versionUrl"] + " · " + reason(error))
                break
    checks.update(total=len(revisions), pages=sum(i["versionStatus"] == "page checked" for i in revisions),
                  unchecked=sum(i["versionStatus"] == "unchecked" for i in revisions),
                  pending=sum(i["versionStatus"] != "page checked" for i in targets))


def reason(error):
    if isinstance(error, urllib.error.HTTPError):
        return "HTTP " + str(error.code)
    return type(error).__name__
