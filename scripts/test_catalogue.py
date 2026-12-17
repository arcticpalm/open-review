"""Integrity checks for the research catalogue, independent of board scoring."""
import datetime
import json
import re
import unittest
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
import check_site

DOCS = Path(__file__).resolve().parents[1] / 'docs'
DATA = json.loads((DOCS / 'catalogue/records.json').read_text())


class CatalogueTests(unittest.TestCase):
    def test_citations_and_connections(self):
        datetime.date.fromisoformat(DATA['asOf'])
        papers, uses, citations = set(), {}, set()

        def source(ref):
            self.assertTrue(ref['title'].strip())
            u = urlsplit(ref['url'])
            self.assertEqual(u.scheme, 'https')
            self.assertTrue(u.hostname and not u.username and u.path)
            citations.add(ref['url'])

        for d in DATA['discoveries']:
            self.assertRegex(d['id'], r'^[a-z]+(-[a-z]+)*$')
            self.assertNotIn(d['id'], papers)
            papers.add(d['id'])
            self.assertTrue(0 < d['year'] <= int(DATA['asOf'][:4]))
            source(d['source'])
            self.assertTrue(all(d[k] for k in ('title','result','field','applications')))
            for a in d['applications']:
                self.assertRegex(a['id'], r'^[a-z]+(-[a-z]+)*$')
                self.assertNotIn(a['id'], uses)
                uses[a['id']] = (d, a)
                self.assertTrue(all(a[k].strip() for k in ('title','barrier','kind','constraint','area','evidence','test')))
                history = a.get('history', [])
                dates = [event['date'] for event in history]
                self.assertEqual(dates, sorted(dates))
                for event in history:
                    self.assertRegex(event['date'], r'^[0-9]{4}(-[0-9]{2}(-[0-9]{2})?)?$')
                    day = event['date'] + {4:'-01-01',7:'-01',10:''}[len(event['date'])]
                    self.assertLessEqual(datetime.date.fromisoformat(day),datetime.date.fromisoformat(DATA['asOf']))
                    self.assertTrue(all(event[k].strip() for k in ('type','title','change')))
                    if event['source'] not in ('study','use'):
                        source(event['source'])
                if a['stage'] == 'Proposed':
                    self.assertFalse(history)
                    self.assertNotIn('source', a)
                    self.assertEqual(len(set(a['via'])), 2)
                    source(a['prior'])
                    self.assertTrue(a['prior']['context'])
                else:
                    self.assertIn(a['stage'], ('Theory','Lab','Field','In use'))
                    self.assertNotIn('via', a)
                    source(a['source'])
                    if 'cost' in a:
                        source(a['cost'])
                        self.assertTrue(a['cost']['context'].strip())
                    if a['ratings'][3] is not None:
                        self.assertIn('cost', a)
                    self.assertEqual(a.get('direct', False), a['source']['url'] == d['source']['url'])
        for d,a in uses.values():
            if 'via' in a:
                parents = [uses[k] for k in a['via']]
                self.assertIn(d['id'], [p['id'] for p,_ in parents])
                self.assertEqual(len({p['field'] for p,_ in parents}), 2)
                self.assertTrue(all('source' in app for _,app in parents))
        self.assertGreaterEqual(sum(bool(a.get('history')) for _,a in uses.values()),9)
        self.assertGreaterEqual(len(citations), 40)
        self.assertGreaterEqual(len(papers), 15)
        self.assertGreaterEqual(len(uses), 28)
        for fragment in re.findall('href="catalogue/#([^"]+)"', (DOCS/'index.html').read_text()):
            params = parse_qs(fragment.replace('&amp;', '&'))
            if 'open' in params:
                self.assertIn(params['open'][0], papers)
                if 'use' in params:
                    self.assertEqual(uses[params['use'][0]][0]['id'], params['open'][0])

    def test_research_coverage_and_scores(self):
        disciplines = set("""Mathematics|Physics|Chemistry|Biotechnology|Medicine|Neuroscience|Materials science|Nanotechnology|Manufacturing|Energy|Nuclear science|Energy storage|Computing|Artificial intelligence|Robotics|Quantum technologies|Photonics|Telecommunications|Propulsion|Aerospace|Transportation|Agriculture|Climate|Water""".split('|'))
        roles = {'Human': set(), 'AI': set()}
        fields, linked = {}, set()
        for d in DATA['discoveries']:
            self.assertIn(d['origin'], ('Human','AI-assisted','AI-generated'))
            self.assertTrue(d['credit'].strip())
            if d['year'] >= 2025:
                roles[d['origin'].split('-')[0]].add(d['field'])
            for a in d['applications']:
                fields[a['id']] = d['field']
                if 'via' in a:
                    linked.update(a['via'])
                    self.assertNotIn('ratings', a)
                    self.assertEqual(a['stage'], 'Proposed')
                    continue
                self.assertEqual(len(a['ratings']), 6)
                self.assertTrue(a['rationale'].strip())
                for v in a['ratings']:
                    self.assertTrue(v is None or type(v) is int and 1 <= v <= 5)
                self.assertIn(a['ratings'][2], {
                    'Theory': [1], 'Lab': [2], 'Field': [3], 'In use': [4,5]
                }[a['stage']])
        for group in roles.values():
            self.assertLessEqual(disciplines, group)
        self.assertLessEqual(disciplines, {fields[x] for x in linked})

    def test_discoveries_navigation(self):
        home = (DOCS/'index.html').read_text()
        page = (DOCS/'catalogue/index.html').read_text()
        self.assertIn('href="catalogue/">Discoveries</a>', home.split('</nav>')[0])
        for section in ('missions', 'queue-section', 'findings', 'map', 'community'):
            self.assertIn(f'href="../#{section}"', page)
            self.assertIn(f'id="{section}"', home)

    def test_stale_or_missing_deploy(self):
        home = (DOCS/'index.html').read_text()
        with self.assertRaisesRegex(ValueError, 'entry point'):
            check_site.verify_catalogue('', '', lambda _: b'')
        with self.assertRaisesRegex(ValueError, 'records.json'):
            check_site.verify_catalogue('', home, lambda p: b'{}' if p.endswith('records.json')
                else (DOCS / (p+'index.html' if p.endswith('/') else p)).read_bytes())
