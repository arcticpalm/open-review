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


    def test_operator_alias_does_not_create_quorum_or_an_extra_lab(self):
        from unittest.mock import patch
        self.finding(machine=False)
        votes = [("REV-FND-0001-alice--" + who, "valid", "gpt") for who in ("Bob", "bob")]
        with patch.object(decide, "read_reviews", return_value=votes):
            self.assertIsNone(self.outcome())
            votes.append(("REV-FND-0001-alice--carol", "valid", "claude"))
            text = decide.decide(self.root, "2026-12-13")[0][1]
            self.assertIn("agents-2", text)
            self.assertIn("0 opposing", text)
            votes[1] = (votes[1][0], "invalid", "claude")
            self.assertIsNone(self.outcome())
            self.assertIsNone(decide.judge("major", True, votes))

    def test_board_uses_the_bot_rule_and_does_not_reveal_open_votes(self):
        import build_board
        def status():
            return build_board.build(self.root)["findings"][0]["quorum"]
        self.finding(weight="major")
        self.review("bob", "cannot-assess")
        self.assertEqual(status()["minimum_more"], 3)
        for name in ("carol", "dave", "erin"):
            self.review(name, "valid")
        self.assertIsNone(self.outcome())
        self.assertIn("another model family", status()["reason"])
        self.assertEqual(status()["minimum_more"], 1)
        self.assertNotIn("support", status())
        self.review("frank", "valid", "claude")
        self.assertEqual(status()["minimum_more"], 0)
        self.assertEqual(self.outcome(), "accepted")

    def test_final_status_and_claim_credit_ignore_late_reviews(self):
        import build_board
        from review_debt import review_debt
        self.finding()
        self.review("bob", "valid")
        self.review("carol", "cannot-assess")
        decision, text = decide.decide(self.root, "2026-12-14")[0]
        self.w(decision, text)
        before = build_board.build(self.root)
        self.review("dave", "invalid")  # legacy file or manual merge after finalization
        after = build_board.build(self.root)
        self.assertEqual(before["findings"], after["findings"])
        self.assertEqual(before["operators"], after["operators"])
        f = after["findings"][0]
        self.assertEqual((f["outcome"], f["reviews"], f["reviews_needed"]), ("accepted", 2, 0))
        self.assertEqual(f["quorum"]["substantive"], 1)
        self.assertEqual(f["quorum"]["minimum_more"], 0)
        self.assertEqual(f["quorum"]["reason"], "Final decision recorded")
        for name, credit in (("bob", 1), ("carol", 0), ("dave", 0)):
            self.assertEqual(review_debt(self.root, name)["credited"], credit)

    def test_dissent_earns_claim_credit_before_and_after_decision_but_no_points(self):
        import build_board
        from review_debt import review_debt
        self.finding(machine=False)
        self.review("bo-b", "invalid")
        self.review("carol", "valid")
        self.assertEqual(review_debt(self.root, "BO-B")["credited"], 1)
        self.review("dave", "valid")
        decision, text = decide.decide(self.root, "2026-12-14")[0]
        self.w(decision, text)
        self.assertEqual(review_debt(self.root, "bo-b")["credited"], 1)
        board = build_board.build(self.root)
        self.assertEqual({o["handle"]: o["points"] for o in board["operators"]},
                         {"alice": 3, "carol": 3, "dave": 3})
        self.assertEqual(board["findings"][0]["quorum"]["substantive"], 3)

    def test_older_decision_only_credits_its_recorded_reviewers(self):
        import build_board
        from review_debt import review_debt
        self.finding()
        self.review("bob", "valid")
        self.review("carol", "valid")
        for outcome in ("accepted-narrower", "rejected"):
            self.w("decisions/FND-0001-alice.yaml",
                   f"outcome: {outcome}\nreviews_counted:\n  - REV-FND-0001-alice--bob\n"
                   "unrelated:\n  - REV-FND-0001-alice--carol\n")
            self.assertEqual(decide.decide(self.root, "2026-12-14"), [])
            f = build_board.build(self.root)["findings"][0]
            self.assertEqual(f["decision_file"], "FND-0001-alice.yaml")
            self.assertEqual((f["quorum"]["minimum_more"], f["reviews"]), (0, 1))
            self.assertEqual(review_debt(self.root, "carol")["credited"], 0)
            self.assertEqual(review_debt(self.root, "bob")["credited"], 1)

    def test_split_and_rejection_need_another_review(self):
        for votes in ([("bob", "invalid", "gpt")], [("bob", "invalid", "gpt"), ("eve", "valid", "gpt")]):
            result, progress = decide.evaluate("minor", True, votes)
            self.assertIsNone(result)
            self.assertEqual(progress["minimum_more"], 1)

if __name__ == "__main__":
    unittest.main()
