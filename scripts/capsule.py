#!/usr/bin/env python3
"""Pack or verify an Open Review paper check and optional local files, offline."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct
import sys
import zipfile

RECORD = "check.json"
MANIFEST = "manifest.json"
SCHEMA = "open-review/capsule-1"
SUFFIXES = {".pdf", ".csv", ".tsv", ".json", ".txt", ".md", ".xml", ".png", ".jpg", ".bin"}
MAX_FILES = 64
MAX_RECORD = 4 << 20
MAX_MANIFEST = 64 << 10
MAX_TOTAL = 1 << 30
BLOCK = 1 << 20


def require(ok, problem):
    if not ok:
        raise ValueError(problem)


def unique_object(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "Duplicate JSON key")
    return result


def invalid_number(_):
    raise ValueError("Invalid JSON number")


def parse_object(data):
    obj = json.loads(data.decode("utf-8"), object_pairs_hook=unique_object,
                     parse_constant=invalid_number)
    require(isinstance(obj, dict), "Expected a JSON object")
    return obj


def check_record(data):
    obj = parse_object(data)
    ident = obj.get("identifier")
    require(obj.get("schema") == "open-review/check-1" and isinstance(ident, str)
            and ident.strip(), "Expected an open-review/check-1 export with an identifier")
    fingerprint = obj.get("fingerprint")
    if fingerprint is not None:
        require(isinstance(fingerprint, dict) and isinstance(fingerprint.get("sha256"), str)
                and re.fullmatch(r"[0-9a-f]{64}", fingerprint["sha256"])
                and type(fingerprint.get("bytes")) is int and fingerprint["bytes"] >= 0,
                "Malformed browser fingerprint")
    return obj


def transfer(source, dest=None, limit=MAX_TOTAL):
    """Hash the exact bytes copied, enforcing the limit even for growing inputs."""
    digest = hashlib.sha256()
    size = 0
    while chunk := source.read(BLOCK):
        size += len(chunk)
        require(size <= limit, "File exceeds the capsule size limit")
        digest.update(chunk)
        if dest is not None:
            dest.write(chunk)
    return {"bytes": size, "sha256": digest.hexdigest()}


def regular_size(path):
    meta = path.lstat()
    require(stat.S_ISREG(meta.st_mode), "Select individual regular files, no links")
    return meta.st_size


def regular(path):
    regular_size(path)
    return open(path, "rb", opener=lambda p, flags: os.open(p, flags | getattr(os, "O_NOFOLLOW", 0)))


def asset(index, path):
    ext = path.suffix.lower()
    return f"files/{index:03}{ext if ext in SUFFIXES else '.bin'}"


def put(archive, name):
    # Fixed timestamps and permissions. Never copy filesystem metadata into the ZIP.
    entry = zipfile.ZipInfo(name)
    entry.create_system = 3
    entry.external_attr = (stat.S_IFREG | 0o600) << 16
    return archive.open(entry, "w")


def pack(record, files, output):
    require(len(files) <= MAX_FILES, "Too many attachments")
    with regular(record) as stream:
        data = stream.read(MAX_RECORD + 1)
    require(len(data) <= MAX_RECORD, "Record exceeds the capsule size limit")
    snapshot = check_record(data)
    require(len(data) + sum(regular_size(path) for path in files) <= MAX_TOTAL,
            "Attachments exceed the total size limit")
    entries = {RECORD: {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}}
    remaining = MAX_TOTAL - len(data)
    # Refuse overwrites, including accidentally selecting an input as the output.
    stream = open(output, "x+b", opener=lambda p, flags: os.open(p, flags, 0o600))
    try:
        with stream:
            with zipfile.ZipFile(stream, "w", allowZip64=False) as archive:
                with put(archive, RECORD) as dest:
                    dest.write(data)
                for index, path in enumerate(files, 1):
                    name = asset(index, path)
                    with regular(path) as source, put(archive, name) as dest:
                        entries[name] = transfer(source, dest, remaining)
                    remaining -= entries[name]["bytes"]
                with put(archive, MANIFEST) as dest:
                    dest.write(json.dumps({"schema": SCHEMA, "files": entries}, indent=2).encode())
            stream.seek(0)
            return snapshot, entries, transfer(stream, limit=MAX_TOTAL + BLOCK)["sha256"]
    except BaseException:
        output.unlink(missing_ok=True)
        raise


def preflight(stream):
    # This format only permits a small, single-disk ZIP with no archive comment.
    # Bound the central directory before ZipFile allocates a ZipInfo per member.
    length = stream.seek(0, os.SEEK_END)
    require(22 <= length <= MAX_TOTAL + BLOCK, "Invalid capsule size")
    stream.seek(-22, os.SEEK_END)
    sig, disk, start, count, total, size, offset, comment = struct.unpack(
        "<4s4H2LH", stream.read(22))
    require(sig == b"PK\x05\x06" and disk == start == comment == 0 and
            count == total <= MAX_FILES + 2 and size <= MAX_MANIFEST and
            offset + size + 22 == length, "Invalid or oversized ZIP directory")
    if length >= 42:
        stream.seek(-42, os.SEEK_END)
        require(stream.read(4) != b"PK\x06\x07", "ZIP64 capsules are unsupported")
    return offset


def inspect_layout(archive, directory):
    names = set()
    end = 0
    for info in archive.infolist():
        name = info.filename
        require(info.orig_filename == name and (name in (RECORD, MANIFEST) or
                (re.fullmatch(r"files/[0-9]{3}\.[a-z]+", name) and Path(name).suffix in SUFFIXES)),
                "Unsafe or unexpected ZIP member name")
        require(name not in names, f"Duplicate ZIP member: {name}")
        names.add(name)
        require(info.compress_type == zipfile.ZIP_STORED and not info.flag_bits and
                info.compress_size == info.file_size and not info.extra and not info.comment and
                stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG) and
                not info.external_attr & 0x10 and info.header_offset == end,
                f"Unsafe or unsupported ZIP entry: {name}")
        end += 30 + len(name) + info.file_size
    require(end == directory and end <= MAX_TOTAL + MAX_MANIFEST + (64 << 10),
            "Invalid ZIP layout or oversized payload")
    require(MANIFEST in names, "Missing manifest.json")
    require(archive.getinfo(MANIFEST).file_size <= MAX_MANIFEST, "Manifest too large")
    manifest = parse_object(archive.read(MANIFEST))
    entries = manifest.get("files")
    require(manifest.get("schema") == SCHEMA and isinstance(entries, dict)
            and RECORD in entries and len(entries) <= MAX_FILES + 1, "Invalid capsule manifest")
    for index, name in enumerate(sorted(set(entries) - {RECORD}), 1):
        require(name == asset(index, Path(name)), "Invalid attachment name in manifest")
    missing = set(entries) - names
    extra = names - set(entries) - {MANIFEST}
    require(not missing and not extra, f"Missing files {sorted(missing)}, unexpected files {sorted(extra)}")
    require(archive.getinfo(RECORD).file_size <= MAX_RECORD, "Record too large")
    require(sum(archive.getinfo(name).file_size for name in entries) <= MAX_TOTAL,
            "Attachments exceed the total size limit")
    return entries


def verify(path, expected=None):
    with regular(path) as stream:
        directory = preflight(stream)
        with zipfile.ZipFile(stream) as archive:
            entries = inspect_layout(archive, directory)
            for name, expected_entry in entries.items():
                with archive.open(name) as source:
                    actual = transfer(source)
                require(expected_entry == actual and type(expected_entry["bytes"]) is int,
                        f"Changed bytes or invalid hash: {name}")
            snapshot = check_record(archive.read(RECORD))
        stream.seek(0)
        digest = transfer(stream, limit=MAX_TOTAL + BLOCK)["sha256"]
        if expected is not None:
            require(digest == expected.lower(), "Archive differs from the saved SHA-256")
    return snapshot, entries, digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("pack", help="Create a new ZIP without overwriting files")
    create.add_argument("record", type=Path, help="Browser check-1 JSON export")
    create.add_argument("files", type=Path, nargs="*", help="Optional files you have permission to keep")
    create.add_argument("-o", "--output", type=Path, required=True)
    check = commands.add_parser("verify", help="Check all saved bytes without extraction")
    check.add_argument("archive", type=Path)
    check.add_argument("--sha256", help="Compare with a separately saved archive SHA-256")
    args = parser.parse_args()
    try:
        if args.command == "pack":
            result = pack(args.record, args.files, args.output)
        else:
            result = verify(args.archive, args.sha256)
    except (OSError, ValueError, RuntimeError, zipfile.BadZipFile, EOFError, struct.error) as exc:
        print(f"Capsule failed: {exc}", file=sys.stderr)
        return 1
    snapshot, entries, digest = result
    print(("Packed" if args.command == "pack" else "Matched manifest for"), json.dumps(snapshot["identifier"]))
    print(f"Coverage: 1 check record, {len(entries) - 1} attached file(s)")
    for name, entry in sorted(entries.items()):
        print(f"  {name}  {entry['bytes']} bytes")
    if fingerprint := snapshot.get("fingerprint"):
        matches = [name for name, entry in entries.items() if name != RECORD and entry == fingerprint]
        if matches:
            print("Browser fingerprint matched", ", ".join(matches))
        else:
            print("Warning: no attachment matches the browser fingerprint. Keep the original file too.")
    print("Only the listed bytes are covered. Scientific claims and provenance are unchecked.")
    print("ZIP SHA-256:", digest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
