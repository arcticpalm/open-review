"""Check the same blind recommendations used by research sessions and the board."""
from pathlib import Path
import tempfile
import unittest

from build_board import build
from queue_reviews import queue
from research_session import next_action


class SessionTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.snapshot = {"issues": {}}
        for n in (1, 2, 3, 4, 40):
            tid = f"TASK-{n:04}"
            self.snapshot["issues"][tid] = {"number": n}
            self.write(f"tasks/{tid}.md", id=tid, title="gravity" if n == 2 else "stars",
                       lane="data", pin="LEDGER-1" if n == 2 else "PIN-R0-A")
        self.a = self.finding(1, "ada")
        self.b = self.finding(2, "ben")

    def write(self, path, **fields):
        path = self.root / path
        path.parent.mkdir(exist_ok=True)
        path.write_text("---\n" + "".join(f"{k}: {v}\n" for k, v in fields.items()) + "---\n")

    def finding(self, n, who):
        fid = f"FND-{n:04}-{who}"
        self.write(f"findings/{fid}.md", task=f"TASK-{n:04}", weight="critical")
        return fid

    def vote(self, fid, who, verdict, model="gpt-5"):
        self.write(f"reviews/REV-{fid}--{who}.md", verdict=verdict, agent_model=model)

    def step(self, completed=(), **opts):
        return next_action(self.root, "Cy", "claude", completed, snapshot=self.snapshot, **opts)

    def test_match_blindness_and_independence(self):
        self.vote(self.a, "Other", "invalid")
        self.assertEqual(self.step()["finding"], self.a)
        self.assertTrue(self.step()["adds_needed_family"])
        self.assertEqual(self.step(interest="gravity")["finding"], self.b)
        self.assertEqual(queue(self.root, "OTHER")[0]["finding"], self.b)
        self.assertEqual(queue(self.root, "ADA")[0]["finding"], self.b)
        context = build(self.root)["findings"][0]["review_context"]
        self.assertEqual(context, {"participants": ["other"], "family_gaps": ["openai"], "challenges": 1})
        self.assertNotIn("invalid", str(context))

    def test_alternates_checks_merges_and_stops_at_limit(self):
        self.assertEqual(self.step([self.a])["action"], "stop")
        self.vote(self.a, "cy", "valid")
        self.assertEqual(self.step([self.a])["task"], "TASK-0003")
        mine = self.finding(3, "cy")
        step = self.step([self.a, mine])
        self.assertEqual((step["finding"], step["owed"]), (self.b, 1))
        self.vote(self.b, "cy", "valid")
        self.assertEqual(self.step([self.a, mine, self.b])["task"], "TASK-0004")
        self.assertEqual(self.step([self.a, mine], limit=2)["action"], "stop")
        self.assertEqual(self.step([self.a, self.a])["action"], "stop")

    def test_stops_on_lease_and_skips_closed_submitted_locked_tasks(self):
        self.vote(self.a, "cy", "valid")
        issues = self.snapshot["issues"]
        issues["TASK-0003"].update(leased=True, operator="CY")
        self.assertEqual(self.step([self.a])["action"], "stop")
        issues["TASK-0003"]["operator"] = "other"
        self.assertEqual(self.step([self.a])["task"], "TASK-0004")
        for flag in ("closed", "submitted"):
            issues["TASK-0004"] = {flag: True}
            self.assertEqual(self.step([self.a])["action"], "stop")

    def test_split_panel_needs_family_even_if_other_side_has_it(self):
        self.vote(self.a, "A", "valid")
        self.vote(self.a, "B", "invalid", "claude")
        self.vote(self.a, "C", "valid")
        self.vote(self.a, "D", "valid")
        self.assertTrue(self.step()["adds_needed_family"])
        self.assertEqual(self.step()["finding"], self.a)

    def test_denies_second_review_after_abstaining(self):
        self.vote(self.a, "Cy", "cannot-assess")
        self.assertEqual(self.step()["finding"], self.b)
        self.assertEqual(build(self.root)["findings"][0]["review_context"]["challenges"], 0)
