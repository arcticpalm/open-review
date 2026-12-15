"""Rebuild one compact benchmark from local copies of its public inputs.

Usage: python3 challenges/extract.py TASK-0086 /path/to/ice6 /path/to/ice9
Files must be in the order in sources.json. Never download or execute code here.
"""
import csv
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import statistics
import sys
import zipfile


def panel(path, year_key, code_key, fields, years):
    with path.open(encoding="utf-8-sig") as data:
        rows = [[r[code_key], int(r[year_key]), *(float(r[k]) for k in fields)]
                for r in csv.DictReader(data) if len(r[code_key]) == 3 and
                int(r[year_key]) in years and all(r[k] for k in fields)]
    return [["code", "year", *fields], *sorted(rows)]


def kepler(path):
    bins = Counter()
    with path.open() as data:
        for row in csv.DictReader(data):
            period = float(row["koi_period"])
            band = next(x for x in (1, 10, 100, 300, 400, 500, 10000) if period < x)
            bins[band, row["koi_pdisposition"], int(row["koi_fpflag_nt"])] += 1
    return [["period_upper_days", "disposition", "not_transit_like", "count"],
            *[list(k) + [v] for k, v in sorted(bins.items())]]


def ice(*paths):
    monthly = []
    for path in paths:
        with path.open() as data:
            monthly.append({int(r["year"]): float(r["extent"]) for r in csv.DictReader(data, skipinitialspace=True)})
    return [["year", "June", "September"], *[[y, monthly[0][y], monthly[1][y]] for y in range(1979, 2026)]]


def arithmetic(path):
    # Only numerical calculator annotations, never free text or executable expressions.
    rows = [["problem", "step", "left", "operator", "right", "reported"]]
    for index, line in enumerate(path.read_text().splitlines(), 1):
        for step, expression in enumerate(re.findall(r"<<([^>]+)>>", json.loads(line)["answer"]), 1):
            match = re.fullmatch(r"(\d{1,6})([+*\-/])(\d{1,6})=(\d{1,9})", expression)
            if match and int(match[3]) > 0:
                rows.append([index, step, int(match[1]), match[2], int(match[3]), int(match[4])])
    return rows


def recording(path):
    with zipfile.ZipFile(path) as archive:
        lines = archive.read(next(n for n in archive.namelist() if n.lower().endswith(".arff"))).decode("latin1")
    rows = [list(map(float, line.split(","))) for line in lines.splitlines() if line and line[0].isdigit()]
    assert len(rows) == 14980
    data = [["block", "closed_count", "AF3", "AF4", "O1", "O2"]]
    for start in range(0, len(rows) - 99, 100):
        block = rows[start:start + 100]
        data.append([start // 100, int(sum(r[-1] for r in block)),
                     *(round(statistics.median(r[c] for r in block), 4) for c in (0, 13, 6, 7))])
    return data


def history(path):
    def words(node):
        if node.get("node") == "l" and node.get("frag"):
            yield node["frag"]
        for child in node.get("cdl", []):
            yield from words(child)

    result = [["record", "words"]]
    with zipfile.ZipFile(path) as archive:
        for name in sorted(archive.namelist()):
            if "/corpusjson/" not in name or not name.endswith(".json"):
                continue
            data = json.loads(archive.read(name))
            tokens = list(words(data))
            if len(tokens) >= 20:
                result.append([data["textid"], tokens[:60]])
            if len(result) == 101:
                break
    return result


def extract(task, paths):
    if task == "TASK-0085":
        return kepler(*paths)
    if task == "TASK-0086":
        return ice(*paths)
    if task == "TASK-0087":
        return arithmetic(*paths)
    if task == "TASK-0088":
        return recording(*paths)
    if task == "TASK-0089":
        return {"vertices": [2, 3, 4, 5, 6], "start": 0, "graph": "simple undirected labelled",
                "neighbors": "unvisited in ascending numeric order"}
    if task == "TASK-0090":
        return panel(*paths, "year", "iso_code", ["wind_share_elec", "solar_share_elec", "fossil_share_elec"],
                     [2014, 2023])
    if task == "TASK-0091":
        # Reported formation ages in Ma, not ages of independently established life.
        return [["formation", "Ma", "interpretation", "doi"],
                ["Isua", 3700, "biogenic", "10.1038/nature19355"],
                ["Isua", 3700, "challenged", "10.1038/s41586-018-0610-4"],
                ["Strelley Pool", 3430, "biogenic", "10.1038/nature04764"]]
    if task == "TASK-0092":
        return panel(*paths, "Year", "Code", ["Primary education"], [2000, 2010, 2020])
    if task == "TASK-0093":
        return panel(*paths, "Year", "Code", ["at birth", "65 year old", "80 year old"], [1990, 2019])
    if task == "TASK-0094":
        return history(*paths)
    raise ValueError(task)


def encode(data):
    return (json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n").encode()


if __name__ == "__main__":
    folder = Path(__file__).parent
    task = sys.argv[1]
    sources = json.loads((folder / "sources.json").read_text())[task]["files"]
    paths = list(map(Path, sys.argv[2:]))
    if len(paths) != len(sources):
        sys.exit("Supply the source files in manifest order.")
    for path, source in zip(paths, sources):
        if sha256(path.read_bytes()).hexdigest() != source["sha256"]:
            sys.exit(f"Source snapshot differs: {path}. Use the archived challenge input for the benchmark.")
    if encode(extract(task, paths)) != (folder / (task + ".json")).read_bytes():
        sys.exit("Derived input differs.")
    print(task, "exact input reproduced")
