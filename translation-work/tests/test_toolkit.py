import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import consent
import native
from native import Invalid
from storage import read_json, json_bytes, sha, canonical, safe
from toolkit import Project, WORK, MANIFEST, BUILD, REPORT, hashes

ROOT = Path(__file__).resolve().parents[2]
RESOURCE = "Strings/fixture_en.strings"


def fixture(count=3, pairs=None):
    if pairs is None:
        pairs = [(i, "Fixture "+str(i)) for i in range(count)]
    pool = bytearray()
    index = bytearray()
    for key,text in pairs:
        index.extend(struct.pack("<II",key,len(pool)))
        pool.extend(text.encode()+b"\0")
    return {RESOURCE:struct.pack("<II",len(pairs),len(pool))+index+pool}


def setup_root(root):
    for rel in [*read_json(ROOT/WORK/"toolchain.json")["files"], WORK+"toolchain.json",
                WORK+"runtime-support.json",".gitattributes","LICENSE","CONTRIBUTING.md","GAME-DEVELOPER-PERMISSION.md"]:
        (root/rel).parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(ROOT/rel,root/rel)
    for rel in ["README.md",WORK+"README.md"]:
        (root/rel).write_bytes(b"<!-- release-state: unavailable -->\n")
    pin(root,fixture())


def pin(root,data):
    src = root/WORK/"source-lock.json"
    src.write_bytes(json_bytes({"version":"8.8.5","edition":"Genesis FR 1.4.0","language":"FR","files":hashes(data)}))
    tool = root/WORK/"toolchain.json"
    spec = read_json(tool)
    spec["files"][WORK+"source-lock.json"]["sha256"] = sha(src.read_bytes())
    tool.write_bytes(json_bytes(spec))
    (root/WORK/"runtime-support.json").write_bytes(json_bytes({"toolchain_sha256":sha(tool.read_bytes())}))
    return Project(root)


def payload(project, indices=None, text="Fixture ç"):
    manifest, rows, _, _ = project.load()
    if indices is None:
        indices = range(len(rows))
    return {"generation":manifest["generation"],"expected_count":len(indices),
            "updates":[{"id":rows[i]["id"],"source_fingerprint":rows[i]["source_fingerprint"],
                        "PTBR":text} for i in indices]}


