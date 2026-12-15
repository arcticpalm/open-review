"""Check the actual offline bundle, launcher and values shown in the charts."""
import csv
import hashlib
import json
import unittest
import zipfile

from package_neptune import ROOT, FILES, ARCHIVE, SOURCE


class NeptuneTests(unittest.TestCase):
    def test_download_matches_reviewed_inputs_and_prompt(self):
        digest = hashlib.sha256(ARCHIVE.read_bytes()).hexdigest()
        self.assertIn(digest, (ARCHIVE.parent / "launch.js").read_text())
        with zipfile.ZipFile(ARCHIVE) as archive:
            self.assertEqual(archive.namelist(), ["neptune/" + name for name in FILES])
            for name in FILES:
                self.assertEqual(archive.read("neptune/" + name), (SOURCE / name).read_bytes())
        for line in (SOURCE / "SHA256SUMS").read_text().splitlines():
            expected, name = line.split()
            self.assertEqual(hashlib.sha256((SOURCE / name).read_bytes()).hexdigest(), expected)

    def test_chart_matches_frozen_results(self):
        js = (ARCHIVE.parent / "data.js").read_text()
        charts = json.loads(js.removeprefix("const simulations = ").strip().removesuffix(";"))
        with (SOURCE / "results.csv").open() as f:
            rows = list(csv.DictReader(f))
        for i, step in enumerate(["0.5", "0.25"]):
            runs = sorted((r for r in rows if r["step_yr"] == step and r["duration_yr"] == "10000000"),
                          key=lambda r: int(r["orbit"]))
            self.assertEqual([int(r["orbit"]) for r in runs], list(range(33)))
            self.assertTrue(all(r["passes_screen"] == "True" for r in runs))
            for r, span in zip(runs, charts["runs"][i], strict=True):
                self.assertAlmostEqual(float(r["unwrapped_span_deg"]), span, delta=.051)
        self.assertEqual(len(charts["short"]), 1001)
        self.assertEqual([max(hi for lo, hi in series) > 180 for series in charts["edge"]], [True, False, False])
        self.assertEqual([r["orbit"] for r in rows if r["passes_screen"] == "False"], ["-1"])

    def test_share_and_launch_entry_points(self):
        home = (ROOT / "docs/index.html").read_text()
        story = (ARCHIVE.parent / "index.html").read_text()
        for h in [home, story]:
            self.assertIn("data-neptune-launch", h)
            self.assertIn("Unscored", h)
            self.assertIn('href="https://github.com/arcticpalm/open-review/discussions/113"', h)
            self.assertIn("2010 WD81", h)
        self.assertIn('href="experiment.zip"', story)
        self.assertIn('property="og:url" content="https://arcticpalm.github.io/open-review/neptune/"', story)
        self.assertLess((ARCHIVE.parent / "share.jpg").stat().st_size, 300000)
