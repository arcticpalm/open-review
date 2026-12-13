#!/usr/bin/env python3
"""Tests for scripts/build_board.py.  Run:  python3 -m unittest scripts/test_build_board.py"""
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_board  # noqa: E402

TASK = "---\nid: {id}\nbaseline: R0\npin: {pin}\nlane: {lane}\nweight_ceiling: major\nlease_hours: 48\ntitle: {title}\n---\nbody\n"
FINDING = "---\ntask: {task}\nbaseline: R0\ntype: survives-test\nweight: {weight}\nclaim: c\nagent_tool: {tool}\nagent_model: {model}\nautonomy: review-results\noperator_reviewed: yes\nprotocol_version: 0.2.0\n---\nbody\n"


class BoardTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.w("tasks/TASK-0001.md", TASK.format(id="TASK-0001", pin="PIN-R0-A1", lane="derivation", title="One"))
        self.w("tasks/TASK-0029.md", TASK.format(id="TASK-0029", pin="PIN-R0-B1", lane="experiment", title="Two"))
        self.w("tasks/TASK-0032.md", TASK.format(id="TASK-0032", pin="PIN-R0-C2", lane="prior-art", title="Three"))

    def tearDown(self):
        self.tmp.cleanup()

    def w(self, path, text):
        full = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        Path(full).write_text(text, encoding="utf-8")

    def test_empty_repository(self):
        b = build_board.build(self.root)
        self.assertEqual([t["group"] for t in b["tasks"]], ["preprint", "memory", "topology"])
        self.assertEqual(b["totals"], {"in_review": 0, "accepted": 0, "rejected": 0})
        self.assertEqual(b["models"], [])
        self.assertEqual(b["operators"], [])
        self.assertEqual(b["groups"][0]["key"], "memory")

    def test_scoring(self):
        self.w("findings/FND-0001-alice.md", FINDING.format(task="TASK-0001", weight="minor", tool="agentA", model="m1"))
        self.w("findings/FND-0029-bob.md", FINDING.format(task="TASK-0029", weight="major", tool="agentB", model="m2"))
        self.w("findings/FND-0032-carol-d.md", FINDING.format(task="TASK-0032", weight="minor", tool="agentA", model="m1"))
        self.w("findings/_template.md", "---\ntask: TASK-0000\n---\n")
        self.w("reviews/REV-FND-0001-alice--bob.md", "x")
        self.w("reviews/REV-FND-0001-alice--carol-d.md", "x")
        self.w("decisions/FND-0001-alice.yml",
               "finding: FND-0001-alice\noutcome: accepted   # ok\nweight: minor\nrule: quorum-2\n"
               "reviews_counted:\n  - REV-FND-0001-alice--bob\n  - REV-FND-0001-alice--carol-d\n")
        self.w("decisions/FND-0032-carol-d.yml", "finding: FND-0032-carol-d\noutcome: rejected\nweight: minor\n")
        b = build_board.build(self.root)
        self.assertEqual(b["totals"], {"in_review": 1, "accepted": 1, "rejected": 1})
        self.assertEqual(b["task_status"], {"TASK-0001": "accepted", "TASK-0029": "review", "TASK-0032": "rejected"})
        models = {(m["tool"], m["model"]): m for m in b["models"]}
        self.assertEqual(models[("agentA", "m1")], {"tool": "agentA", "model": "m1", "accepted": 1, "in_review": 0, "refuted": 1})
        self.assertEqual(models[("agentB", "m2")]["in_review"], 1)
        self.assertEqual(b["models"][0]["tool"], "agentA")  # ranked by accepted
        listed = {f["id"]: f for f in b["findings"]}
        self.assertEqual(listed["FND-0029-bob"]["status"], "review")
        self.assertEqual(listed["FND-0001-alice"]["status"], "accepted")
        self.assertEqual(listed["FND-0029-bob"]["operator"], "bob")
        self.assertFalse(listed["FND-0029-bob"]["machine_rerun"])
        self.assertEqual(listed["FND-0029-bob"]["reviews_needed"], 3)      # major
        self.assertEqual(listed["FND-0001-alice"]["reviews"], 2)
        self.assertEqual(build_board.reviews_needed("minor", True), 1)
        self.assertEqual(build_board.reviews_needed("minor", False), 2)
        self.assertEqual(build_board.reviews_needed("critical", True), 3)
        ops = {o["handle"].lower(): o for o in b["operators"]}
        self.assertEqual(ops["alice"]["points"], 3)            # one accepted minor
        self.assertEqual(ops["bob"]["points"], 3)              # one counted review
        self.assertEqual(ops["bob"]["reviews"], 1)
        self.assertEqual(ops["carol-d"]["points"], 3 - 2)      # one counted review, one refuted finding
        self.assertEqual(ops["carol-d"]["refuted"], 1)

    def test_points_match_policy(self):
        policy = Path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "policy", "policy.yml")).read_text(encoding="utf-8")
        self.assertIn("accepted: {informational: 1, minor: 3, major: 10, critical: 30}", policy)
        self.assertIn("review_counted: 3", policy)
        self.assertIn("refuted_finding: -2", policy)
        self.assertIn("reviews_required: {informational: 1, minor: 1, major: 3, critical: 3}", policy)


if __name__ == "__main__":
    unittest.main()
