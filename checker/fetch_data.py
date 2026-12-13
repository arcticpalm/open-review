#!/usr/bin/env python3
"""Fetches pinned datasets for the gate, and checks a newly proposed pin.

    fetch_data.py --registry DIR --ids a,b --out DIR     download the named datasets into DIR/<slug>/<filename>
    fetch_data.py --verify FILE [FILE ...]               download each proposed pin and check its size and hash

A pin is a pointer and a hash. The gate downloads the file from its source, from a
short list of hosts, over https, and refuses anything whose size or hash differs.
The data is then mounted read-only into a container that has no network.
Standard library only.
"""
import argparse
import hashlib
import os
from pathlib import Path
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check  # noqa: E402

CHUNK = 1 << 20


class SameHosts(urllib.request.HTTPRedirectHandler):
    """A redirect may only lead to another allowed host, over https."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if check.url_host(newurl) not in check.DATA_HOSTS:
            raise urllib.error.HTTPError(newurl, code, "redirect to a host that is not allowed", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def problems(meta):
    """Why a pin cannot be fetched, as a list. Empty when it can."""
    out = []
    if check.url_host(meta.get("url", "")) not in check.DATA_HOSTS:
        out.append("url is not an https link on an allowed host")
    if not check.FILENAME_RE.match(meta.get("filename", "")):
        out.append("filename is not plain")
    if not meta.get("bytes", "").isdigit() or not 0 < int(meta["bytes"]) <= check.MAX_DATASET_BYTES:
        out.append("bytes is missing or too large")
    if len(meta.get("sha256", "")) != 64:
        out.append("sha256 is missing")
    return out


def fetch(meta, dest, opener=None):
    """Download one pinned file to dest. Raises ValueError if it is not what the pin says."""
    bad = problems(meta)
    if bad:
        raise ValueError("; ".join(bad))
    want = int(meta["bytes"])
    opener = opener or urllib.request.build_opener(SameHosts)
    req = urllib.request.Request(meta["url"], headers={"User-Agent": "open-review-gate"})
    digest, got = hashlib.sha256(), 0
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    part = dest + ".part"
    try:
        with opener.open(req, timeout=120) as resp, open(part, "wb") as fh:
            while True:
                block = resp.read(CHUNK)
                if not block:
                    break
                got += len(block)
                if got > want:
                    raise ValueError(f"the file is larger than the {want} bytes the pin declares")
                digest.update(block)
                fh.write(block)
        if got != want:
            raise ValueError(f"the file is {got} bytes; the pin declares {want}")
        if digest.hexdigest() != meta["sha256"]:
            raise ValueError(f"sha256 is {digest.hexdigest()}; the pin declares {meta['sha256']}")
        os.chmod(part, 0o444)
        os.replace(part, dest)          # only a file that matched its pin ever appears under its name
    finally:
        if os.path.exists(part):
            os.remove(part)
    return got


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--registry")
    ap.add_argument("--ids", default="")
    ap.add_argument("--out")
    ap.add_argument("--verify", nargs="*")
    args = ap.parse_args(argv)
    failed = False
    if args.verify is not None:
        for path in args.verify:
            meta = check.flat_yaml(Path(path).read_text(encoding="utf-8"))
            try:
                n = fetch(meta, os.path.join(args.out or "verified", os.path.basename(path) + ".data"))
                print(f"{path}: {n} bytes, hash matches")
            except (ValueError, OSError) as e:
                print(f"{path}: REFUSED: {e}")
                failed = True
        return 1 if failed else 0
    pinned = check.dataset_registry(os.path.dirname(os.path.abspath(args.registry.rstrip("/"))))
    for slug in [s for s in args.ids.split(",") if s]:
        if slug not in pinned:
            print(f"{slug}: not pinned in {args.registry}")
            failed = True
            continue
        meta = pinned[slug]
        try:
            n = fetch(meta, os.path.join(args.out, slug, meta.get("filename", "")))
            print(f"{slug}: {n} bytes -> {slug}/{meta['filename']}")
        except (ValueError, OSError) as e:
            print(f"{slug}: REFUSED: {e}")
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
