import json
import unittest
from pathlib import Path
import check_site


class SiteTest(unittest.TestCase):
    def test_live_board_requires_both_artifacts(self):
        url = "https://example.test/"
        board = {"tasks": [{"id": "TASK-0001"}]}
        files = {url: b'<svg id="sky"></svg>data/board.json desk.js desk.css experiment.js review-hub.js atlas.js missions.js board.js mark.svg art/eclipse.webp art/discovery.png',
                 url + "atlas.js": b"atlas", url + "art/atlas.webp": b"art",
                 url + "review-hub.js": b"hub", url + "experiment.js": b"demo", url + "art/discovery.png": b"cover",
                 url + "desk.js": b"script", url + "desk.css": b"style",
                 url + "missions.js": b"script", url + "board.js": b"script", url + "mark.svg": b"icon",
                 url + "art/eclipse.webp": b"hero", url + "art/missions.webp": b"missions",
                 url + "data/board.json": json.dumps(board).encode()}
        check_site.verify(url, board, files.__getitem__)
        with self.assertRaisesRegex(ValueError, "match this build"):
            check_site.verify(url, {"tasks": []}, files.__getitem__)
        html = files[url]
        files[url] = b"Site not found"
        with self.assertRaisesRegex(ValueError, "did not serve"):
            check_site.verify(url, board, files.__getitem__)
        files[url] = html
        for path in files:
            with self.subTest(missing=path), self.assertRaises(FileNotFoundError):
                def fetch(key):
                    if key == path:
                        raise FileNotFoundError(key)
                    return files[key]
                check_site.verify(url, board, fetch)

    def test_pages_refreshes_after_lease_writers(self):
        workflow = (Path(__file__).resolve().parents[1] / ".github/workflows/site.yml").read_text()
        self.assertIn("workflows: [claim, lease-expiry]", workflow)
        self.assertIn("types: [completed]", workflow)
        self.assertIn("issues: read", workflow)
        self.assertIn("ref: main", workflow)
        self.assertIn("needs.availability.outputs.snapshot", workflow)
        self.assertNotIn("head_sha", workflow)

    def test_pipeline_checks_after_deployment(self):
        workflow = (Path(__file__).resolve().parents[1] / ".github/workflows/site.yml").read_text()
        self.assertLess(workflow.index("actions/deploy-pages"), workflow.index("scripts/check_site.py"))
        self.assertIn("steps.deployment.outputs.page_url", workflow)
