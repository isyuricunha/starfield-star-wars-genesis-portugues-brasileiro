"""Integration checks on the accepted package, entirely in memory."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import native
from storage import sha

ROOT = Path(__file__).resolve().parents[2]


class PackageTests(unittest.TestCase):
    def test_all_resources(self):
        lock = json.loads((ROOT/"translation-work/source-lock.json").read_bytes())
        manifest = json.loads((ROOT/"translation-work/translations/manifest.json").read_bytes())
        self.assertEqual(lock["files"],manifest["source_sha256"])
        for path, fingerprint in lock["files"].items():
            with self.subTest(path=path):
                original = (ROOT/"EN"/path).read_bytes()
                self.assertEqual(sha(original),fingerprint)
                rows, _ = native.transform(path,original)
                self.assertEqual(len(rows),manifest["profile"]["counts"][path])
                for row in rows:
                    row["PTBR"] = row["FR"]
                self.assertEqual(native.build({path:original},rows)[path],original)
                if rows:
                    rows[0]["PTBR"] += " ç"
                    edited = native.build({path:original},rows)[path]
                    self.assertNotEqual(edited,original)
                    actual, _ = native.transform(path,edited)
                    self.assertEqual(actual[0]["FR"],rows[0]["PTBR"])
