"""Offline round trips, damaged evidence and unsafe ZIP layouts."""
import hashlib
import json
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import warnings
import zipfile

import capsule


class CapsuleTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.record = self.root / "private-name.json"
        self.record.write_text(json.dumps({"schema": "open-review/check-1",
                                           "identifier": "2612.13548v4",
                                           "other": [{"access": "unknown"}]}))
        self.sample = self.root / "private-data.CSV"
        self.sample.write_bytes(b"x,y\n1,2\n")
        self.output = self.root / "test.zip"

    def cli(self, *args, status=0):
        result = subprocess.run([sys.executable, capsule.__file__, *args],
                                text=True, capture_output=True, cwd=self.root)
        self.assertEqual(result.returncode, status, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result.stdout if status == 0 else result.stderr

    def rewrite(self, change):
        with zipfile.ZipFile(self.output) as archive:
            members = [(info.filename, archive.read(info)) for info in archive.infolist()]
        change(members)
        with zipfile.ZipFile(self.output, "w") as archive:
            for name, data in members:
                archive.writestr(name, data)

    def test_private_offline_roundtrip_and_saved_digest(self):
        script = self.root / "private-script.py"
        script.write_bytes(b"open('executed', 'w').close()")
        out = self.cli("pack", self.record, self.sample, script, "-o", self.output)
        self.assertNotIn("private-", out)
        digest = hashlib.sha256(self.output.read_bytes()).hexdigest()
        self.assertIn(digest, out)
        self.assertNotIn(b"private-", self.output.read_bytes())
        with zipfile.ZipFile(self.output) as archive:
            self.assertEqual(archive.read("check.json"), self.record.read_bytes())
            self.assertEqual(archive.read("files/001.csv"), self.sample.read_bytes())
            self.assertEqual(archive.read("files/002.bin"), script.read_bytes())
            manifest = json.loads(archive.read("manifest.json"))
            self.assertEqual(manifest["files"]["files/001.csv"]["sha256"],
                             hashlib.sha256(self.sample.read_bytes()).hexdigest())
        for path in (script, self.sample, self.record):
            path.unlink()
        out = self.cli("verify", self.output, "--sha256", digest)
        self.assertIn("2612.13548v4", out)
        self.assertIn("2 attached", out)
        self.assertIn("differs", self.cli("verify", self.output, "--sha256", "a"*64, status=1))
        self.assertEqual(list(self.root.iterdir()), [self.output])

    def test_fingerprint_coverage(self):
        record = json.loads(self.record.read_bytes())
        data = self.sample.read_bytes()
        record["fingerprint"] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        self.record.write_text(json.dumps(record))
        self.assertIn("matched files/001", self.cli("pack", self.record, self.sample, "-o", self.output))
        self.assertIn("matched files/001", self.cli("verify", self.output))
        other = self.root / "other.zip"
        self.sample.write_bytes(b"same title, changed data")
        self.assertIn("no attachment matches", self.cli("pack", self.record, self.sample, "-o", other))
        self.assertIn("no attachment matches", self.cli("verify", other))

    def test_record_only_and_refuse_overwrite(self):
        self.record.write_text('{"schema":"open-review/check-1","identifier":"10.1000/abc"}')
        self.cli("pack", self.record, "-o", self.output)
        self.assertIn("0 attached", self.cli("verify", self.output))
        original = self.output.read_bytes()
        self.cli("pack", self.record, self.sample, "-o", self.output, status=1)
        self.assertEqual(original, self.output.read_bytes())

    def test_reject_invalid_json_and_schema_before_writing(self):
        for data in (b"[]", b"{}", b'{"schema":"other","identifier":"X"}', b"\xff",
                     b'{"schema":"open-review/check-1","identifier":" "}',
                     b'{"schema":"open-review/check-1","identifier":1}',
                     b'{"schema":"open-review/check-1","identifier":"x","identifier":"y"}',
                     b'{"schema":"open-review/check-1","identifier":"x","bad":NaN}'):
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.record.write_bytes(data)
                capsule.pack(self.record, [], self.output)
            self.assertFalse(self.output.exists())

    def test_missing_extra_changed_or_duplicate_bytes(self):
        for change, problem in (
            (lambda m: m.pop(1), "Missing.*001.csv"),
            (lambda m: m.pop(), "Missing manifest"),
            (lambda m: m.append(("files/002.bin", b"x")), "unexpected"),
            (lambda m: m.__setitem__(1, ("files/001.csv", b"x,y\n3,4\n")), "Changed bytes"),
            (lambda m: m.__setitem__(0, ("check.json", b"{}")), "Changed bytes"),
            (lambda m: m.append(m[0]), "Duplicate"),
            (lambda m: m.__setitem__(-1, ("manifest.json", b"{}")), "Invalid capsule manifest"),
        ):
            with self.subTest(problem=problem), warnings.catch_warnings():
                warnings.simplefilter("ignore", UserWarning)
                capsule.pack(self.record, [self.sample], self.output)
                self.rewrite(change)
                with self.assertRaisesRegex(ValueError, problem):
                    capsule.verify(self.output)
                self.output.unlink()

    def test_traversal_links_and_compression_rejected(self):
        link = zipfile.ZipInfo("check.json")
        link.external_attr = (stat.S_IFLNK | 0o600) << 16
        compressed = zipfile.ZipInfo("check.json")
        compressed.compress_type = zipfile.ZIP_DEFLATED
        for name in ("../escape", "/check.json", "files/../001.csv", "files\\001.csv",
                     "C:/data", "files/001.exe", link, compressed):
            with self.subTest(name=name):
                with zipfile.ZipFile(self.output, "w") as archive:
                    archive.writestr(name, b"untrusted")
                with self.assertRaisesRegex(ValueError, "Unsafe"):
                    capsule.verify(self.output)

    def test_replacement_with_new_manifest_requires_separate_hash(self):
        _, _, original = capsule.pack(self.record, [self.sample], self.output)
        self.sample.write_bytes(b"replacement")
        replacement = self.root / "new.zip"
        capsule.pack(self.record, [self.sample], replacement)
        capsule.verify(replacement)
        with self.assertRaisesRegex(ValueError, "saved SHA-256"):
            capsule.verify(replacement, original)

    def test_nonregular_and_oversized_inputs(self):
        link = self.root / "link.csv"
        link.symlink_to(self.sample)
        for path in (link, self.root):
            with self.assertRaises(ValueError):
                capsule.pack(self.record, [path], self.output)
        with patch.object(capsule, "MAX_TOTAL", self.record.stat().st_size):
            with self.assertRaises(ValueError):
                capsule.pack(self.record, [self.sample], self.output)
        with self.assertRaises(ValueError):
            capsule.pack(self.record, [self.sample] * (capsule.MAX_FILES + 1), self.output)
        self.assertFalse(self.output.exists())

    def test_broken_zip_and_cleanup_after_write_error(self):
        with patch.object(capsule, "transfer", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                capsule.pack(self.record, [self.sample], self.output)
        self.assertFalse(self.output.exists())
        capsule.pack(self.record, [self.sample], self.output)
        data = self.output.read_bytes()
        self.output.write_bytes(data.replace(b"x,y", b"x,z"))
        self.assertIn("CRC", self.cli("verify", self.output, status=1))
        self.output.write_bytes(data[:-1])
        self.assertIn("ZIP directory", self.cli("verify", self.output, status=1))


if __name__ == "__main__":
    unittest.main()
