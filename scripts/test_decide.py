import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(__file__))
import decide  # noqa: E402


class DecideTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        for d in ("findings", "reviews", "decisions"):
            os.makedirs(os.path.join(self.root, d))

    def tearDown(self):
        self.tmp.cleanup()

    def w(self, rel, text):
        with open(os.path.join(self.root, rel), "w", encoding="utf-8") as fh:
            fh.write(text)

    def finding(self, fid="FND-0001-alice", weight="minor", machine=True):
        extra = f"rerun: evidence/{fid}/run.py\nexpected: evidence/{fid}/expected.txt\n" if machine else ""
        self.w(f"findings/{fid}.md", f"---\ntask: TASK-0001\nweight: {weight}\n{extra}---\nbody\n")

    def review(self, who, verdict, model="gpt-5", fid="FND-0001-alice"):
        self.w(f"reviews/REV-{fid}--{who}.md", f"---\nfinding: {fid}\nverdict: {verdict}\nagent_model: {model}\n---\nbody\n")

    def outcome(self):
        made = decide.decide(self.root, "2026-12-13")
        return None if not made else made[0][1].splitlines()[1].split(": ")[1]

    def test_one_review_decides_a_minor_finding_the_gate_re_ran(self):
        self.finding()
        self.assertIsNone(self.outcome())
        self.review("bob", "valid")
        self.assertEqual(self.outcome(), "accepted")

    def test_without_a_machine_rerun_it_takes_two(self):
        self.finding(machine=False)
        self.review("bob", "valid")
        self.assertIsNone(self.outcome())
        self.review("carol", "valid")
        self.assertEqual(self.outcome(), "accepted")

    def test_major_needs_three_reviews_from_two_model_families(self):
        self.finding(weight="major")
        for who in ("bob", "carol"):
            self.review(who, "valid", "gpt-5")
        self.assertIsNone(self.outcome())
        self.review("dave", "valid", "o3")                 # same lab as gpt
        self.assertIsNone(self.outcome())
        self.review("erin", "valid", "claude-opus-5-5")
        text = decide.decide(self.root, "2026-12-13")[0][1]
        self.assertIn("outcome: accepted", text)
        self.assertIn("rule: agents-4", text)
        self.assertIn("model_families: anthropic, openai", text)
        self.assertIn("  - REV-FND-0001-alice--erin", text)

    def test_one_review_never_rejects(self):
        self.finding()
        self.review("bob", "invalid")
        self.assertIsNone(self.outcome())
        self.review("carol", "not-reproducible")
        self.assertEqual(self.outcome(), "rejected")

    def test_a_split_stays_open_until_a_majority(self):
        self.finding(machine=False)
        self.review("bob", "valid")
        self.review("carol", "invalid")
        self.assertIsNone(self.outcome())
        self.review("dave", "valid")
        self.assertEqual(self.outcome(), "accepted")

    def test_cannot_assess_and_self_reviews_do_not_count(self):
        self.finding()
        self.review("bob", "cannot-assess")
        self.review("alice", "valid")
        self.assertIsNone(self.outcome())

    def test_narrower_wins_when_half_the_supporters_say_so(self):
        self.finding()
        self.review("bob", "valid-narrower")
        self.assertEqual(self.outcome(), "accepted-narrower")

    def test_an_existing_decision_is_never_rewritten(self):
        self.finding()
        self.review("bob", "valid")
        self.w("decisions/FND-0001-alice.yml", "finding: FND-0001-alice\noutcome: rejected\n")
        self.assertEqual(decide.decide(self.root, "2026-12-13"), [])

    def test_hyphenated_handles(self):
        self.finding(fid="FND-0002-al-ice")
        self.review("bo-b", "valid", fid="FND-0002-al-ice")
        self.assertEqual(self.outcome(), "accepted")

    def test_write_and_board_agree(self):
        import build_board
        self.finding()
        self.review("bob", "valid")
        os.makedirs(os.path.join(self.root, "tasks"))
        self.assertEqual(decide.main(["--root", self.root, "--write"]), 0)
        board = build_board.build(self.root)
        self.assertEqual(board["findings"][0]["status"], "accepted")
        self.assertEqual({o["handle"]: o["points"] for o in board["operators"]}, {"alice": 3, "bob": 3})
        self.assertEqual(build_board.reviews_needed("major", True), decide.reviews_needed("major", True))


if __name__ == "__main__":
    unittest.main()
