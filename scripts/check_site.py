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
                  "mark.svg", "art/eclipse.webp", "art/discovery.png"):
        if asset not in html or not fetch(url + asset):
            raise ValueError(f"Missing board asset {asset}")
    if not fetch(url + "art/missions.webp") or not fetch(url + "art/atlas.webp"):
        raise ValueError("Missing mission artwork")
    board = json.loads(fetch(url + "data/board.json"))
    if not board.get("tasks") or board != expected:
        raise ValueError("The public board does not match this build")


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
