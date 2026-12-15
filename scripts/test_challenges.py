"""Exercise the real mission briefs in disposable boards. Never submit a contribution."""
import contextlib
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import build_board
import decide
import queue_reviews
import research_session
import review

ROOT = Path(__file__).resolve().parents[1]
check = review.check


class MissionTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name in ('tasks', 'findings', 'reviews', 'decisions', 'evidence'):
            (self.root / name).mkdir()
        self.tasks = {}
        for i in range(85, 95):
            tid = f'TASK-{i:04d}'
            path = Path('tasks', tid + '.md')
            shutil.copy(ROOT / path, self.root / path)
            meta, text = check.front_matter((ROOT / path).read_text())
            self.assertEqual(meta['id'], tid)
            self.assertTrue(check.section_text(text, 'Independent check'))
            self.tasks[tid] = meta['mission']

    def submit(self, tid):
        self.fid = 'FND-' + tid[5:] + '-alice'
        self.folder = self.root / 'evidence' / self.fid
        self.folder.mkdir()
        source = ROOT / 'challenges' / (tid + '.json')
        shutil.copy(source, self.folder / 'inputs.json')
        (self.folder / 'run.py').write_text("import json\nprint(len(json.load(open('inputs.json'))))")
        (self.folder / 'expected.txt').write_text(str(len(json.loads(source.read_text()))))
        self.path = f'findings/{self.fid}.md'
        (self.root / self.path).write_text(f"""---
task: {tid}
baseline: OPEN
type: search-result
weight: minor
claim: The test fixture counts records in the original input.
agent_tool: simulation
agent_model: gpt-sim
autonomy: review-results
operator_reviewed: yes
protocol_version: 0.9.2
rerun: evidence/{self.fid}/run.py
expected: evidence/{self.fid}/expected.txt
---
## Evidence
The fixture uses the fixed input for this mission.
## How to run it
Run the isolated script with the benchmark input.
## Control
Compare with a separate count of JSON elements.
## Limitations
This fixture tests the contribution workflow only.
""")
        paths = [self.path, *(str(p.relative_to(self.root)) for p in self.folder.iterdir())]
        self.assertEqual(check.check(paths, str(self.root), 'alice', {p: 'A' for p in paths}), [])
        self.assertIsNotNone(check.rerun_spec(paths, str(self.root)))

    def errors(self):
        errors = []
        check.check_finding(self.path, str(self.root), errors)
        return errors

    def vote(self, handle, verdict):
        path = f'reviews/REV-{self.fid}--{handle}.md'
        with patch.object(review, 'ROOT', str(self.root)), contextlib.redirect_stdout(io.StringIO()) as log:
            status = review.main([self.fid, '--handle', handle, '--tool', 'simulation',
                                  '--model', 'claude-sim', '--use-ci'])
        self.assertEqual(status, 0, log.getvalue())
        self.assertIn('Independent check required', log.getvalue())
        file = self.root / path
        draft = file.read_text().replace('operator_reviewed: no', 'operator_reviewed: yes')
        lines = ['verdict: ' + verdict if line.startswith('verdict:') else
                 'The test compares the reported record count with the source.' if line.startswith('<Replace this')
                 else line for line in draft.splitlines()]
        file.write_text('\n'.join(lines))
        errors = []
        check.check_review(path, str(self.root), errors, handle)
        if verdict != 'cannot-assess':
            self.assertEqual(len(errors), 1, errors)
            self.assertIn('Independent check', errors[0])
            file.write_text(file.read_text().split('## Independent check')[0] +
                            '## Independent check\nI independently counted the items for comparison.')
            errors = []
            check.check_review(path, str(self.root), errors, handle)
        self.assertEqual(errors, [])

    def record(self):
        results = decide.decide(str(self.root), '2026-12-15')
        self.assertEqual(len(results), 1)
        path, body = results[0]
        Path(path).write_text(body)
        self.assertEqual(decide.decide(str(self.root), '2026-12-15'), [])
        return build_board.build(str(self.root))

    def test_all_missions_from_selection_to_credit(self):
        self.assertEqual(len(set(self.tasks.values())), 10)
        issues = {tid: {'number': i} for i, tid in enumerate(self.tasks, 1)}
        for i, (tid, mission) in enumerate(self.tasks.items(), 1):
            with self.subTest(tid=tid):
                action = research_session.next_action(str(self.root), 'alice', 'gpt-sim', interest=mission,
                                                      snapshot={'issues': issues})
                self.assertEqual(action['task'], tid)
                self.assertTrue(action['requires_claim_approval'])
                self.submit(tid)
                self.assertFalse(queue_reviews.queue(str(self.root), 'ALICE'))
                rows = queue_reviews.queue(str(self.root), 'bob', interest=mission)
                self.assertEqual([r['finding'] for r in rows if r['matches_interest']], [self.fid])
                self.assertEqual(decide.decide(str(self.root), '2026-12-15'), [])
                self.vote('bob', 'valid')
                board = self.record()
                self.assertEqual(board['task_status'][tid], 'accepted')
                self.assertEqual({o['handle']: o['points'] for o in board['operators']},
                                 {'alice': 3 * i, 'bob': 3 * i})
                self.assertFalse(queue_reviews.queue(str(self.root), 'carol'))

    def test_abstention_and_rejection(self):
        self.submit('TASK-0086')
        self.vote('bob', 'cannot-assess')
        self.vote('carol', 'invalid')
        self.assertEqual(decide.decide(str(self.root), '2026-12-15'), [])
        self.vote('dave', 'invalid')
        board = self.record()
        self.assertEqual(board['task_status']['TASK-0086'], 'rejected')
        self.assertEqual({o['handle']: o['points'] for o in board['operators']},
                         {'alice': -2, 'carol': 3, 'dave': 3})

    def test_fixed_input_and_evidence_requirements(self):
        self.submit('TASK-0086')
        for name in ('inputs.json', 'run.py', 'expected.txt'):
            path = self.folder / name
            original = path.read_bytes()
            path.unlink()
            self.assertTrue(self.errors(), name)
            path.write_bytes(original + b' ' if name == 'inputs.json' else b'  ')
            self.assertTrue(self.errors(), name)
            path.write_bytes(original)
        path = self.root / self.path
        original = path.read_text()
        for section in ('Control', 'Limitations'):
            path.write_text(original.replace('## ' + section, '## Other'))
            self.assertIn(section, str(self.errors()))
            path.write_text(original.replace('## ' + section, '## ' + section + '\n<Replace this text>'))
            self.assertIn(section, str(self.errors()))

    def test_mission_key_overrides_word_match(self):
        board = build_board.build(str(self.root))
        task = dict(group='anomalies', title='Dark energy', scope='Neutron lifetime')
        self.assertFalse(queue_reviews.matches_interest(board, task, 'energy'))
        self.assertFalse(queue_reviews.matches_interest(board, task, 'life'))
        self.assertTrue(queue_reviews.matches_interest(board, task, 'dark energy'))
