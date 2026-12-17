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
                if a['stage'] == 'Proposed':
                    self.assertNotIn('source', a)
                    self.assertEqual(len(set(a['via'])), 2)
                    source(a['prior'])
                    self.assertTrue(a['prior']['context'])
                else:
                    self.assertIn(a['stage'], ('Lab','Field','In use'))
                    self.assertNotIn('via', a)
                    source(a['source'])
                    self.assertNotEqual(a['source']['url'], d['source']['url'])
        for d,a in uses.values():
            if 'via' in a:
                parents = [uses[k] for k in a['via']]
                self.assertIn(d['id'], [p['id'] for p,_ in parents])
                self.assertEqual(len({p['field'] for p,_ in parents}), 2)
                self.assertTrue(all('source' in app for _,app in parents))
        self.assertGreaterEqual(len(citations), 40)
        self.assertGreaterEqual(len(papers), 15)
        self.assertGreaterEqual(len(uses), 28)
        for fragment in re.findall('href="catalogue/#([^"]+)"', (DOCS/'index.html').read_text()):
            params = parse_qs(fragment.replace('&amp;', '&'))
            if 'open' in params:
                self.assertIn(params['open'][0], papers)
                if 'use' in params:
                    self.assertEqual(uses[params['use'][0]][0]['id'], params['open'][0])

    def test_stale_or_missing_deploy(self):
        home = (DOCS/'index.html').read_text()
        with self.assertRaisesRegex(ValueError, 'entry point'):
            check_site.verify_catalogue('', '', lambda _: b'')
        with self.assertRaisesRegex(ValueError, 'records.json'):
            check_site.verify_catalogue('', home, lambda p: b'{}' if p.endswith('records.json')
                else (DOCS / (p+'index.html' if p.endswith('/') else p)).read_bytes())
