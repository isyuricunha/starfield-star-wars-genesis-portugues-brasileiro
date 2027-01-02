"""Validation rules: untranslated copies, reviewed exceptions, build gating."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import native
from native import Invalid
from storage import json_bytes, durable
from toolkit import Project, WORK, EXCEPTIONS
from test_toolkit import RESOURCE, fixture, setup_root, payload


def write_exceptions(root, items):
    durable(root/EXCEPTIONS, json_bytes({"schema": 1, "exceptions": items}))


def exceptions_for(project, indices, reason="Reviewed: identifier kept verbatim"):
    _, rows, _, _ = project.load()
    return [{"id": rows[i]["id"], "source_fingerprint": rows[i]["source_fingerprint"],
             "reason": reason, "reviewed_by": "test"} for i in indices]


def seed_rows(project, rel, overrides):
    """Edit PTBR values in a catalog file the way a legacy run would have."""
    lines = [json.loads(l) for l in project.path(rel).read_bytes().decode("utf-8").split("\n") if l.strip()]
    for index, text in overrides.items():
        lines[index]["PTBR"] = text
    project.path(rel).write_bytes(b"".join(
        (json.dumps(r, ensure_ascii=False, sort_keys=True)+"\n").encode("utf-8") for r in lines))


class Validation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        setup_root(self.root)
        self.p = Project(self.root)
        self.p.sync(fixture(), initial=True, batch_size=3)  # one batch, three rows

    def fr_of(self, index):
        _, rows, _, _ = self.p.load()
        return rows[index]["FR"]

    def test_literal_copy_rejected_and_pending(self):
        p = self.p
        self.assertEqual(p.status()["pending"], 3)
        result = p.apply(payload(p, [0], text=self.fr_of(0)), partial=True)
        self.assertEqual(result["accepted"], [])
        self.assertIn("UNTRANSLATED_COPY", result["rejected"][0]["error"])
        self.assertEqual(p.load()[1][0]["PTBR"], "")
        self.assertEqual(p.status()["pending"], 3)

    def test_copy_with_whitespace_and_unicode_noise(self):
        p = self.p
        fr = self.fr_of(0)
        for variant in (fr+"  ", "  "+fr, fr.replace(" ", "\u00a0"),
                        fr.replace(" ", " \u200b ")):
            result = p.apply(payload(p, [0], text=variant), partial=True)
            self.assertEqual(result["accepted"], [], variant)
            self.assertIn("UNTRANSLATED_COPY", result["rejected"][0]["error"])
        # A copy already sitting in the catalog (with trailing-space noise)
        # still counts as pending, never as completed.
        rel = WORK+"translations/batch-0001.jsonl"
        seed_rows(p, rel, {0: fr+"  "})
        self.assertEqual(p.status()["pending"], 3)

    def test_valid_exception_keeps_original(self):
        p = self.p
        write_exceptions(self.root, exceptions_for(p, [0]))
        result = p.apply(payload(p, [0], text=self.fr_of(0)), partial=True)
        self.assertEqual(result["accepted"], [p.load()[1][0]["id"]])
        status = p.status()
        self.assertEqual(status["completed"], 1)
        self.assertEqual(status["kept_original"], 1)
        self.assertEqual(status["pending"], 2)
        # Build is blocked by the other two, not by the exception.
        with self.assertRaisesRegex(Invalid, "2 entries still pending"):
            p.build()

    def test_stale_exception_is_ignored(self):
        p = self.p
        exceptions = exceptions_for(p, [0])
        exceptions[0]["source_fingerprint"] = "0"*64  # fingerprint the source never had
        write_exceptions(self.root, exceptions)
        result = p.apply(payload(p, [0], text=self.fr_of(0)), partial=True)
        self.assertIn("UNTRANSLATED_COPY", result["rejected"][0]["error"])
        status = p.status()
        self.assertEqual(status["kept_original"], 0)
        self.assertEqual(status["pending"], 3)
        self.assertEqual(status["stale_exceptions"], 1)

    def test_build_and_verify_block_copies(self):
        p = self.p
        # Two real translations, one literal copy smuggled into the catalog file.
        p.apply(payload(p, [1, 2]))
        fr = self.fr_of(0)
        rel = WORK+"translations/batch-0001.jsonl"
        seed_rows(p, rel, {0: fr})
        with self.assertRaisesRegex(Invalid, "1 entries still pending"):
            p.build()
        # Replacing the smuggled copy with a real value needs --replace review.
        p.apply(payload(p, [0], "Real ç translation"), replace=True)
        p.build()
        p.verify_output()
        # A copy replacing a reviewed value afterwards is caught by verify-output.
        seed_rows(p, rel, {0: fr})
        with self.assertRaisesRegex(Invalid, "pending translations"):
            p.verify_output()

    def test_sanitize_dry_and_apply(self):
        p = self.p
        # Seed the catalog with two copies (0 and 2) and one real translation (1).
        p.apply(payload(p, [1], "Verdadeira ç tradução"))
        rel = WORK+"translations/batch-0001.jsonl"
        seed_rows(p, rel, {0: self.fr_of(0), 2: self.fr_of(2)})
        before = p.path(rel).read_bytes()
        report = p.sanitize(dry=True)
        self.assertEqual(report["copies_detected"], 2)
        self.assertEqual(report["kept_by_exception"], 0)
        self.assertEqual(report["review_candidates"], 1)
        self.assertEqual(report["pending_after"], 2)
        self.assertEqual(p.path(rel).read_bytes(), before)  # dry run changed nothing
        report = p.sanitize()
        self.assertEqual(report["copies_detected"], 2)
        _, rows, _, _ = p.load()
        self.assertEqual([r["PTBR"] for r in rows], ["", "Verdadeira ç tradução", ""])
        self.assertEqual(p.status()["pending"], 2)
        self.assertEqual(p.status()["completed"], 1)

    def test_sanitize_respects_exceptions(self):
        p = self.p
        write_exceptions(self.root, exceptions_for(p, [0]))
        rel = WORK+"translations/batch-0001.jsonl"
        seed_rows(p, rel, {0: self.fr_of(0), 2: self.fr_of(2)})
        report = p.sanitize()
        self.assertEqual(report["copies_detected"], 1)
        self.assertEqual(report["kept_by_exception"], 1)
        _, rows, _, _ = p.load()
        self.assertEqual(rows[0]["PTBR"], self.fr_of(0))
        self.assertEqual(rows[2]["PTBR"], "")

    def test_sanitize_never_touches_translated_values(self):
        p = self.p
        p.apply(payload(p, [0], "Tradução real ç"))
        before = p.load()[1][0]["PTBR"]
        p.sanitize()
        self.assertEqual(p.load()[1][0]["PTBR"], before)

    def test_is_copy_unit(self):
        self.assertTrue(native.is_copy("Café", "Café"))
        self.assertTrue(native.is_copy("a b", "a\u00a0b"))          # NBSP folding
        self.assertTrue(native.is_copy("a\r\nb", "a\nb"))           # line-break folding
        self.assertTrue(native.is_copy("e\u0301", "é"))             # NFD vs NFC
        self.assertTrue(native.is_copy("a\u200bb", "ab"))           # invisible format char
        self.assertFalse(native.is_copy("Café", "Café quente"))
        self.assertFalse(native.is_copy("Café", "café"))            # case change is a real edit
        self.assertFalse(native.is_copy("Café", "Caféé"))


if __name__ == "__main__":
    unittest.main()