class Workspace(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        setup_root(self.root)
        self.p = Project(self.root)


class Scale(Workspace):
    def test_500_writes(self):
        data = fixture(100)
        p = pin(self.root,data)
        p.store.count = 3
        p.store.budget = 1000000
        p.sync(data,initial=True,batch_size=1)
        other = p.path(WORK+"translations/batch-0099.jsonl")
        before = other.stat().st_mtime_ns, other.read_bytes()
        patch_data = payload(p,[0])
        with p.store.lock():
            for number in range(500):
                patch_data["updates"][0]["PTBR"] = "Edit "+str(number)
                result = p.apply(patch_data,replace=True)
                self.assertEqual(result["changed_batches"],["batch-0001.jsonl"])
                folder = p.store.txns/result["transaction"]
                files = read_json(folder/"receipt.json")["files"]
                self.assertEqual([f["path"] for f in files],[WORK+"translations/batch-0001.jsonl"])
                self.assertLessEqual(len(list(p.store.txns.iterdir())),3)
                self.assertLessEqual(sum(f.stat().st_size for f in p.store.txns.rglob("*") if f.is_file()),1000000)
        self.assertEqual(before,(other.stat().st_mtime_ns,other.read_bytes()))
        p.store.rollback()
        self.assertEqual(p.load()[1][0]["PTBR"],"Edit 498")


class Operations(Workspace):
    def setUp(self):
        super().setUp()
        self.p.sync(fixture(),initial=True,batch_size=2)

    def test_incremental(self):
        p = self.p
        p.apply(payload(p))
        before = p.path(MANIFEST).stat().st_mtime_ns
        self.assertEqual(p.sync(fixture())["status"],"unchanged")
        self.assertEqual(before,p.path(MANIFEST).stat().st_mtime_ns)
        data = fixture(pairs=[(1,"Fixture 1"),(0,"Other"),(4,"Fixture 1")])
        p = pin(self.root,data)
        p.path("EN/"+RESOURCE).write_bytes(data[RESOURCE])
        report = p.sync(data,dry=True)
        self.assertEqual(report["counts"]["modified"],1)
        self.assertEqual(p.path(MANIFEST).stat().st_mtime_ns,before)
        report = p.sync(data)
        self.assertEqual(report["counts"]["moved"],1)
        self.assertEqual(report["counts"]["removed"],1)
        self.assertEqual(report["invalidated"],1)
        self.assertEqual(p.status()["completed"],1)
        self.assertTrue(any(p.path(WORK+"history").iterdir()))
        p.load(deep=True)
        extended = {**data, "Strings/more_en.strings":data[RESOURCE]}
        p = pin(self.root,extended)
        self.assertEqual(p.sync(extended)["counts"]["added"],3)
        p = pin(self.root,data)
        self.assertEqual(p.sync(data)["counts"]["removed"],3)
        self.assertEqual(p.inventory("EN"),hashes(data))

    def test_protection(self):
        p = self.p
        updates = payload(p)
        updates["updates"][1]["PTBR"] = "<Alias=Target>"
        with self.assertRaises(Invalid):
            p.apply(updates)
        self.assertEqual(len(p.apply(updates,partial=True)["accepted"]),2)
        with self.assertRaises(Invalid):
            p.apply(payload(p,[0],"Other"))
        with self.assertRaises(Invalid):
            p.apply(payload(p,[0,0]))
        with self.assertRaises(Invalid):
            p.apply({**payload(p),"generation":"invalid"})
        with self.assertRaises(Invalid):
            p.sync(fixture(1))
        with self.assertRaises(Invalid):
            p.sync(fixture(),initial=True)
        path = p.path(WORK+"translations/batch-0001.jsonl")
        original = path.read_bytes()
        path.write_bytes(original.replace(b"Fixture 0",b"Tamper"))
        with self.assertRaises(Invalid):
            p.load()
        path.write_bytes(original)
        p.path(MANIFEST).unlink()
        with self.assertRaisesRegex(Invalid,"MISSING_SNAPSHOT"):
            p.sync(fixture())

    def test_build(self):
        p = self.p
        with self.assertRaisesRegex(Invalid,"INCOMPLETE"):
            p.build()
        self.assertFalse(p.path("PTBR").exists())
        p.apply(payload(p))
        p.build()
        first = p.inventory("PTBR")
        self.assertEqual(p.package()["files"],[RESOURCE])
        p.apply(payload(p,[1],"Other"),replace=True)
        with self.assertRaises(Invalid):
            p.verify_output()
        p.build()
        self.assertNotEqual(p.inventory("PTBR"),first)
        p.verify_output()
        p.path("PTBR/"+RESOURCE).write_bytes(b"changed")
        with self.assertRaises(Invalid):
            p.verify_output()
        p.path("PTBR/"+RESOURCE).unlink()
        with self.assertRaises(Invalid):
            p.verify_output()

    def test_recovery(self):
        p = self.p
        rel = WORK+"translations/batch-0001.jsonl"
        other = WORK+"translations/batch-0002.jsonl"
        with self.assertRaisesRegex(Invalid,"SIMULATED_CRASH"):
            p.store.commit({rel:b"changed",other:b"changed"},crash_after=1)
        with self.assertRaisesRegex(Invalid,"RECOVERY_REQUIRED"):
            p.store.gc()
        p.store.recover()
        p.load(deep=True)
        with self.assertRaisesRegex(Invalid,"CONCURRENT_EDIT"):
            p.store.commit({rel:b"new"},{rel:"stale"})
        with p.store.lock(), self.assertRaisesRegex(Invalid,"LOCKED"):
            with p.store.lock():
                pass
        p.store.count = 1
        self.assertTrue(p.store.gc(dry=True))
        self.assertEqual(len(p.store.receipts()),2)
        p.store.gc()
        self.assertEqual(len(p.store.receipts()),1)
        with patch("storage.shutil.disk_usage") as usage:
            usage.return_value.free = 1
            with self.assertRaisesRegex(Invalid,"INSUFFICIENT_SPACE"):
                p.store.commit({rel:b"test"})
        folder = p.store.receipts()[0][0]
        (folder/"receipt.json").write_bytes(b"{}")
        with self.assertRaisesRegex(Invalid,"CORRUPT_RECEIPT"):
            p.store.gc()

    def test_staging(self):
        import storage
        original = storage.durable
        def interrupt(path, data):
            if path.name.startswith("after-"):
                raise OSError("staging")
            original(path,data)
        with patch("storage.durable",side_effect=interrupt),self.assertRaises(OSError):
            self.p.apply(payload(self.p))
        self.p.store.recover()
        self.assertEqual(self.p.status()["completed"],0)
        with self.assertRaises(Invalid):
            safe(self.root,"../escape")

    def test_game_root(self):
        from toolkit import validate_game,discover_game
        with tempfile.TemporaryDirectory(prefix="Genesis FR fixture ") as location:
            root = Path(location)
            with self.assertRaises(OSError):
                validate_game(self.p,root)
            (root/"meta.ini").write_text("gameName=Starfield\nmodid=17913\nversion=1.4.0\n")
            (root/"Strings").mkdir()
            (root/RESOURCE).write_bytes(fixture()[RESOURCE])
            with patch("toolkit.os.environ", {**os.environ, "GENESIS_FR_ROOT":str(root)}), patch.object(Path,"glob",return_value=[]):
                self.assertEqual(discover_game(self.p)[1],fixture())
            (root/RESOURCE).write_bytes(b"tampered")
            with self.assertRaises(Invalid):
                validate_game(self.p,root)
            with self.assertRaises(Invalid):
                validate_game(self.p,self.root)

    def test_interrupted_build(self):
        p = self.p
        p.apply(payload(p))
        p.build()
        output = p.inventory("PTBR")
        receipt = p.path(BUILD).read_bytes()
        p.apply(payload(p,[0],"other"),replace=True)
        commit = p.store.commit
        with patch.object(p.store,"commit",side_effect=lambda *args:commit(*args,crash_after=1)):
            with self.assertRaisesRegex(Invalid,"SIMULATED_CRASH"):
                p.build()
        with self.assertRaises(Invalid):
            p.store.gc()
        p.store.recover()
        self.assertEqual(p.inventory("PTBR"),output)
        self.assertEqual(p.path(BUILD).read_bytes(),receipt)
        p.build()
        p.verify_output()

    def test_git_and_doctor(self):
        p = self.p
        meta = p.path(WORK+"engine-shapes.json")
        raw = meta.read_bytes()
        meta.write_bytes(raw.replace(b"\n",b"\r\n"))
        def git(*args):
            return subprocess.check_output(["git","-C",str(self.root),*args])
        git("init","-q","-b","main")
        git("add",".gitattributes",WORK+"engine-shapes.json")
        self.assertEqual(git("show",":"+WORK+"engine-shapes.json"),raw)
        meta.unlink()
        git("checkout-index","--",WORK+"engine-shapes.json")
        self.assertEqual(meta.read_bytes(), raw)
        self.assertTrue(p.doctor(False)["read_only"])
        meta.write_bytes(raw+b" ")
        with self.assertRaisesRegex(Invalid,"CHECKSUM_MISMATCH"):
            p.doctor(False)
        meta.write_bytes(raw)
        with patch("platform.machine",return_value="x86_64"),self.assertRaisesRegex(Invalid,"UNSUPPORTED"):
            p.doctor()
        with patch("toolkit.sys.version_info",(3,9)),self.assertRaisesRegex(Invalid,"MISSING_RUNTIME"):
            p.doctor(False)
        binary = p.path(WORK+"tests/minimal.bin")
        binary.write_bytes(b"tampered")
        with self.assertRaisesRegex(Invalid,"CHECKSUM"):
            p.doctor(False)
        with patch.object(p,"integrity"),self.assertRaisesRegex(Invalid,"MALFORMED_TEST_DATA"):
            p.doctor(False)
        binary.unlink()
        with self.assertRaisesRegex(Invalid,"MISSING_DEPENDENCY"):
            p.doctor(False)


class NativeTests(unittest.TestCase):
    def test_protected(self):
        for token in ("<Alias=Target>","{0}","%02d","<b>x</b>","\r\n","\x01","https://example.com"):
            with self.assertRaises(Invalid):
                native.validate_text(token,"x")
        with self.assertRaises(Invalid):
            native.transform(RESOURCE,fixture(pairs=[(1,"F"),(1,"F")])[RESOURCE])
        with self.assertRaises(Invalid):
            native.transform("interface/translate_en.txt",("$A\tX\r\n$A\tY").encode("utf16"))

    def test_compressed_esm(self):
        def record(tag, data, flags=0):
            return struct.pack("<4sIII8x",tag,len(data),flags,42)+data
        data = b"EDID"+native.framed(b"ScriptJessica\0")+b"NAM1"+native.framed(b"She saw him.\0")
        info = record(b"INFO",struct.pack("<I",len(data))+zlib.compress(data),0x40000)
        raw = record(b"TES4",b"")+struct.pack("<4sI16x",b"GRUP",24+len(info))+info
        rows,blob = native.transform("fixture.esm",raw)
        self.assertEqual(blob,raw)
        self.assertEqual(rows[0]["context"]["identity_hint"][0],"ScriptJessica")
        rows[0]["PTBR"] = "Synthetic ü"
        native.build({"fixture.esm":blob},rows)
        with self.assertRaises(Invalid):
            native.transform("fixture.esm",raw[:-1])

    def test_gender(self):
        from context import roles
        facts = roles("Je suis contente que vous soyez ici. Il est arrivé.")
        self.assertEqual(facts["speaker"],["Je suis contente"])
        self.assertEqual(facts["addressee"],["vous"])
        self.assertEqual(facts["referent"],["Il"])
        self.assertEqual(roles("<Alias=Player>")["player"],"dynamic")
        self.assertEqual(roles("Alex")["speaker"],"unknown")
        labels = {"Speaker_Jessica":"Jessica","Speaker_Daniel":"Daniel"}
        clues = native.evidence("ScriptJessica","line","I told him",labels)
        self.assertEqual(clues["identity_hint"],["ScriptJessica","Jessica"])
        self.assertNotIn("gender",clues)
        self.assertEqual(native.evidence("x","?", "Player")["player"],"dynamic")
        self.assertEqual(native.evidence("x","?", "Alex"),{})
        self.assertIn("She",native.evidence("x","?","She spoke to him")["pronouns"])

    def test_consent(self):
        event = {"number":1,"pull_request":{"body":"","user":{"login":"fixture"},"html_url":"test"}}
        with self.assertRaises(Invalid):
            consent.check(ROOT,event)
        self.assertIn(consent.ATTESTATION,(ROOT/".github/pull_request_template.md").read_text("utf8"))
        self.assertEqual(sha(canonical((ROOT/"LICENSE").read_bytes())),
                         "e66c269d4819aaab34b49ef5220c4ddab6756f21bb5180761a4eb8561f2b7bbd")


    def test_public_copy(self):
        import re
        page = (ROOT/"README.md").read_text("utf8")
        self.assertEqual(page.count("img.shields.io"),3)
        for required in ("PTBR.zip","/releases","discord.gg/uFEwSMwUYb","pix@yuricunha.com",
                         "GAME-DEVELOPER-PERMISSION.md","CONTRIBUTING.md","./LICENSE","Mod Organizer 2"):
            self.assertIn(required,page)
        for image in re.findall(r"<img [^>]+>",page):
            self.assertRegex(image,r'alt="[^"]+"')
        forbidden = r"(?i)\b(Ella|Sayuri|ChatGPT|Codex|JSONL|toolkit|Yuri traduziu|testado por Yuri)\b"
        self.assertNotRegex(page,forbidden)
        for bad in ["Ella","Yuri traduziu","Testado por Yuri"]:
            self.assertRegex(bad,forbidden)
        grant = (ROOT/"GAME-DEVELOPER-PERMISSION.md").read_text("utf8")
        for term in ("royalty-free","commercial","attribution","Bethesda","non-exclusive"):
            self.assertIn(term,grant)
