import datetime as dt
import json
import subprocess
import unittest
from unittest.mock import patch

import availability

NOW = dt.datetime(2026, 12, 14, 5, tzinfo=dt.timezone.utc)
REPO = "example/review"


def task(number, label=None, **overrides):
    return dict({"title": f"TASK-{number:04}: example", "number": number + 100,
                 "state": "open", "assignees": [], "labels": [{"name": label or "task"}]}, **overrides)


class AvailabilityTest(unittest.TestCase):
    def test_paginated_and_minimal(self):
        pages = [[task(1, body="private draft"), task(2, pull_request={})],
                 [task(3, state="closed"), task(4, "submitted"), task(5, title="missing prefix")]]
        with patch("subprocess.check_output", return_value=json.dumps(pages)) as gh:
            snapshot = availability.collect(REPO, "revision", NOW)
        gh.assert_called_once_with(["gh", "api", "--paginate", "--slurp",
                                    "repos/example/review/issues?labels=task&state=all&per_page=100"])
        self.assertEqual(snapshot["issues"], {
            "TASK-0001": {"number": 101}, "TASK-0003": {"number": 103, "closed": True},
            "TASK-0004": {"number": 104, "submitted": True}})

    def test_only_latest_action_marker_across_pages(self):
        def marker(number, hour, author="github-actions[bot]"):
            return {"issue_url": f"https://api.github.com/repos/{REPO}/issues/{number}",
                    "user": {"login": author}, "body": f"<!-- lease:2026-12-14T{hour}:00:00.000Z extended -->"}
        issues = [[task(1, "leased", assignees=[{"login": "Alice"}]), task(2, "leased"), task(3)]]
        comments = [[marker(101, 19, "someone"), marker(103, 14), marker(101, 13)],
                    [marker(101, 7), marker(102, 10)]]
        with patch("subprocess.check_output", side_effect=[json.dumps(issues), json.dumps(comments)]) as gh:
            result = availability.collect(REPO, "sha", NOW)
        self.assertEqual(gh.call_count, 2)
        self.assertIn("since=2026-12-13T16:00:00Z", gh.call_args.args[0][-1])
        self.assertEqual(result["issues"]["TASK-0001"], {
            "number": 101, "leased": True, "operator": "Alice", "expires": "2026-12-14T13:00:00.000Z"})
        self.assertEqual(result["issues"]["TASK-0002"]["expires"], "2026-12-14T10:00:00.000Z")
        self.assertEqual(result["issues"]["TASK-0003"], {"number": 103})

    def test_api_failure_never_publishes_empty_or_partial_state(self):
        for issues in [[], [task(1), task(1)]]:
            with self.assertRaises(ValueError):
                availability.collect(REPO, "sha", NOW, lambda _: issues)
        with patch("subprocess.check_output", side_effect=[
                json.dumps([[task(1, "leased")]]), subprocess.CalledProcessError(1, "gh")]):
            with self.assertRaises(subprocess.CalledProcessError):
                availability.collect(REPO, "sha", NOW)

    def test_skip_unchanged_sweeps_but_publish_changes_and_heartbeat(self):
        current = availability.collect(REPO, "sha", NOW, lambda _: [task(1)])
        previous = dict(current, as_of=(NOW - dt.timedelta(minutes=30)).isoformat())
        self.assertFalse(availability.changed(previous, current))
        for old in [dict(previous, revision="older"), dict(previous, issues={}),
                    dict(previous, as_of=(NOW - dt.timedelta(hours=4)).isoformat())]:
            self.assertTrue(availability.changed(old, current))
        leased = dict(current, issues={"TASK-0001": {"number": 101, "leased": True}})
        extended = dict(current, issues={"TASK-0001": {"number": 101, "leased": True,
                                                      "expires": "2026-12-14T13:00:00Z"}})
        for before, after in [(current, leased), (leased, extended), (extended, current)]:
            self.assertTrue(availability.changed(before, after))
