import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from queue_reviews import queue


class QueueTest(unittest.TestCase):
    def test_agent_commands_parse_defaults_and_interest(self):
        script = Path(__file__).with_name("queue_reviews.py")
        for opts in ([], ["--interest", "anomalies"]):
            result = subprocess.check_output([sys.executable, str(script), "--handle", "review-test",
                                              "--model", "gpt", "--json", *opts], text=True)
            self.assertIsInstance(json.loads(result), list)
        session = subprocess.check_output([sys.executable, str(script.with_name("research_session.py")),
                                           "--handle", "review-test", "--model", "gpt", "--limit", "2",
                                           "--completed", "unknown-finding"], text=True)
        self.assertEqual(json.loads(session)["action"], "stop")

    def test_blind_prioritization_and_independence(self):
        with tempfile.TemporaryDirectory() as root:
            def write(name, fields):
                path = Path(root, name)
                path.parent.mkdir(exist_ok=True)
                path.write_text("---\n" + fields + "\n---\n")
            for i in range(1, 6):
                write(f"tasks/TASK-000{i}.md", f"id: TASK-000{i}\nlane: data\ntitle: A test")
                write(f"findings/FND-000{i}-alice.md", f"task: TASK-000{i}\nweight: major")
            write("reviews/REV-FND-0002-alice--bob.md", "verdict: invalid\nagent_model: gpt-5")
            write("reviews/REV-FND-0003-alice--Eve.md", "verdict: cannot-assess\nagent_model: gemini")
            write("decisions/FND-0004-alice.yml", "outcome: accepted")
            for who in ("bob", "carol", "dave"):
                write(f"reviews/REV-FND-0005-alice--{who}.md", "verdict: valid\nagent_model: " + ("claude" if who == "bob" else "o3"))
            self.assertEqual(queue(root, "ALICE"), [])
            rows = queue(root, "eve", "claude")
            self.assertEqual([r["task"] for r in rows], ["TASK-0002", "TASK-0001"])
            self.assertTrue(rows[0]["adds_needed_family"])
            self.assertFalse(queue(root, "eve", "o3")[0]["adds_needed_family"])
            for word in ("bob", "invalid", "gpt-5"):
                self.assertNotIn(word, json.dumps(rows))
