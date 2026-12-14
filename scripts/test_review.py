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


class FirstContributionTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.fid = 'FND-0001-alice'
        for folder in ('findings', 'tasks', 'reviews', 'decisions', 'evidence/' + self.fid):
            (self.root / folder).mkdir(parents=True)
        evidence = self.root / 'evidence' / self.fid
        (evidence / 'run.py').write_text('print(42)')
        (evidence / 'out.txt').write_text('42')
        (self.root / 'tasks/TASK-0001.md').write_text('---\nid: TASK-0001\nlane: data\ntitle: Test\n---\n')
        (self.root / 'findings' / (self.fid + '.md')).write_text(
            f'---\ntask: TASK-0001\nweight: minor\nrerun: evidence/{self.fid}/run.py\nexpected: evidence/{self.fid}/out.txt\n---\n')
        self.args = ['--handle', 'bob', '--tool', 'simulation', '--model', 'gpt-5']
        self.path = self.root / 'reviews' / f'REV-{self.fid}--bob.md'

    def invoke(self, *args):
        with patch.object(review, 'ROOT', str(self.root)), contextlib.redirect_stdout(io.StringIO()) as output:
            status = review.main([self.fid, *args])
        return status, output.getvalue()

    @patch.object(review.shutil, 'which', return_value=None)
    def test_no_docker_recommends_only_usable_options(self, _):
        status, message = self.invoke('--verify-only')
        self.assertEqual(status, 1)
        self.assertNotIn('--use-ci', message)
        self.assertIn('start Docker', message)
        self.assertIn('--use-ci', self.invoke(*self.args)[1])
        self.assertEqual(self.invoke(*self.args, '--use-ci')[0], 0)
        self.assertIn('reran: ci', self.path.read_text())

    @patch.object(review.shutil, 'which', return_value='docker')
    def test_setup_failures_do_not_record_a_rerun(self, _):
        import subprocess
        for error in (subprocess.CalledProcessError(1, 'docker'), subprocess.TimeoutExpired('docker', 10)):
            with patch.object(review, 'run_evidence', side_effect=error):
                status, message = self.invoke(*self.args)
                self.assertEqual(status, 1)
                self.assertIn('No review was written', message)
        for result in [(None, '', 1, 'data unavailable'), ('docker', '', 125, 'daemon stopped')]:
            with patch.object(review, 'run_evidence', return_value=result):
                self.assertEqual(self.invoke(*self.args)[0], 1)
        self.assertFalse(self.path.exists())

    @patch.object(review, 'run_evidence', return_value=('mock', '42', 0, ''))
    def test_private_check_to_draft_to_decision(self, _):
        import build_board
        import decide
        import queue_reviews
        status, message = self.invoke('--inside-container', '--verify-only')
        self.assertEqual(status, 0)
        self.assertIn('queue_reviews.py', message)
        self.assertFalse(self.path.exists())
        self.assertTrue(queue_reviews.queue(str(self.root), 'bob'))
        self.assertFalse(queue_reviews.queue(str(self.root), 'ALICE'))
        status, message = self.invoke('--inside-container', *self.args)
        self.assertEqual(status, 0)
        self.assertIn('Wait for explicit approval', message)
        self.assertIn('clean upstream main', message)
        draft = self.path.read_text()
        self.assertIn('operator_reviewed: no', draft)
        self.assertIn('verdict: <', draft)
        self.assertFalse(queue_reviews.queue(str(self.root), 'bob'))
        self.assertEqual(self.invoke('--inside-container', *self.args)[0], 1)
        self.assertEqual(self.path.read_text(), draft)
        # Simulate a reviewed, approved submission. The tool never fills the verdict.
        lines = ['verdict: valid' if s.startswith('verdict:') else
                 'The fixture prints the target value on the isolated run.' if s.startswith('<Replace') else s
                 for s in draft.splitlines()]
        self.path.write_text('\n'.join(lines).replace('operator_reviewed: no', 'operator_reviewed: yes'))
        errors = []
        review.check.check_review(self.path.relative_to(self.root).as_posix(), str(self.root), errors, 'bob')
        self.assertEqual(errors, [])
        decision, body = decide.decide(str(self.root), '2026-12-14')[0]
        Path(decision).write_text(body)
        board = build_board.build(str(self.root))
        self.assertEqual(board['findings'][0]['outcome'], 'accepted')
        reviewer = next(op for op in board['operators'] if op['handle'] == 'bob')
        self.assertEqual((reviewer['points'], reviewer['reviews']), (3, 1))
