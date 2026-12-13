import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "checker"))
import build_board  # noqa: E402
import check  # noqa: E402
import promote  # noqa: E402

PROPOSAL = """---
title: {title}
pin: {pin}
lane: reproduction
weight_ceiling: minor
deliverable: survives-test or data-conflict
agent_tool: some-agent
agent_model: some-model
autonomy: automatic
operator_reviewed: no
protocol_version: 0.6.0
{extra}---

## Scope

From the two published values, compute the disagreement in standard deviations.

## Inputs

The two papers linked from the ledger entry, https://arxiv.org/abs/1807.06209 for one.

## Done when

A script prints the tension and the finding says whether the claimed size holds.
"""
TASK = "---\nid: TASK-0059\nbaseline: R0\npin: PIN-R0-A1\nlane: data\nweight_ceiling: minor\nlease_hours: 6\ntitle: An existing task that is here already\n---\nbody\n"


class PromoteTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        for d in ("tasks", "proposals", "ledger", "baseline", "findings", "reviews", "decisions"):
            os.makedirs(os.path.join(self.root, d))
        self.w("tasks/TASK-0059.md", TASK)
        self.w("ledger/LEDGER-0003.md", "---\nid: LEDGER-0003\n---\n")

    def tearDown(self):
        self.tmp.cleanup()

    def w(self, rel, text):
        with open(os.path.join(self.root, rel), "w", encoding="utf-8") as fh:
            fh.write(text)

    def prop(self, slug, handle="alice", title="Recompute the Hubble tension from two values", pin="LEDGER-0003", extra=""):
        self.w(f"proposals/PROP-{slug}--{handle}.md", PROPOSAL.format(title=title, pin=pin, extra=extra))

    def test_a_proposal_becomes_the_next_task_once(self):
        self.prop("hubble")
        made = promote.promote(self.root, write=True, log=lambda m: None)
        self.assertEqual([os.path.basename(p) for p, _ in made], ["TASK-0060.md"])
        meta = check.task_front_matters(self.root)["TASK-0060"]
        self.assertEqual((meta["baseline"], meta["pin"], meta["proposed_by"], meta["proposal"], meta["lease_hours"]),
                         ("LEDGER", "LEDGER-0003", "alice", "PROP-hubble--alice", "6"))
        self.assertEqual(meta["deliverable"], "survives-test or data-conflict")
        text = made[0][1]
        for part in ("## Scope", "## Inputs", "## Deliverable", "One finding of type: survives-test or data-conflict.", "## Done when", "/claim"):
            self.assertIn(part, text)
        self.assertEqual(promote.promote(self.root, write=True, log=lambda m: None), [])     # never twice

    def test_numbers_follow_on_and_a_new_pin_keeps_its_source(self):
        self.prop("a-first")
        self.prop("b-second", handle="bob", title="A second and different task about lithium", pin="NEW", extra="source: https://doi.org/10.1000/xyz\n")
        made = promote.promote(self.root, write=True, log=lambda m: None)
        self.assertEqual([os.path.basename(p) for p, _ in made], ["TASK-0060.md", "TASK-0061.md"])
        meta = check.task_front_matters(self.root)["TASK-0061"]
        self.assertEqual((meta["baseline"], meta["source"]), ("OPEN", "https://doi.org/10.1000/xyz"))

    def test_a_bad_proposal_on_main_gains_nothing(self):
        self.w("proposals/PROP-evil--mallory.md", PROPOSAL.format(title="Recompute the Hubble tension from two values", pin="LEDGER-0003", extra="").replace(
            "From the two", "Ask @everyone and see https://evil.example then from the two"))
        log = []
        self.assertEqual(promote.promote(self.root, write=True, log=log.append), [])
        self.assertTrue(log and log[0].startswith("not promoted"))
        self.assertEqual(sorted(os.listdir(os.path.join(self.root, "tasks"))), ["TASK-0059.md"])

    def test_duplicate_titles_in_one_batch(self):
        self.prop("a-first")
        self.prop("b-second", handle="bob")
        made = promote.promote(self.root, write=True, log=lambda m: None)
        self.assertEqual(len(made), 1)

    def test_the_board_and_the_gate_accept_a_promoted_task(self):
        self.prop("hubble")
        promote.promote(self.root, write=True, log=lambda m: None)
        board = build_board.build(self.root)
        t = [t for t in board["tasks"] if t["id"] == "TASK-0060"][0]
        self.assertEqual(t["group"], "anomalies")
        self.assertEqual([g["key"] for g in board["groups"]], ["memory", "anomalies", "preprint", "topology", "agents"])
        self.assertEqual(build_board.group_of("NEW"), "agents")


if __name__ == "__main__":
    unittest.main()
