"""Recount OSRR demo outcomes from two pinned archives without running their code."""

import argparse
import csv
import hashlib
import io
import json
import sys
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path
from typing import NamedTuple


HERE = Path(__file__).resolve().parent
COUNTS = HERE / "counts.json"
BROWSER = HERE.parents[1] / "docs" / "data" / "robotics.json"
LABELS = ("success", "partial", "not_replicable", "skipped_nn", "failed")


class Release(NamedTuple):
    version: str
    record: str
    size: int
    sha256: str
    # Published outcomes (in LABELS order) and distinct repositories, Table 4.
    outcomes: tuple
    repositories: int

    @property
    def root(self):
        return f"osrr-workflow-{self.version}"

    @property
    def url(self):
        return f"https://zenodo.org/api/records/{self.record}/files/{self.root}.zip/content"


BEFORE = Release("1.0.0", "24945691", 5016628,
                 "3098c5055d8c7afeaf832d0452174b6ca1a2311a8fad55254d1eca055076b670",
                 (188, 154, 31, 22, 0), 387)
AFTER = Release("3.0.1", "25749798", 10015272,
                "c6cd1e62e7802c9ae58e270f9a896bc0af9df1c459771bb96d7739285864bce7",
                (222, 544, 56, 9, 2), 826)


def read_release(release, path=None):
    """Check exact bytes before parsing even the ZIP directory. Never extract."""
    stream = Path(path).open("rb") if path else urllib.request.urlopen(release.url, timeout=60)
    with stream:
        data = stream.read(release.size + 1)
    if len(data) != release.size or hashlib.sha256(data).hexdigest() != release.sha256:
        raise ValueError(f"{release.version} archive size or SHA-256 mismatch")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        sample = select(archive, release.root, release == AFTER)
    outcomes = Counter(row["result"] for row in sample.values())
    repos = {repo for venue, year, repo in sample}
    if tuple(outcomes[label] for label in LABELS) != release.outcomes or len(repos) != release.repositories:
        raise ValueError(f"{release.version} does not reproduce Table 4")
    return sample


def select(archive, root, with_renames):
    """Use each release's own census. Earlier and later coverage differs."""
    def rows(name):
        raw = archive.read(f"{root}/{name}").decode("utf-8-sig")
        return csv.DictReader(io.StringIO(raw, newline=""))

    def key(row):
        return row["venue"], int(row["year"]), row["repo"].casefold()

    papers = json.loads(archive.read(f"{root}/database/web/papers.json"))
    census = Counter((p["v"], int(p["y"]), p["rf"].casefold()) for p in papers if p.get("rf"))
    if with_renames:
        dois = {(p["v"], int(p["y"]), p["doi"].casefold()) for p in papers if p.get("doi")}
        for alias in rows("3.0/replications_renamed.csv"):
            venue, year, repo = key(alias)
            if not alias["doi"] or (venue, year, alias["doi"].casefold()) not in dois:
                raise ValueError("Renamed repository has no corresponding census DOI")
            census[venue, year, repo] += 1

    sample = {}
    for row in rows("inbox/replications.csv"):
        ident = key(row)
        if not census[ident]:
            continue
        if census[ident] != 1 or ident in sample:
            raise ValueError("Ambiguous census or replication record")
        if row["result"] not in LABELS:
            raise ValueError("Unexpected outcome")
        sample[ident] = row
    return sample


def compare(before, after):
    """Return anonymous rows and two denominator choices for the same records."""
    both = before.keys() & after.keys()
    transitions = [[0] * len(LABELS) for _ in LABELS]
    rows = []
    for index, key in enumerate(sorted(before.keys() | after.keys()), start=1):
        left = LABELS.index(before[key]["result"]) if key in before else None
        right = LABELS.index(after[key]["result"]) if key in after else None
        if key in both:
            for field in ("paper", "url"):
                if not before[key][field] or before[key][field] != after[key][field]:
                    raise ValueError("Conflicting title or URL in matched records")
            transitions[left][right] += 1
        rows.append([index, left, right])

    def count(sample, keys):
        return {"success": sum(sample[k]["result"] == "success" for k in keys), "total": len(keys)}

    counts = {
        "all": {"before": count(before, before), "after": count(after, after)},
        "matched": {"before": count(before, both), "after": count(after, both)},
        "onlyBefore": count(before, before.keys() - both),
        "onlyAfter": count(after, after.keys() - both),
        "transitions": transitions,
    }
    return {"labels": list(LABELS), "rows": rows, "counts": counts}


def artifacts(result):
    return {
        COUNTS: (json.dumps(result["counts"], indent=2) + "\n").encode(),
        BROWSER: (json.dumps(result, separators=(",", ":")) + "\n").encode(),
    }


def sensitivity(before, after):
    shared = before.keys() & after.keys()
    repos = Counter(k[2] for k in shared)
    groups = {
        "Identical nonempty commit": [k for k in shared if before[k]["commit"]
                                      and before[k]["commit"] == after[k]["commit"]],
        "Repository occurs once in overlap": [k for k in shared if repos[k[2]] == 1],
        "Neither label skipped": [k for k in shared if "skipped_nn" not in
                                  (before[k]["result"], after[k]["result"])],
    }
    print(f"{len(shared)} matched records, {len(repos)} repositories.", file=sys.stderr)
    for title, keys in groups.items():
        amounts = [sum(sample[k]["result"] == "success" for k in keys) for sample in (before, after)]
        print(f"{title} | {len(keys)} records | {amounts[0]} then {amounts[1]} successes", file=sys.stderr)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", metavar="ZIP", type=Path, nargs="*",
                        help="local archives in order, 1.0.0 then 3.0.1")
    parser.add_argument("--download", action="store_true", help="fetch both Zenodo ZIPs in memory")
    parser.add_argument("--write", action="store_true", help="rebuild both JSON files instead of checking")
    args = parser.parse_args(argv)
    if (args.download and args.archives) or (not args.download and len(args.archives) != 2):
        parser.error("provide either --download or two local ZIP paths")
    try:
        paths = args.archives or [None, None]
        before = read_release(BEFORE, paths[0])
        after = read_release(AFTER, paths[1])
        result = compare(before, after)
        for path, content in artifacts(result).items():
            if args.write:
                path.write_bytes(content)
            elif path.read_bytes() != content:
                raise ValueError(f"{path.name} differs from the reconstructed data")
    except (OSError, ValueError, KeyError, csv.Error, zipfile.BadZipFile) as error:
        parser.exit(1, f"Recount stopped. {error}\n")

    sensitivity(before, after)
    print(json.dumps(result["counts"], indent=2))


if __name__ == "__main__":
    main()
