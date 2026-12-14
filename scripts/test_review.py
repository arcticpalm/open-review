import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import review


class ReproductionTest(unittest.TestCase):
    def test_gate_and_helper_agree_without_creating_a_review(self):
        fid = 'FND-0001-alice'
        with tempfile.TemporaryDirectory() as root, patch.object(review, 'ROOT', root):
            directory = Path(root, 'evidence', fid)
            directory.mkdir(parents=True)
            (directory / 'run.py').touch()
            Path(root, 'findings').mkdir()
            Path(root, 'findings', fid + '.md').write_text(
                f'---\nrerun: evidence/{fid}/run.py\nexpected: evidence/{fid}/out.txt\n---\n')
            Path(root, 'decisions').mkdir()
            Path(root, 'decisions', fid + '.yaml').write_text('outcome: rejected\n')
            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(review.main([fid, '--handle', 'bob', '--tool', 'test', '--model', 'm']), 1)
            self.assertIn('final decision', stdout.getvalue())
            for actual, expected, status in [('197.3269806', '197.3269805', 0), ('0.0', '1.63828462e-47', 1)]:
                (directory / 'out.txt').write_text(expected)
                with patch.object(review, 'run_evidence', return_value=('mock', actual, 0, '')), \
                        contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(review.main([fid, '--inside-container', '--verify-only']), status)
            self.assertFalse(Path(root, 'reviews').exists())
