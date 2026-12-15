"""Exercise the seed demonstration and the independent ledger side by side."""
from pathlib import Path
import shutil
import tempfile
import unittest

import build_board
import decide
import queue_reviews
import review
import review_debt


ROOT = Path(__file__).resolve().parents[1]
FID = "FND-0021-arcticpalm"
DAY = "2026-12-15"


class SeedReviewsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in ("findings", "tasks", "reviews", "decisions"):
            (self.root / name).mkdir()
        self.finding = Path("findings", FID + ".md")
        for path in [self.finding, Path("tasks/TASK-0021.md")]:
            shutil.copy(ROOT / path, self.root / path)
        self.seed = Path("seed-reviews", FID)
        self.report = self.seed / "review.md"
        shutil.copytree(ROOT / self.seed, self.root / self.seed)

    def gate(self, author="arcticpalm"):
        return review.check.check([self.report.as_posix()], self.root, author)

    def vote(self, user, verdict, model="claude-opus"):
        path = self.root / "reviews" / f"REV-{FID}--{user}.md"
        path.write_text(f"---\nfinding: {FID}\nverdict: {verdict}\nagent_model: {model}\n---\n")
        return path

    def record(self):
        [(path, body)] = decide.decide(self.root, DAY)
        self.assertNotIn("--arcticpalm", body)
        self.assertNotIn("GPT-6", body)
        Path(path).write_text(body)
        return build_board.build(self.root)

    def test_display_only_and_blind_queue(self):
        self.assertEqual(self.gate(), [])
        seeded = build_board.build(self.root)
        finding = seeded["findings"][0]
        seed = finding.pop("seed_review")
        self.assertEqual((seed["operator"], seed["tool"], seed["model"]), ("arcticpalm", "Codex", "GPT-6"))
        self.assertEqual((finding["status"], finding["reviews"], finding["quorum"]["minimum_more"]),
                         ("review", 0, 1))
        self.assertEqual(decide.decide(self.root, DAY), [])
        self.assertEqual(queue_reviews.queue(self.root, "ARCTICPALM"), [])
        queue = queue_reviews.queue(self.root, "outside")
        self.assertEqual(queue[0]["finding"], FID)
        self.assertNotIn(seed["changed"], str(queue))
        debt = review_debt.review_debt(self.root, "arcticpalm")
        self.assertEqual(debt["credited"], 0)
        (self.root / self.seed).rename(self.root / "without")
        plain = build_board.build(self.root)
        for board in (plain, seeded):
            board.pop("generated")
        self.assertEqual(plain, seeded)
        self.assertEqual(queue_reviews.queue(self.root, "outside"), queue)
        self.assertEqual(review_debt.review_debt(self.root, "arcticpalm"), debt)

    def test_only_a_real_vote_can_accept_and_score(self):
        self.vote("outside", "valid")
        board = self.record()
        self.assertIn("seed_review", board["findings"][0])
        self.assertEqual(board["task_status"]["TASK-0021"], "accepted")
        self.assertEqual({r["handle"]: (r["points"], r["reviews"]) for r in board["operators"]},
                         {"arcticpalm": (3, 0), "outside": (3, 1)})

    def test_rejection_still_needs_two_outside_votes(self):
        self.vote("alice", "invalid")
        self.assertFalse(decide.decide(self.root, DAY))
        self.vote("bob", "invalid")
        board = self.record()
        self.assertEqual(board["task_status"]["TASK-0021"], "rejected")
        self.assertEqual({r["handle"]: r["points"] for r in board["operators"]},
                         {"arcticpalm": -2, "alice": 3, "bob": 3})

    def test_seed_cannot_supply_missing_family_or_panel_member(self):
        path = self.root / self.finding
        path.write_text(path.read_text().replace("weight: minor", "weight: major"))
        for who in ("alice", "bob", "carol"):
            self.vote(who, "valid")
        self.assertEqual(decide.decide(self.root, DAY), [])
        row = build_board.build(self.root)["findings"][0]
        self.assertEqual(row["reviews"], 3)
        self.assertEqual(row["review_context"]["family_gaps"], ["anthropic"])
        self.vote("dave", "valid", "gemini")
        self.assertEqual(self.record()["findings"][0]["reviews"], 4)

    def test_seed_gate_rejects_false_attribution_and_unknown_or_same_lab(self):
        self.assertIn("founder", str(self.gate("bob")))
        path = self.root / self.report
        original = path.read_text()
        for old, new in [("GPT-6", "CLAUDE-sonnet"), ("GPT-6", "unlisted-model"),
                         ("GPT-6", "gptfake"), ("operator: arcticpalm", "operator: bob"),
                         (FID, "FND-0022-arcticpalm"), ("reran: yes", "reran: no"),
                         ("reran: yes", "reran: yes\nverdict: valid"), ("## What changed", "## Empty")]:
            with self.subTest(change=new):
                path.write_text(original.replace(old, new))
                self.assertTrue(self.gate())
                with self.assertRaises(ValueError):
                    build_board.build(self.root)
        path.write_text(original)
        finding = self.root / self.finding
        data = finding.read_text()
        for model in ("o3", "Codex", "unknown"):
            finding.write_text(data.replace("claude-fable-5-2", model))
            self.assertTrue(self.gate())

    def test_seed_path_never_permits_an_ordinary_self_vote(self):
        path = self.vote("ARCTICPALM", "valid", "GPT-6")
        errors = review.check.check([path.relative_to(self.root).as_posix()], self.root, "arcticpalm")
        self.assertIn("your own operator", str(errors))
        self.assertFalse(decide.read_reviews(self.root, FID))
        self.assertFalse(decide.decide(self.root, DAY))
