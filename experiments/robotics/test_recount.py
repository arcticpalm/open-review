"""Offline checks using synthetic data and the two shipped artifacts."""

import contextlib
import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from experiments.robotics import recount as r


def archive(papers, records, renames=None):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as z:
        z.writestr("osrr-workflow-test/database/web/papers.json", json.dumps(papers))
        z.writestr("osrr-workflow-test/inbox/replications.csv", "\ufeffvenue,year,repo,paper,url,result,commit\n" + records)
        if renames is not None:
            z.writestr("osrr-workflow-test/3.0/replications_renamed.csv", "venue,year,repo,doi\n" + renames)
        # Even if executed as a standalone script, no archive code should run.
        z.writestr("osrr-workflow-test/setup.py", "raise AssertionError()")
    return zipfile.ZipFile(stream)


PAPER = {"v": "A", "y": 2001, "rf": "Example", "doi": "10.1/a"}
ROW = "A,2001,example,Test,Link,success,abc\n"
KEY = ("A", 2001, "example")


class RecountTests(unittest.TestCase):
    def test_match_census_by_venue_year_and_casefolded_repository(self):
        with archive([PAPER], ROW + ROW.replace("2001", "2002") + ROW.replace("A,", "B,")) as z:
            self.assertEqual(list(r.select(z, "osrr-workflow-test", False)), [KEY])

    def test_renamed_repository_requires_matching_doi_venue_year(self):
        paper = dict(PAPER, rf="renamed")
        with archive([paper], ROW, "A,2001,example,10.1/A\n") as z:
            self.assertEqual(r.select(z, "osrr-workflow-test", False), {})
            self.assertEqual(list(r.select(z, "osrr-workflow-test", True)), [KEY])
        for alias in ["A,2001,example,10.1/b", "B,2001,example,10.1/a", "A,2002,example,10.1/a"]:
            with archive([paper], ROW, alias) as z, self.assertRaisesRegex(ValueError, "DOI"):
                r.select(z, "osrr-workflow-test", True)

    def test_duplicate_keys_and_unknown_outcomes_stop(self):
        for papers, data in [([PAPER, PAPER], ROW), ([PAPER], ROW * 2), ([PAPER], ROW.replace("success", "?"))]:
            with archive(papers, data) as z, self.assertRaises(ValueError):
                r.select(z, "osrr-workflow-test", False)

    def test_identity_conflicts_stop_but_commit_change_is_allowed(self):
        row = {"paper": "Test", "url": "Link", "result": "success", "commit": "abc"}
        for field in ("paper", "url"):
            with self.assertRaisesRegex(ValueError, "Conflicting"):
                r.compare({KEY: row}, {KEY: {**row, field: "changed"}})
        changed = dict(row, commit="def", result="partial")
        result = r.compare({KEY: row}, {KEY: changed})
        self.assertEqual(result["rows"], [[1, 0, 1]])
        self.assertEqual(result["counts"]["transitions"][0][1], 1)

    def test_check_size_and_hash_before_opening_zip(self):
        with tempfile.TemporaryDirectory() as temp, mock.patch.object(zipfile, "ZipFile") as opener:
            path = Path(temp) / "bad.zip"
            path.write_bytes(b"abcd")
            for size in (3, 4, 5):
                release = r.BEFORE._replace(size=size, sha256=hashlib.sha256(b"abc").hexdigest())
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    r.read_release(release, path)
            opener.assert_not_called()

    def test_table_4_does_not_accept_different_totals(self):
        with archive([PAPER], ROW) as z:
            data = z.fp.getvalue()
        release = r.Release("test", "0", len(data), hashlib.sha256(data).hexdigest(), (1, 0, 0, 0, 0), 1)
        with mock.patch("urllib.request.urlopen", side_effect=lambda *a, **kw: io.BytesIO(data)):
            self.assertEqual(list(r.read_release(release)), [KEY])
            with self.assertRaisesRegex(ValueError, "Table 4"):
                r.read_release(release._replace(outcomes=(0, 1, 0, 0, 0)))
            with self.assertRaisesRegex(ValueError, "Table 4"):
                r.read_release(release._replace(repositories=2))

    def test_offline_rebuild_from_anonymous_labels(self):
        browser = json.loads(r.BROWSER.read_bytes())
        self.assertEqual(browser["labels"], list(r.LABELS))
        self.assertEqual(len(browser["rows"]), 953)
        before, after = {}, {}
        for expected, (key, left, right) in enumerate(browser["rows"], start=1):
            self.assertEqual(key, expected)
            self.assertTrue(left is not None or right is not None)
            for sample, value in ((before, left), (after, right)):
                if value is not None:
                    self.assertIs(type(value), int)
                    self.assertIn(value, range(len(r.LABELS)))
                    sample[key] = {"paper": str(key), "url": "test", "result": r.LABELS[value]}
        for sample, release in ((before, r.BEFORE), (after, r.AFTER)):
            totals = tuple(sum(row["result"] == label for row in sample.values()) for label in r.LABELS)
            self.assertEqual(totals, release.outcomes)
        rebuilt = r.compare(before, after)
        self.assertEqual(rebuilt["counts"]["transitions"], [
            [130, 0, 0, 0, 0], [2, 109, 0, 0, 0], [0, 0, 18, 0, 0], [3, 7, 2, 4, 0], [0, 0, 0, 0, 0]
        ])
        self.assertEqual(rebuilt["counts"]["onlyBefore"], {"success": 58, "total": 120})
        self.assertEqual(rebuilt["counts"]["onlyAfter"], {"success": 87, "total": 558})
        for path, data in r.artifacts(rebuilt).items():
            self.assertEqual(path.read_bytes(), data)

    def test_cli_stops_on_stale_artifact(self):
        with tempfile.TemporaryDirectory() as temp, mock.patch.object(r, "read_release", return_value={}), \
                mock.patch.object(r, "COUNTS", Path(temp) / "counts.json"), \
                mock.patch.object(r, "BROWSER", Path(temp) / "robotics.json"), \
                contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            r.main(["--write", "old.zip", "new.zip"])
            r.main(["old.zip", "new.zip"])
            r.BROWSER.write_bytes(b"{}")
            with self.assertRaises(SystemExit) as error:
                r.main(["old.zip", "new.zip"])
            self.assertEqual(error.exception.code, 1)


if __name__ == "__main__":
    unittest.main()
