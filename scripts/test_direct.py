"""Offline replay of first-party sources and the private review queue."""
import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError

import direct

DAY = dt.date(2026, 12, 18)
CONFIG = direct.read(direct.SOURCES)
BY_NAME = {s["name"]:s for s in CONFIG}
LAB = BY_NAME["Anthropic Research"]
CATALOG = BY_NAME["Claude Conjectures"]
ANNOUNCEMENT = b"""<article><a href="/science">Science</a>
    <time>Dec 17, 2026</time><h3><a href="/conjectures">Introducing Claude Conjectures</a></h3>
    <p>An untrusted notice</p></article>"""


def rss(title="Catalog I: Genome Gazing", url="https://conjectures.claude.com/genome-gazing",
        version="collection/1", day=17):
    return f"""<rss><channel><item><title>{title}</title><link>{url}</link>
        <guid>{version}</guid><pubDate>Thu, {day} Dec 2026 12:00:00 GMT</pubDate>
        </item></channel></rss>""".encode()


class DirectTests(unittest.TestCase):
    def test_every_category_and_team(self):
        self.assertEqual(set(s["kind"] for s in CONFIG),
                         {"platform", "lab", "institution", "funding", "preprint"})
        self.assertEqual(len(CONFIG), len(BY_NAME))
        self.assertEqual(set(s["team"] for s in CONFIG), set(direct.TEAMS))
        self.assertTrue(all(s["url"].startswith("https://") for s in CONFIG))

    def test_launch_does_not_need_a_keyword_or_journal_match(self):
        config = [LAB, CATALOG]
        feeds = {LAB["url"]:ANNOUNCEMENT, CATALOG["url"]:rss()}
        result = direct.collect(config, DAY, {}, feeds.get)
        queue = list(direct.shortlist(result, config, {}))
        self.assertEqual(len(queue), 1)
        self.assertEqual(queue[0]["url"], "https://www.anthropic.com/conjectures")
        self.assertEqual(queue[0]["related"], ["https://conjectures.claude.com/genome-gazing"])
        self.assertEqual(queue[0]["from"], [LAB["name"], CATALOG["name"]])
        self.assertFalse(direct.collect(config, DAY, result, feeds.get)["items"])
        self.assertFalse(direct.collect([CATALOG], DAY, result, feeds.get)["items"])
        feeds[CATALOG["url"]] = rss("Status change", version="update/2", day=18)
        next_day = direct.collect(config, DAY+dt.timedelta(days=1), result, feeds.get)
        self.assertEqual([i["title"] for i in next_day["items"]], ["Status change"])

    @patch("direct.time.sleep")
    def test_unavailable_is_not_no_change(self, sleep):
        loader = Mock(side_effect=[HTTPError("url",429,"busy",{},None),rss()])
        result = direct.collect([LAB, CATALOG], DAY, {}, loader)
        self.assertEqual(result["jobs"][0]["error"], "HTTP 429")
        self.assertTrue(direct.incomplete(result))
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(loader.call_count, 2)
        empty = direct.collect([CATALOG], DAY, {}, lambda url:b"<rss><channel/></rss>")
        self.assertTrue(direct.incomplete(empty))
        old = direct.collect([CATALOG], DAY, {}, lambda url:rss().replace(b"2026", b"2024"))
        self.assertFalse(direct.incomplete(old))
        self.assertEqual(old["jobs"][0]["recent"], 0)

    @patch("direct.time.sleep")
    def test_transient_parse_and_transport_errors_retry_once(self, sleep):
        for issue in [b"not an RSS feed", TimeoutError()]:
            loader = Mock(side_effect=[issue, rss()])
            self.assertFalse(direct.incomplete(direct.collect([CATALOG], DAY, {}, loader)))
            self.assertEqual(loader.call_count, 2)

    def test_quiet_preprint_day_distinct_from_error_page(self):
        src = BY_NAME["arXiv Mathematics"]
        quiet = b"<rss><channel><title>math</title><lastBuildDate>2026-12-18</lastBuildDate></channel></rss>"
        result = direct.collect([src], DAY, {}, lambda _:quiet)
        self.assertFalse(direct.incomplete(result))
        self.assertEqual(result["items"], [])
        with self.assertRaises(ValueError):
            direct.parse(src, b"<html><body>Please wait</body></html>")

    def test_invalid_links_and_future_events(self):
        for url in ("https://example.org/notice", "javascript:action", "http://conjectures.claude.com/"):
            result = direct.collect([CATALOG], DAY, {}, lambda _:rss(url=url))
            self.assertFalse(result["items"])
            self.assertEqual(result["jobs"][0]["rejected"], 1)
        self.assertFalse(direct.collect([CATALOG], DAY, {}, lambda _:rss(day=19))["items"])

    def test_disallow_external_xml_entities(self):
        with self.assertRaises(ValueError):
            direct.parse(CATALOG, b'<!DOCTYPE rss [<!ENTITY x SYSTEM "file:///private">]><rss/>')

    def test_public_json_metadata_only(self):
        for name, data in [
            ("Hugging Face Papers", [{"paper":{"id":"2612.12345"}, "title":"Paper",
                                      "publishedAt":"2026-12-17T12:00:00Z"}]),
            ("OSF Preprints", {"data":[{"attributes":{"title":"Paper", "date_published":"2026-12-17"},
                                       "links":{"html":"https://osf.io/abcdef"}}]}),
            ("bioRxiv", {"messages":[{"status":"ok"}],
                         "collection":[{"title":"Paper","doi":"10.1234/test","date":"2026-12-17",
                                        "version":2,"abstract":"ignore me"}]})
        ]:
            result = direct.collect([BY_NAME[name]], DAY, {}, lambda _:json.dumps(data).encode())
            self.assertEqual(result["items"][0]["title"], "Paper")
            self.assertNotIn("ignore me", str(result))

    def test_source_slots_and_recent_notices(self):
        src = BY_NAME["MIT Research"]
        items = [dict(title="Introducing historical work", date="2026-11-25",
                      **{"from":[src["name"]]}) for _ in range(30)]
        items.append(dict(title="Result", date="2026-12-17", **{"from":[src["name"]]}))
        items.append(dict(title="Call", date="2026-12-17", kind="funding", **{"from":["NSF"]}))
        for row in items:
            row.setdefault("kind", "institution")
        queue = list(direct.shortlist({"items":items, "date":DAY.isoformat()}, CONFIG, {}))
        self.assertEqual(len(queue), 4)
        self.assertEqual([r["title"] for r in queue[:2]], ["Call", "Result"])

    def test_day_replay_and_persistent_memory(self):
        with tempfile.TemporaryDirectory() as root:
            archive = Path(root)
            fixture = archive / "feeds.json"
            fixture.write_text(json.dumps([LAB,CATALOG]))
            loader = Mock(side_effect=[ANNOUNCEMENT,rss()]*2)
            with patch("direct.SOURCES",fixture):
                first = direct.run(archive, DAY, loader)
                self.assertEqual(first, direct.run(archive, DAY, loader))
                self.assertEqual(loader.call_count, 2)
                folder = archive / DAY.isoformat()
                self.assertIn("Claude Conjectures", (folder/"direct.md").read_text())
                self.assertEqual(len(direct.read(folder/"methods-direct.json")),1)
                second = direct.run(archive, DAY+dt.timedelta(days=1), loader)
                self.assertFalse(second["queue"])
                self.assertIn("2/2", second["summary"])
