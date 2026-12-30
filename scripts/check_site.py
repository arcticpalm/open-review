"""Check the actual Pages deployment, including the data fetched by the UI."""
import argparse
import json
import time
import urllib.request
from pathlib import Path


def verify(url, expected, fetch):
    html = fetch(url).decode("utf-8")
    if 'id="sky"' not in html or 'data/board.json' not in html:
        raise ValueError("The site did not serve Open Review")
    for asset in ("desk.js", "desk.css", "experiment.js", "review-hub.js", "atlas.js", "missions.js", "board.js",
                  "mark.svg", "art/harvest.svg"):
        if asset not in html or not fetch(url + asset):
            raise ValueError(f"Missing board asset {asset}")
    if not fetch(url + "art/missions.webp") or not fetch(url + "art/atlas.webp"):
        raise ValueError("Missing mission artwork")
    verify_papers(url, html, fetch)
    verify_discovery(url, html, fetch)
    verify_challenge(url, html, fetch)
    verify_catalogue(url, html, fetch)
    if 'href="stars/"' not in html:
        raise ValueError("Missing Stars entry point")
    stars = Path(__file__).resolve().parents[1] / "docs" / "stars"
    for name in ("index.html", "stars.js", "stars.css", "sun.jpg"):
        if fetch(url + "stars/" + ("" if name == "index.html" else name)) != (stars / name).read_bytes():
            raise ValueError(f"Incorrect Stars asset {name}")
    board = json.loads(fetch(url + "data/board.json"))
    if not board.get("tasks") or board != expected:
        raise ValueError("The public board does not match this build")


def verify_papers(url, html, fetch):
    source = Path(__file__).resolve().parents[1] / "docs"
    for token in ('id="lookup"', 'id="cohort"', 'id="saved-checks"', 'checks.js', 'papers.js', 'checks.css'):
        if token not in html:
            raise ValueError(f"Missing paper check entry point {token}")
    for asset in ("checks.js", "papers.js", "checks.css", "data/robotics.json", "data/examples.json"):
        if fetch(url + asset) != (source / asset).read_bytes():
            raise ValueError(f"Incorrect paper check asset {asset}")


def verify_catalogue(url, home, fetch):
    if not all(token in home for token in ('href="catalogue/"','id="water-launch"','catalogue/#view=progress','catalogue/#view=barriers')):
        raise ValueError("Missing catalogue entry point")
    source = Path(__file__).resolve().parents[1] / "docs" / "catalogue"
    for name in ("index.html", "catalogue.js", "catalogue.css", "research.js", "progress.js", "records.json"):
        if fetch(url + "catalogue/" + ("" if name == "index.html" else name)) != (source / name).read_bytes():
            raise ValueError(f"Incorrect catalogue asset {name}")


def verify_challenge(url, home, fetch):
    page = url + "neptune/"
    story = fetch(page).decode()
    if 'href="neptune/"' not in home or any("data-neptune-launch" not in h for h in (home, story)):
        raise ValueError("Missing featured challenge")
    for asset in ("launch.js", "neptune/launch.js", "neptune/story.css", "neptune/chart.js",
                  "neptune/data.js", "neptune/experiment.zip", "neptune/share.jpg"):
        data = fetch(url + asset)
        if data != (Path(__file__).resolve().parents[1] / "docs" / asset).read_bytes():
            raise ValueError(f"Incorrect challenge asset {asset}")


def verify_discovery(url, html, fetch):
    image = url + "art/discovery.jpg"
    sitemap = url + "sitemap.xml"
    for entry in (f'rel="canonical" href="{url}"', f'property="og:url" content="{url}"',
                  f'property="og:image" content="{image}"', f'name="twitter:image" content="{image}"',
                  'name="twitter:site" content="@jmsbonney"', f'href="{sitemap}"',
                  'href="https://github.com/arcticpalm/open-review/discussions"'):
        if entry not in html:
            raise ValueError(f"Missing discovery markup: {entry}")
    preview = fetch(image)
    if not preview.startswith(b"\xff\xd8\xff") or len(preview) >= 300_000:
        raise ValueError("Expected a JPEG preview under 300 KB")
    if f"Sitemap: {sitemap}" not in fetch(url + "robots.txt").decode():
        raise ValueError("Missing sitemap reference in robots.txt")
    if f"<loc>{url}</loc>" not in fetch(sitemap).decode():
        raise ValueError("Missing canonical URL in sitemap")
    if b'href="/open-review/#missions"' not in fetch(url + "404.html"):
        raise ValueError("Missing recovery link in custom 404")


def fetch(url):
    with urllib.request.urlopen(url, timeout=15) as response:
        return response.read()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    parser.add_argument("--attempts", type=int, default=12)
    args = parser.parse_args()
    expected = json.loads(Path("docs/data/board.json").read_text())
    for attempt in range(args.attempts):
        try:
            verify(args.url.rstrip("/") + "/", expected, fetch)
            print("Public site and board data match the build")
            return
        except (OSError, ValueError) as error:
            if attempt + 1 == args.attempts:
                raise
            print(f"Waiting for Pages propagation ({error})", flush=True)
            time.sleep(10)


if __name__ == "__main__":
    main()
