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


ARXIV = BY_NAME["arXiv Computing"]
MED = BY_NAME["medRxiv"]


def rxiv(cursor, total, rows):
    return json.dumps({"messages":[{"status":"ok", "count":len(rows), "total":str(total),
                                    "cursor":str(cursor)}], "collection":rows}).encode()


def paper(number, version=1, status="PUBLISHAHEADOFPRINT"):
    return {"doi":f"10.1101/2025.06.17.{number}", "version":str(version),
            "date":"2026-12-17", "title":"Same study", "type":status,
            "abstract":"The abstract may remain positive after a withdrawal"}


def arxiv_feed(*ids):
    rows = "".join(f"""<item><title>Same study</title>
        <link>https://arxiv.org/abs/{ident.rsplit("v", 1)[0]}</link>
        <guid>oai:arXiv.org:{ident}</guid><pubDate>Thu, 17 Dec 2026 12:00:00 GMT</pubDate>
        </item>""" for ident in ids)
    return f"<rss><channel>{rows}</channel></rss>".encode()


def atom(*ids, comments=""):
    rows = "".join(f"""<entry><id>http://arxiv.org/abs/{ident}</id>
        <title>Same study</title><arxiv:comment>{comments}</arxiv:comment></entry>""" for ident in ids)
    return (f'<feed xmlns="http://www.w3.org/2005/Atom" '
            f'xmlns:arxiv="http://arxiv.org/schemas/atom">{rows}</feed>').encode()


def page(ident, banner=""):
    return f"""<meta property="og:url" content="https://arxiv.org/abs/{ident}" />
        <script>This paper has been withdrawn</script>
        <div>{banner}</div><h1 class="title mathjax">Title</h1>
        <p>This paper has been withdrawn (quotation).</p>""".encode()


