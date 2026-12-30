"""Offline bibliography runs and simulated Crossref responses."""
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

import watch_dois as watch

PAPER = "10.1234/study"
NOTICE = "10.1234/notice"


def response(doi=PAPER, title="Example title", **links):
    return {"status": "ok", "message": {"DOI": doi, "title": [title], **links}}


def link(doi=NOTICE, source="publisher", date="2024-04-01"):
    return {"DOI": doi, "type": "retraction", "source": source,
            "updated": {"date-time": date + "T00:00:00Z"}}


class WatchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.inputs = self.folder / "papers.txt"
        self.inputs.write_text(PAPER + "\n" + NOTICE)
        self.out = self.folder / "results"
        self.fixture = self.folder / "test.json"

    def dry(self, payload, status=0):
        self.fixture.write_text(json.dumps(payload))
        with patch("watch_dois.live_loader", side_effect=AssertionError("No network")), \
             patch("sys.stdout", new_callable=io.StringIO) as output:
            code = watch.main([str(self.inputs), "--fixture", str(self.fixture), "--out", str(self.out)])
        self.assertEqual(code, status)
        text = output.getvalue()
        path = sorted(self.out.glob("fixture-*.json"))[-1]
        self.assertEqual(path.with_suffix(".txt").read_text(), text)
        self.assertIn("OFFLINE FIXTURE", text)
        return json.loads(path.read_text())["items"], text

    def test_normalize_deduplicate_and_bound(self):
        lines = "# list\n\nDOI: 10.1234/Study\nhttps://dx.doi.org/10.1234/stu%64y\n" + NOTICE
        self.assertEqual(watch.bibliography(lines), [PAPER, NOTICE])
        for value in ("", "https://not-doi.org/10.1234/test", "https://doi.org@other.org/" + PAPER,
                      "https://doi.org:42/" + PAPER, "https://doi.org/" + PAPER + "?secret=1",
                      "https://doi.org/10.1234/%2E%2E/escape", "10.1234/../bad", "doi: X",
                      "file:///tmp/x", "10.1234/name#x", "10.1234/abc\nBad line",
                      "\n".join(PAPER + str(i) for i in range(watch.LIMIT + 1))):
            with self.subTest(value=value), self.assertRaises(ValueError):
                watch.bibliography(value)

    def test_realistic_notices_both_directions_and_source_order(self):
        links = [link(), link(), link(NOTICE.upper(), "retraction-watch", "2024-04-02")]
        paper = response(**{"updated-by": links})
        notice = response(NOTICE, "Retraction notice", **{"update-to": [link(PAPER)]})
        rows, text = self.dry({PAPER: paper, NOTICE: notice})
        self.assertIn("Updated by (retraction)   " + watch.endpoint(NOTICE), text)
        self.assertIn("Updates (retraction)   " + watch.endpoint(PAPER), text)
        self.assertIn("Coverage 2/2", text)
        self.assertIn("2 current records with linked updates", text)
        updates = rows[PAPER]["lastGood"]["notices"]
        self.assertEqual(len(updates), 1)
        self.assertEqual(updates[0]["sources"], ["publisher", "retraction-watch"])
        self.assertEqual(updates[0]["dates"], ["2024-04-01", "2024-04-02"])
        links.reverse()
        rows, text = self.dry({PAPER: paper, NOTICE: notice})
        self.assertIn("2 unchanged", text)

    def test_changed_title_notice_added_then_removed_across_failures(self):
        rows, _ = self.dry({PAPER: response(), NOTICE: response(NOTICE)})
        baseline = rows[PAPER]["lastGood"]
        rows, text = self.dry({NOTICE: response(NOTICE)}, 1)
        self.assertEqual(rows[PAPER]["status"], "unknown")
        self.assertEqual(rows[PAPER]["lastGood"], baseline)
        self.assertIn("Coverage 1/2", text)
        self.assertIn("stale", text)
        updated = response(title="New title", **{"updated-by": [link()]})
        rows, text = self.dry({PAPER: updated, NOTICE: response(NOTICE)})
        self.assertEqual(rows[PAPER]["previous"], baseline)
        self.assertEqual(rows[PAPER]["changes"], ["title", "notices"])
        self.assertIn("1 changed", text)
        self.assertIn("Example title", text)
        self.assertIn("New title", text)
        self.inputs.write_text(NOTICE)
        self.dry({NOTICE: response(NOTICE)})
        self.inputs.write_text(PAPER)
        rows, _ = self.dry({PAPER: response(title="New title")})
        self.assertEqual(rows[PAPER]["changes"], ["notices"])
        self.assertEqual(len(list(self.out.glob("fixture-*.json"))), 5)
        self.assertEqual(watch.history(self.out, "watch", [PAPER]), {})

    def test_incomplete_metadata_never_turns_into_no_notices(self):
        good = watch.record(response(**{"updated-by": [link()]}), PAPER, "day one")
        for value in (response(NOTICE), {}, {"status": "error"}, response(title=" "),
                      response(**{"updated-by": None}), response(**{"update-to": [{}]}),
                      response(**{"updated-by": [link("https://other.org/" + NOTICE)]})):
            with self.subTest(payload=value):
                snapshot = watch.scan([PAPER], {PAPER: good}, "day two", lambda _: value)
                row = snapshot["items"][PAPER]
                self.assertEqual(row["status"], "unknown")
                self.assertEqual(row["lastGood"], good)

    @patch("watch_dois.time.sleep")
    def test_backoff_and_unavailable_rows(self, sleep):
        load = Mock(side_effect=[TimeoutError(), HTTPError("u", 429, "slow", {}, None)])
        snapshot = watch.scan([PAPER, NOTICE, "10.1234/another"], {}, "today", load)
        sleep.assert_called_once_with(1.1)
        self.assertEqual(load.call_count, 2)
        self.assertIn("Coverage 0/3", watch.report(snapshot))
        self.assertIn("Skipped after HTTP 429", watch.report(snapshot))

    def test_404_mismatch_and_sensitive_contact(self):
        load = Mock(side_effect=HTTPError("u", 404, "missing", {}, None))
        with patch("watch_dois.live_loader", return_value=load), patch("sys.stdout", new_callable=io.StringIO):
            self.inputs.write_text(PAPER)
            self.assertEqual(watch.main([str(self.inputs), "--out", str(self.out),
                                         "--mailto", "group@example.org"]), 1)
        for path in self.out.iterdir():
            self.assertNotIn("group@example.org", path.read_text())
            self.assertIn("HTTP 404", path.read_text())

    @patch("watch_dois.build_opener")
    def test_restricted_registry_and_report_text(self, opener):
        reply = opener.return_value.open.return_value.__enter__.return_value
        reply.status = 200
        reply.read.return_value = json.dumps(response(title="A\x1b\nB")).encode()
        out = watch.scan([PAPER], {}, "today", watch.live_loader("group@example.org"))
        request = opener.return_value.open.call_args.args[0]
        self.assertEqual(request.full_url, watch.endpoint(PAPER) + "?mailto=group%40example.org")
        self.assertIsNone(opener.call_args.args[0].redirect_request())
        self.assertNotIn("\x1b", watch.report(out))
        self.assertNotIn("group@example.org", json.dumps(out))
        self.assertIn("A B", watch.report(out))


if __name__ == "__main__":
    unittest.main()
