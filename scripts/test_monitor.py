"""Offline monitor and evidence boundary regressions."""
import datetime as dt
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

import monitor
import research

DAY = dt.date(2026, 12, 17)
FIELDS = research.read(monitor.FIELDS)
DATA = research.read(monitor.CATALOGUE)


def article(query, number):
    return {"title": [f"Independent tests of {query} in the field"], "DOI": f"10.7890/test.{number}",
            "published": {"date-parts": [[2026, 12, 12]]}}


def results(query, start, end):
    n = sum((i+1)*ord(c) for i, c in enumerate(query))
    return [article(query, n)]


def notes():
    return [dict(field=k, status="comparison", title="Comparison", result="Measured separately.",
                 source=f"https://example.org/{i}", date="2026-12", application="Example",
                 use=next(iter(v["watch"])), test="Compare outcomes.", barrier="Cost")
            for i, (k, v) in enumerate(FIELDS.items())]


class MonitorTests(unittest.TestCase):
    def test_every_application_and_topic_rotate(self):
        uses = {a["id"] for d in DATA["discoveries"] for a in d["applications"] if "ratings" in a}
        self.assertEqual(set(FIELDS), {d["field"] for d in DATA["discoveries"] if d["year"] >= 2025})
        jobs = [j for offset in range(7)
                for j in monitor.plan(FIELDS, DATA, DAY+dt.timedelta(days=offset))]
        self.assertEqual({j["use"] for j in jobs}, uses)
        aircraft = next(j for j in jobs if j["use"] == "aircraft")
        self.assertIn("2026-12-09", [e["date"] for e in aircraft["milestones"]])
        self.assertEqual({(j["field"], j["topic"]) for j in jobs},
                         {(k, t) for k, f in FIELDS.items() for t in f["topics"]})
        with self.assertRaises(ValueError):
            list(monitor.plan(dict(list(FIELDS.items())[1:]), DATA, DAY))

    def test_no_partial_matches_reviews_future_invalid_or_old_records(self):
        item = article("salt substitute stroke", 1)
        check = lambda **changes: monitor.candidate({**item, **changes}, "salt substitute stroke",
                                                   DAY-dt.timedelta(days=45), DAY)
        self.assertIsNotNone(check())
        for title in ("Table salt as a buffer substitute in calf studies",
                      "Retraction of salt substitute stroke results", "Salt substitute stroke review"):
            self.assertIsNone(check(title=[title]))
        for parts in ([2026], [2026, 13], [2026, 12, 18], [2026, 10], []):
            self.assertIsNone(check(published={"date-parts": [parts]}))
        self.assertIsNone(check(DOI="https://example.com"))
        self.assertIsNone(check(**{"update-to": [{}]}))

    def test_deduplication_memory_and_retry(self):
        def fetch(query, *_):
            return [article(query, i) for i in range(4)]
        previous = {"seen": {"10.7890/test.3": "2026-12-15", "10.7890/expired": "2025-01-01"}}
        data = dict(DATA, url="https://doi.org/10.7890/test.2")
        scan = monitor.scan(FIELDS, data, DAY, previous, fetch)
        self.assertEqual(len(scan["jobs"]), 48)
        self.assertNotIn("10.7890/expired", scan["seen"])
        self.assertNotIn("10.7890/test.2", scan["seen"])
        self.assertEqual(scan["jobs"][0]["leads"][0]["doi"], "10.7890/test.1")
        self.assertEqual(scan, monitor.scan(FIELDS, data, DAY, scan, fetch))

    @patch("monitor.time.sleep")
    @patch("monitor.urllib.request.urlopen")
    def test_rate_limits_are_bounded(self, opening, sleep):
        opening.side_effect = HTTPError("url", 429, "busy", {"Retry-After":"3"}, None)
        with self.assertRaises(HTTPError):
            monitor.search("topic", DAY, DAY)
        self.assertEqual(opening.call_count, 3)
        sleep.assert_any_call(3)

    def test_failed_scan_cannot_be_reused(self):
        def fail(*_):
            raise TimeoutError()
        with patch("monitor.sys.stderr"):
            scan = monitor.scan(FIELDS, DATA, DAY, fetch=fail)
        self.assertEqual(scan["failed"], 48)
        with self.assertRaises(ValueError):
            monitor.scan(FIELDS, DATA, DAY, scan, results)
        with self.assertRaises(ValueError):
            research.packets(FIELDS, DATA, DAY, scan, [], set())

    def test_packets_track_previous_context_and_dates(self):
        scan = monitor.scan(FIELDS, DATA, DAY, fetch=results)
        first = scan["jobs"][0]
        prev = [{"use":first["use"], "title":"Earlier field result"}]
        known = {research.source_id(first["leads"][0]["url"])}
        groups = research.packets(FIELDS, DATA, DAY, scan, prev, known)
        self.assertEqual([len(g) for g in groups.values()], [6]*4)
        task = groups["science"][0]
        self.assertEqual(task["priorReports"], prev)
        self.assertFalse(task["watchLeads"])
        self.assertTrue(task["baseline"])
        with self.assertRaises(ValueError):
            research.packets(FIELDS, DATA, DAY+dt.timedelta(days=1), scan, [], set())
        scan["jobs"].pop()
        with self.assertRaises(ValueError):
            research.packets(FIELDS, DATA, DAY, scan, [], set())

    def test_fields_alone_cannot_substitute_for_scheduled_watches(self):
        tasks = list(monitor.plan(FIELDS, DATA, DAY))
        research.check_assignments(tasks, FIELDS, DATA, DAY)
        tasks[0]["use"] = ""
        with self.assertRaises(ValueError):
            research.check_assignments(tasks, FIELDS, DATA, DAY)

    def test_research_gate(self):
        rows = notes()
        research.validate(rows, FIELDS, DAY, set())
        for change in [dict(status="accepted"), dict(date="2027"), dict(source="http://bad.test"),
                       dict(source=rows[1]["source"]), dict(use="wrong"), dict(test=""),
                       dict(status="no change"), dict(status="blocked")]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                research.validate([{**rows[0], **change}] + rows[1:], FIELDS, DAY, set())
        with self.assertRaises(ValueError):
            research.validate(rows[1:], FIELDS, DAY, set())
        rows[0].update(status="no change", checked="Sources searched")
        research.validate(rows, FIELDS, DAY, set())

    def test_two_day_cycle_in_private_archive(self):
        with tempfile.TemporaryDirectory() as root, patch("builtins.print"):
            root = Path(root)
            first = None
            for offset in (0, 1):
                day = DAY + dt.timedelta(days=offset)
                folder = root / day.isoformat()
                folder.mkdir()
                scan = monitor.scan(FIELDS, DATA, day, first, results)
                research.save(folder / "scan.json", scan)
                args = ["--archive", str(root), "--date", day.isoformat()]
                with patch("sys.argv", ["research.py", "prepare", *args]):
                    research.main()
                for team in research.TEAMS:
                    tasks = research.read(folder / f"{team}-tasks.json")
                    batch = [dict(field=t["field"], use=t["use"], status="no change",
                                  title="Watch", checked=t["reference"], result="No new source found")
                             for t in tasks]
                    if offset == 0 and team == "science":
                        batch[0].update(status="follow-up", source="https://example.org/news",
                                        date="2026-12-14", application="Monitor", test="Measure",
                                        result="Follow-up report", barrier="Unknown cost")
                    research.save(folder / f"{team}.json", batch)
                with patch("sys.argv", ["research.py", "report", *args]):
                    research.main()
                self.assertIn("Follow-up report", (root / "applications.md").read_text())
                self.assertEqual(len(research.read(folder / "report.json")["records"]), 24)
                first = scan

    def test_dated_reports_are_not_laundered_into_new_progress(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            folder = root / DAY.isoformat()
            folder.mkdir()
            rows = notes()
            rows[0].update(source="https://www.nature.com/articles/s123")
            research.save(folder / "report.json", {"records":rows})
            known, previous = research.history(root, DAY+dt.timedelta(days=1), DATA)
            self.assertIn(research.source_id("https://doi.org/10.1038/s123"), known)
            self.assertEqual(previous, rows)
            with self.assertRaises(ValueError):
                research.validate(rows, FIELDS, DAY, known)
            timeline = research.timeline(root, DATA)
            self.assertIn("**Comparison**", timeline)
            self.assertIn("2026-12-17/report.md", timeline)
