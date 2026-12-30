import json
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import check_site


DOCS = Path(__file__).resolve().parents[1] / "docs"
SITE = "https://arcticpalm.github.io/open-review/"


class SiteTest(unittest.TestCase):
    def test_live_board_requires_all_artifacts(self):
        url = SITE
        board = {"tasks": [{"id": "TASK-0001"}]}
        assets = ("checks.js", "papers.js", "checks.css", "data/robotics.json", "data/examples.json",
                  "desk.js", "desk.css", "experiment.js", "review-hub.js", "atlas.js",
                  "missions.js", "board.js", "mark.svg", "art/harvest.svg", "art/missions.webp",
                  "art/atlas.webp", "art/discovery.jpg", "launch.js", "neptune/launch.js",
                  "neptune/story.css", "neptune/chart.js", "neptune/data.js", "neptune/experiment.zip",
                  "neptune/share.jpg", "stars/stars.js", "stars/stars.css", "stars/sun.jpg", "catalogue/catalogue.js", "catalogue/catalogue.css",
                  "catalogue/research.js", "catalogue/progress.js", "catalogue/records.json", "404.html", "robots.txt", "sitemap.xml")
        files = {url + name: (DOCS / name).read_bytes() for name in assets}
        files[url+"stars/"] = (DOCS / "stars/index.html").read_bytes()
        files[url+"catalogue/"] = (DOCS / "catalogue/index.html").read_bytes()
        files[url+"neptune/"] = (DOCS / "neptune/index.html").read_bytes()
        files[url] = (DOCS / "index.html").read_bytes()
        files[url + "data/board.json"] = json.dumps(board).encode()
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

    def test_share_preview_budget_and_identity(self):
        html = (DOCS / "index.html").read_text()
        def local(url):
            return (DOCS / url.removeprefix(SITE)).read_bytes()

        for field in ("og:url", "og:image", "canonical", "twitter:site", "twitter:image"):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "discovery markup"):
                check_site.verify_discovery(SITE, html.replace(f'"{field}"', '"removed"'), local)
        for image in (b"not a JPEG", b"\xff\xd8\xff" + bytes(299_997)):
            with self.assertRaisesRegex(ValueError, "JPEG preview"):
                check_site.verify_discovery(SITE, html, lambda url: image)
        self.assertEqual(html.count('rel="canonical"'), 1)
        self.assertIn('property="og:image:width" content="1200"', html)
        self.assertIn('property="og:image:height" content="630"', html)
        self.assertLess((DOCS / "art/discovery.png").stat().st_size, 300_000)

    def test_crawler_files_and_nested_recovery(self):
        sitemap = ET.parse(DOCS / "sitemap.xml")
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        self.assertEqual([e.text for e in sitemap.findall("s:url/s:loc", ns)], [SITE, SITE+"neptune/", SITE+"catalogue/", SITE+"stars/"])
        robots = (DOCS / "robots.txt").read_text()
        self.assertIn("User-agent: *", robots)
        self.assertIn("Allow: /", robots)
        page = (DOCS / "404.html").read_text()
        self.assertIn('name="robots" content="noindex"', page)
        for target in ("", "#missions", "#explore"):
            self.assertIn(f'href="/open-review/{target}"', page)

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