class VersionTests(unittest.TestCase):
    def test_december_29_30_medrxiv_withdrawals_late_pages_and_same_day_versions(self):
        rows = [paper(n) for n in range(64)]
        for i in (35, 61):
            rows[i] = paper(i, 2, "WITHDRAWN")
        rows.extend([paper(1, 2), paper(1, 3)])
        loader = Mock(side_effect=[rxiv(c, 66, rows[c:c+30]) for c in (0,30,60)])
        result = direct.collect([MED], DAY, {}, loader)
        self.assertFalse(direct.incomplete(result))
        self.assertEqual([c.args[0].split("/")[-2] for c in loader.call_args_list], ["0","30","60"])
        self.assertEqual(len(result["items"]), 66)
        self.assertEqual(result["jobs"][0]["pages"], 3)
        queue = list(direct.shortlist(result, [MED], {}))
        self.assertEqual([i["alert"] for i in queue[:2]], ["Feed marks withdrawn"]*2)
        self.assertEqual([i["version"] for i in queue[-2:]], ["2","3"])
        self.assertEqual(len(queue), 7)  # Four changes plus three ordinary notices.
        self.assertIn("www.medrxiv.org/content/10.1101/2025.06.17.1v3", queue[-1]["versionUrl"])
        self.assertNotIn("abstract", str(result))
        # A changed feed status alone, on the same date and version, is news.
        changed = direct.collect([MED], DAY, result, lambda _:rxiv(0,1,[paper(1,3,"WITHDRAWN")]))
        self.assertEqual(changed["items"][0]["alert"], "Feed marks withdrawn")

    def test_partial_pagination_never_reads_as_complete_or_erases_versions(self):
        first = rxiv(0,2,[paper(1)])
        cases = [
            HTTPError("url",429,"busy",{},None), rxiv(1,2,[]), rxiv(0,2,[paper(2)]),
            rxiv(1,3,[paper(2)]), rxiv(1,2,[paper(1)]), rxiv(1,2,[{}]),
        ]
        for broken in cases:
            result = direct.collect([MED], DAY, {}, Mock(side_effect=[first, broken]))
            self.assertTrue(direct.incomplete(result))
            self.assertEqual(result["items"][0]["version"], "1")
        prior = direct.collect([MED], DAY, {}, lambda _:rxiv(0,1,[paper(1,2,"WITHDRAWN")]))
        capped = direct.collect([dict(MED,maxPages=1)], DAY, {}, lambda _:first, retry=prior)
        self.assertTrue(direct.incomplete(capped))
        self.assertEqual({i["version"] for i in capped["items"]}, {"1","2"})
        self.assertFalse(direct.incomplete(direct.collect([MED], DAY, {}, lambda _:rxiv(0,0,[]))))

    def test_december_30_arxiv_replacements_hidden_in_ordinary_titles(self):
        # Preserve the 17 changes even with repeated cross-listings and a page cap.
        ids = [f"2606.{26920+n}v2" for n in range(17)]
        physical = BY_NAME["arXiv Physical Sciences"]
        loader = Mock(side_effect=[
            arxiv_feed(*ids), arxiv_feed(*ids[:4]), atom(*ids, comments="We request withdrawal"),
            page(ids[0], "This paper has been withdrawn by the authors"),
            page(ids[1]), page(ids[2]), page(ids[3])
        ])
        result = direct.collect([ARXIV,physical], DAY, {}, loader)
        self.assertFalse(direct.incomplete(result))
        self.assertEqual(loader.call_count, 7)
        self.assertIn("id_list=2606.26920v2,", loader.call_args_list[2].args[0])
        result["queue"] = list(direct.shortlist(result, CONFIG, {}))
        self.assertEqual(len(result["queue"]), 17)
        self.assertEqual(result["queue"][0]["from"], [ARXIV["name"],physical["name"]])
        self.assertEqual(result["queue"][0]["alert"], "arXiv withdrawal banner")
        self.assertEqual(result["queue"][1]["alert"], "Check version notice")
        self.assertEqual(result["versionChecks"]["pending"], 13)
        self.assertIn("https://arxiv.org/abs/2606.26920v2", direct.digest(result))
        self.assertIn("metadata only", direct.digest(result))
        self.assertIn("13 priority pages outstanding", direct.summary(result))
        again = direct.collect([ARXIV], DAY, {}, lambda _:arxiv_feed(*ids), retry=result)
        self.assertEqual(again["items"][0]["alert"], "arXiv withdrawal banner")
        self.assertEqual(again["versionChecks"]["pages"], 4)

    def test_watchlist_first_and_mismatched_page_unverified(self):
        ids = ["2606.26920v2","2606.26921v2"]
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root) / "2026-12-17"
            folder.mkdir()
            (folder/"direct-review.md").write_text("https://arxiv.org/pdf/2606.26921v1")
            watched = direct.watchlist(Path(root), DAY, {})
        loader = Mock(side_effect=[arxiv_feed(*ids), atom(*ids,comments="I withdraw one figure"),
                                   page("2606.26921v1","This paper has been withdrawn")])
        result = direct.collect([ARXIV], DAY, {}, loader, watched)
        self.assertTrue(direct.incomplete(result))
        self.assertEqual(loader.call_args.args[0], "https://arxiv.org/abs/2606.26921v2")
        self.assertEqual(result["items"][1]["versionStatus"], "metadata only")
        self.assertEqual(result["items"][1]["alert"], "Check version notice")
        self.assertEqual(result["versionChecks"]["pages"], 0)

    def test_rate_limit_missing_versions_and_invalid_guids(self):
        ids = ["2606.26920v2","2606.26921v2"]
        for answer in (HTTPError("url",429,"busy",{},None), atom("2606.26920v1"), b"<html/>"):
            loader = Mock(side_effect=[arxiv_feed(*ids), answer])
            result = direct.collect([ARXIV], DAY, {}, loader)
            self.assertTrue(direct.incomplete(result))
            self.assertEqual(result["versionChecks"]["unchecked"], 2)
            self.assertEqual(len(list(direct.shortlist(result,CONFIG,{}))), 2)
            self.assertEqual(loader.call_count, 2)
        invalid = arxiv_feed(ids[0]).replace(b"26920v2", b"26921v2")
        result = direct.collect([ARXIV], DAY, {}, lambda _:invalid)
        self.assertEqual(result["jobs"][0]["rejected"], 1)
        self.assertEqual(result["items"], [])

    @patch("direct_versions.time.sleep")
    @patch("direct_versions.time.monotonic", return_value=1)
    def test_request_pacing_includes_rss_and_pages(self, monotonic, sleep):
        load = direct.paced(lambda _:None)
        for url in (ARXIV["url"], ARXIV["url"], "https://export.arxiv.org/api/query",
                    "https://arxiv.org/abs/2606.26920v2"):
            load(url)
        self.assertEqual([c.args[0] for c in sleep.call_args_list], [3.1,3.1,15.1])

    def test_partial_withdrawal_is_only_a_signal_even_if_api_is_stale(self):
        ident = "2509.22663v2"
        html = page(ident) + b'<td class="tablecell comments mathjax">Withdraws the simulation results.</td>'
        loader = Mock(side_effect=[arxiv_feed(ident),atom("2509.22663v1"),html])
        result = direct.collect([ARXIV], DAY, {}, loader, {"2509.22663"})
        self.assertTrue(direct.incomplete(result))
        self.assertEqual(result["items"][0]["alert"], "Check version notice")
        self.assertEqual(result["items"][0]["versionStatus"], "page checked")

    def test_hugging_face_does_not_hide_replacement_or_prevent_later_version(self):
        earlier, newer = "2606.26920v2", "2606.26920v3"
        platform = BY_NAME["Hugging Face Papers"]
        unversioned = json.dumps([{"paper":{"id":"2606.26920"}, "title":"Same study",
                                   "publishedAt":"2026-12-17"}]).encode()
        loader = Mock(side_effect=[unversioned,arxiv_feed(earlier),atom(earlier)])
        result = direct.collect([platform,ARXIV], DAY, {}, loader)
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["items"][0]["from"], [ARXIV["name"],platform["name"]])
        self.assertEqual(result["items"][0]["versionStatus"], "metadata only")
        updated = direct.collect([ARXIV], DAY, result, Mock(side_effect=[arxiv_feed(newer),atom(newer)]))
        self.assertEqual(updated["items"][0]["versionUrl"], "https://arxiv.org/abs/" + newer)

    def test_rate_limit_stops_other_arxiv_requests(self):
        loader = Mock(side_effect=HTTPError("url",429,"busy",{},None))
        limited = direct.paced(loader)
        for url in (ARXIV["url"], "https://export.arxiv.org/api/query"):
            with self.assertRaises(HTTPError):
                limited(url)
        self.assertEqual(loader.call_count, 1)

    @patch("direct_versions.BATCH", 1)
    @patch("direct_versions.MAX_BATCHES", 1)
    def test_metadata_budget_and_retry(self):
        ids = ["2606.26920v2", "2606.26921v2"]
        result = direct.collect([ARXIV], DAY, {}, Mock(side_effect=[arxiv_feed(*ids),atom(ids[0])]))
        self.assertTrue(direct.incomplete(result))
        self.assertEqual(result["versionChecks"]["unchecked"], 1)
        loader = Mock(side_effect=[arxiv_feed(*ids),atom(ids[1])])
        saved = direct.collect([ARXIV], DAY, {}, loader, retry=result)
        self.assertNotIn(ids[0], loader.call_args.args[0])
        self.assertFalse(direct.incomplete(saved))
        self.assertEqual(saved["versionChecks"]["unchecked"], 0)

    def test_retry_keeps_version_even_after_rss_rolls(self):
        ident = "2606.26920v2"
        result = direct.collect([ARXIV], DAY, {}, Mock(side_effect=[arxiv_feed(ident),atom()]))
        self.assertTrue(direct.incomplete(result))
        quiet = b"<rss><channel><title>cs</title><lastBuildDate>2026-12-18</lastBuildDate></channel></rss>"
        retry = direct.collect([ARXIV], DAY, {}, Mock(side_effect=[quiet,atom(ident)]), retry=result)
        self.assertFalse(direct.incomplete(retry))
        self.assertEqual(retry["items"][0]["versionStatus"], "metadata only")

    def test_overlapping_pages_preserve_new_withdrawal_flag_and_report_gap(self):
        loader = Mock(side_effect=[rxiv(0,2,[paper(1)]),rxiv(1,2,[paper(1,1,"WITHDRAWN")])])
        result = direct.collect([MED], DAY, {}, loader)
        self.assertTrue(direct.incomplete(result))
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["items"][0]["alert"], "Feed marks withdrawn")
