#!/usr/bin/env python3
"""Starfield — Star Wars Genesis PT-BR engineering CLI; never performs translation."""
from __future__ import annotations

import argparse
import collections
import json
import os
from pathlib import Path
import platform
import re
import sys
sys.dont_write_bytecode = True
import zipfile

import native
from native import Invalid, DEPLOY
from storage import Store, canonical, digest, json_bytes, read_json, safe, sha

WORK = "translation-work/"
MANIFEST = WORK+"translations/manifest.json"
BUILD = WORK+"build-manifest.json"
REPORT = WORK+"reports/sync-latest.json"
EXCEPTIONS = WORK+"exceptions.json"
SCHEMA = 1
def lines_bytes(rows):
    return b"".join((json.dumps(r, ensure_ascii=False, sort_keys=True)+"\n").encode("utf-8") for r in rows)


def source_fingerprint(record):
    content = {k:v for k,v in record.items() if k not in ("row","PTBR","source_fingerprint")}
    return sha(json.dumps(content, ensure_ascii=False, sort_keys=True).encode())


def batch_hash(rows):
    return sha(lines_bytes([{**row, "PTBR": ""} for row in rows]))


def parse_source(data):
    rows = []
    counts = {}
    for name, blob in sorted(data.items()):
        entries, _ = native.transform(name, blob)
        counts[name] = len(entries)
        for row in entries:
            row["source_fingerprint"] = source_fingerprint(row)
        rows.extend(entries)
    return rows, {"counts": counts, "language": "FR"}


def hashes(data):
    return {path: sha(raw) for path, raw in data.items()}


class Project:
    def __init__(self, root):
        self.root = Path(root).resolve()
        config_path = safe(self.root, WORK+"config.json")
        self.config = read_json(config_path) if config_path.exists() else {}
        self.source = read_json(self.path(WORK+"source-lock.json"))
        self.store = Store(self.root, **self.config.get("retention", {}))

    def path(self, rel):
        return safe(self.root, rel)

    def integrity(self):
        runtime = read_json(self.path(WORK+"runtime-support.json"))
        toolchain = self.path(WORK+"toolchain.json")
        if sha(canonical(toolchain.read_bytes())) != runtime["toolchain_sha256"]:
            raise Invalid("CHECKSUM_MISMATCH: toolchain.json (Git LF bytes)")
        spec = read_json(toolchain)
        required = {"native.py","toolkit.py","storage.py","context.py","release.py","source-lock.json",
                    "engine-shapes.json","tests/minimal.bin","docs/Genesis-FR.txt"}
        if set(spec["files"]) != {WORK+n for n in required}:
            raise Invalid("Incomplete toolchain inventory")
        for rel, expected in spec["files"].items():
            if not self.path(rel).is_file():
                raise Invalid("MISSING_DEPENDENCY: "+rel)
            raw = self.path(rel).read_bytes()
            if expected["mode"] == "git-lf":
                raw = canonical(raw)
            elif expected["mode"] != "binary":
                raise Invalid("Invalid integrity mode")
            if sha(raw) != expected["sha256"]:
                raise Invalid(f"CHECKSUM_MISMATCH: {rel}; restore reviewed tooling, do not rebaseline blindly")
        if sys.version_info < (3, 10):
            raise Invalid("MISSING_RUNTIME: Python >= 3.10 required")
        return runtime

    def load(self, deep=False):
        self.store.clean_state()
        manifest = read_json(self.path(MANIFEST))
        if manifest.get("schema") != SCHEMA or manifest.get("deployment") != DEPLOY:
            raise Invalid("Unsupported manifest schema/deployment")
        batches = manifest["batches"]
        if (len(set(batches)) != len(batches) or
                any(not re.fullmatch(r"batch-\d{4,}\.jsonl", v) for v in batches)):
            raise Invalid("Invalid/duplicate batch inventory")
        actual = sorted(p.name for p in self.path(WORK+"translations").glob("batch-*.jsonl"))
        if sorted(batches) != actual:
            raise Invalid("Batch inventory differs from manifest")
        records, membership, expected = [], {}, {MANIFEST: digest(self.path(MANIFEST))}
        for batch in batches:
            rel = WORK+"translations/"+batch
            raw = self.path(rel).read_bytes()
            expected[rel] = sha(raw)
            parsed = [json.loads(line) for line in raw.decode("utf-8").split("\n") if line.strip()]
            if len(parsed) > manifest["batch_size"]:
                raise Invalid(f"Batch exceeds cap: {batch}")
            for row in parsed:
                if row["id"] in membership:
                    raise Invalid(f"Duplicate ID: {row['id']}")
                membership[row["id"]] = batch
            records.extend(parsed)
            if batch_hash(parsed) != manifest["immutable"][batch]:
                raise Invalid("Immutable source field changed: "+batch)
            for row in parsed:
                if not isinstance(row["PTBR"], str):
                    raise Invalid("PTBR must be a string")
                if row["PTBR"]:
                    native.validate_text(row["FR"], row["PTBR"])
        files = manifest["source_sha256"]
        if len(records) != manifest["entries"] or manifest["generation"] != sha(json_bytes(files)):
            raise Invalid("Inconsistent generation or row count")
        if deep:
            if self.inventory("EN") != files or self.source["files"] != files:
                raise Invalid("SOURCE_CHANGED: check source-lock and sync the reviewed package")
            expected.update({"EN/"+name: value for name,value in files.items()})
            candidate, info = parse_source(self.read_source())
            accepted = {r["id"]: r for r in records}
            if info != manifest["profile"] or len(candidate) != len(records) or any(
                    row != {**accepted[row["id"]], "PTBR": ""} for row in candidate):
                raise Invalid("Native source mapping differs from accepted batches")
        return manifest, records, membership, expected

    def translation_hash(self, manifest):
        return sha(json_bytes({b: sha(canonical(self.path(WORK+"translations/"+b).read_bytes()))
                               for b in manifest["batches"]}))

    def status(self):
        storage = self.store.stats()
        if storage["protected"]:
            return {"recovery_required": True, "next": "recover", "storage": storage}
        manifest, rows, members, _ = self.load()
        exceptions = self.load_exceptions()
        kept, pending_ids = self.classify_rows(rows, exceptions)
        complete = len(rows)-len(pending_ids)
        if exceptions:
            by_id = {r["id"]: r["source_fingerprint"] for r in rows}
            stale = sum(1 for rid, exc in exceptions.items()
                        if rid not in by_id or exc.get("source_fingerprint") != by_id[rid])
        else:
            stale = 0
        output = "absent"
        if self.path(BUILD).exists() or (self.path("PTBR").exists() and any(self.path("PTBR").iterdir())):
            try:
                self.verify_output()
                output = "verified"
            except (Invalid, OSError, KeyError, ValueError):
                output = "stale-or-invalid"
        result = {"game": "Starfield — Star Wars Genesis", "generation": manifest["generation"],
                "entries": len(rows), "completed": complete, "pending": len(pending_ids),
                "kept_original": len(kept), "review_candidates": complete-len(kept),
                "stale_exceptions": stale,
                "batches": len(manifest["batches"]), "PTBR": output,
                "source_changed": self.inventory("EN") != manifest["source_sha256"],
                "next": pending_ids[0] if pending_ids else None,
                "pending_sample": pending_ids[:20],
                "storage": self.store.stats()}
        if self.path(REPORT).exists():
            result["last_sync"] = read_json(self.path(REPORT))["counts"]
        result["next_batch"] = members.get(result["next"])
        return result

    def read_source(self, root=None):
        root = Path(root).resolve() if root else self.path("EN")
        if root != self.path("EN") and (root.is_relative_to(self.root) or self.root.is_relative_to(root)):
            raise Invalid("OVERLAP: source and repository")
        data = {}
        for base, dirs, files in os.walk(root):
            for name in dirs+files:
                rel = (Path(base)/name).relative_to(root).as_posix()
                path = safe(root, rel)
                if path.is_file() and not (root != self.path("EN") and rel in ("meta.ini","README.txt")):
                    data[rel] = path.read_bytes()
        self.validate_source(data)
        return data

    def validate_source(self, data):
        if not data or len({k.casefold() for k in data}) != len(data):
            raise Invalid("Empty or conflicting source inventory")
        for path in data:
            safe(self.root,"EN/"+path)
        actual = hashes(data)
        pins = self.source["files"]
        if actual != pins:
            mismatch = sorted(k for k in actual.keys() | pins.keys() if actual.get(k)!=pins.get(k))
            raise Invalid("UNVERIFIED_SOURCE: expected reviewed Genesis FR package. Check source-lock.json: "+str(mismatch[:6]))

    def load_exceptions(self):
        """Reviewed exceptions that legitimately keep the source text: each
        entry is bound to one entry ID and the source_fingerprint it was
        reviewed against; a changed source invalidates the exception."""
        path = self.path(EXCEPTIONS)
        if not path.exists():
            return {}
        data = read_json(path)
        items = data.get("exceptions") if isinstance(data, dict) else None
        if data.get("schema") != 1 or not isinstance(items, list):
            raise Invalid("Invalid exceptions file: expected schema 1 with an exceptions list")
        result = {}
        for item in items:
            rid = item.get("id")
            if not isinstance(rid, str) or rid in result:
                raise Invalid("Invalid or duplicate exception ID: "+repr(rid))
            if not isinstance(item.get("source_fingerprint"), str) or not isinstance(item.get("reason"), str) or not item["reason"].strip():
                raise Invalid("Exception requires source_fingerprint and a nonempty reviewed reason: "+rid)
            result[rid] = item
        return result

    def classify_rows(self, rows, exceptions):
        """kept: source-text copies retained by a valid reviewed exception.
        pending: empty PTBR, or a copy of the source without a valid
        exception — a translated value that merely differs from FR is
        neither; it counts as complete here and is listed for review by
        sanitize."""
        kept, pending = {}, []
        for row in rows:
            ptbr = row["PTBR"]
            if not ptbr.strip():
                pending.append(row["id"])
                continue
            if not native.is_copy(row["FR"], ptbr):
                continue
            exc = exceptions.get(row["id"])
            if exc and exc.get("source_fingerprint") == row["source_fingerprint"]:
                kept[row["id"]] = exc
            else:
                pending.append(row["id"])
        return kept, pending

    def sync(self, data, *, initial=False, dry=False, batch_size=500, provenance=None):
        self.integrity()
        self.validate_source(data)
        files = hashes(data)
        generation = sha(json_bytes(files))
        current = self.inventory("EN")
        candidate, profile = parse_source(data)
        expected = {"EN/"+k: current.get(k) for k in files.keys() | current.keys()}
        previous, oldrows, members = None, [], {}
        if not self.path(MANIFEST).exists() and any(self.path(WORK+"translations").glob("batch-*.jsonl")):
            raise Invalid("MISSING_SNAPSHOT: restore manifest from Git before sync")
        if self.path(MANIFEST).exists():
            if initial:
                raise Invalid("EXISTS: extract refuses to overwrite progress; use sync")
            previous, oldrows, members, baseline = self.load()
            expected.update(baseline)
            if current not in (files, previous["source_sha256"]):
                raise Invalid("Conflicting changes under EN")
            batch_size = previous["batch_size"]
        elif not initial:
            raise Invalid("MISSING_SNAPSHOT: use extract for the first import")
        elif current and current != files:
            raise Invalid("Refusing to replace an existing EN tree")
        prior_files = previous["source_sha256"] if previous else {}
        if not 1 <= batch_size <= 500:
            raise Invalid("Batch size must be between 1 and 500")
        old = {r["id"]: r for r in oldrows}
        report = {"previous_generation": previous["generation"] if previous else None,
                  "generation": generation, "resources": {
                      "added": sorted(files.keys()-prior_files.keys()),
                      "modified": sorted(k for k in files.keys() & prior_files.keys() if files[k]!=prior_files[k]),
                      "removed": sorted(prior_files.keys()-files.keys())},
                  "counts": dict.fromkeys(["added", "modified", "removed", "moved", "unchanged", "preserved_translations"], 0),
                  "changes": [], "affected_batches": [], "validation": "passed",
                  "warnings": [], "next": "Review changes and translate only pending entries; build only when complete."}
        batches = {b: [] for b in previous["batches"]} if previous else {"batch-0001.jsonl": []}
        history = []
        reserved_counts = collections.Counter(members.values())
        for row in candidate:
            prior = old.pop(row["id"], None)
            kind = "added"
            if prior:
                if row["source_fingerprint"] == prior["source_fingerprint"]:
                    row["PTBR"] = prior["PTBR"]
                    kind = "moved" if (row["row"], row["table"]) != (prior["row"], prior["table"]) else "unchanged"
                    report["counts"]["preserved_translations"] += bool(row["PTBR"])
                else:
                    kind = "modified"
                    history.append({"generation": report["generation"], "classification": kind, "previous": prior})
                batch = members[row["id"]]
                reserved_counts[batch] -= 1
            else:
                batch = next(reversed(batches))
                # Include not-yet-visited retained rows when assessing capacity.
                reserved = reserved_counts[batch]
                if len(batches[batch])+reserved >= batch_size:
                    batch = f"batch-{max(int(b[6:-6]) for b in batches)+1:04d}.jsonl"
                    batches[batch] = []
            batches[batch].append(row)
            report["counts"][kind] += 1
            if previous and kind != "unchanged":
                report["changes"].append({"classification": kind, "id": row["id"], "source_file": row["source_file"],
                                          "batch": batch, "previous": prior, "current": row})
        for prior in old.values():
            report["counts"]["removed"] += 1
            change = {"generation": report["generation"], "classification": "removed", "previous": prior}
            history.append(change)
            report["changes"].append({**change, "id": prior["id"], "current": None,
                                      "source_file": prior["source_file"], "batch": members[prior["id"]]})
        # Preserve order/bytes of existing batches whenever membership is stable;
        # native reconstruction uses row locators rather than physical JSONL order.
        old_order = {r["id"]: i for i, r in enumerate(oldrows)}
        candidate_order = {r["id"]: i for i, r in enumerate(candidate)}
        for values in batches.values():
            values.sort(key=lambda r: old_order.get(r["id"], len(oldrows)+candidate_order[r["id"]]))
        manifest = {"schema": SCHEMA, "game": "Starfield — Star Wars Genesis", "deployment": DEPLOY,
                    "source_sha256": files, "generation": generation, "entries": len(candidate),
                    "batch_size": batch_size, "batches": list(batches), "profile": profile,
                    "provenance": {k:v for k,v in self.source.items() if k!="files"},
                    "immutable": {b:batch_hash(values) for b,values in batches.items()}}
        changes = {"EN/"+k:v for k,v in data.items()}
        changes.update({"EN/"+k:None for k in current.keys()-files.keys()})
        changes[MANIFEST] = json_bytes(manifest)
        for batch, values in batches.items():
            rel = WORK+"translations/"+batch
            new = lines_bytes(values)
            # Do not change an unaffected file just because it was authored with
            # another JSON spacing/key order or platform newline convention.
            if self.path(rel).exists():
                original_bytes = self.path(rel).read_bytes()
                if [json.loads(v) for v in original_bytes.decode("utf-8").split("\n") if v.strip()] == values:
                    new = original_bytes
            if digest(self.path(rel)) != sha(new):
                report["affected_batches"].append(batch)
            changes[rel] = new
        report["existing_pending"] = sum(not r["PTBR"] for r in oldrows)
        report["invalidated"] = sum(bool(h["previous"]["PTBR"]) for h in history if h["classification"]=="modified")
        report["pending"] = sum(not r["PTBR"] for r in candidate)
        unchanged = previous == manifest and current == files and not report["affected_batches"]
        report["status"] = "unchanged" if unchanged else "updated"
        if unchanged or dry:
            report["dry_run"] = dry
            return report
        if history:
            saved = json_bytes(history)
            changes[WORK+f"history/source-{sha(saved)}.json"] = saved
        # Durable catalog/history is versioned; local transaction backups are bounded.
        report["transaction"] = self.store.new_id()
        report["recovery_snapshot"] = WORK+".state/transactions/"+report["transaction"]
        from datetime import datetime, timezone
        report["created_utc"] = datetime.now(timezone.utc).isoformat()
        if not previous:
            report["initial_catalog"] = "translations/batch-*.jsonl"
        changes[REPORT] = json_bytes(report)
        changes[WORK+"reports/sync-latest.md"] = ("# Sincronização de fontes\n\n"
            +f"Origem anterior — {report['previous_generation'] or 'primeira importação'}\n\n"
            +f"Pendências anteriores — {report['existing_pending']}. Traduções invalidadas — {report['invalidated']}. Pendências atuais — {report['pending']}.\n\n"
            +"Lotes afetados — "+", ".join(report["affected_batches"])+"\n\n"
            +f"Geração: `{report['generation']}`\n\n"
            +"\n".join(f"- {k}: {v}" for k, v in report["counts"].items())
            +"\n\nConsulte sync-latest.json para IDs, textos anteriores e PT-BR histórico.\n").encode("utf-8")
        for key in changes:
            if key not in expected:
                expected[key] = digest(self.path(key))
        self.store.commit(changes, expected, "sync", transaction_id=report["transaction"])
        return report

    def apply(self, payload, replace=False, partial=False):
        self.integrity()
        manifest, rows, members, expected = self.load()
        if self.inventory("EN") != manifest["source_sha256"] or self.source["files"] != manifest["source_sha256"]:
            raise Invalid("SOURCE_CHANGED: run sync first")
        if payload.get("generation") != manifest["generation"]:
            raise Invalid("WRONG_GENERATION: payload must match accepted source generation")
        updates = payload.get("updates")
        if type(payload.get("expected_count")) is not int or not isinstance(updates, list) or not updates or not all(isinstance(u,dict) for u in updates) or len(updates) != payload.get("expected_count"):
            raise Invalid("Payload updates/expected_count mismatch")
        ids = [u.get("id") for u in updates]
        lookup = {r["id"]: r for r in rows}
        if len(ids) != len(set(ids)) or any(i not in lookup for i in ids):
            raise Invalid("Duplicate or unknown payload ID")
        exceptions = self.load_exceptions()
        accepted, rejected, changed = [], [], set()
        for update in updates:
            rid = update["id"]
            row = lookup[rid]
            try:
                if set(update) != {"id", "source_fingerprint", "PTBR"} or update["source_fingerprint"] != row["source_fingerprint"]:
                    raise Invalid("Immutable field or source fingerprint mismatch")
                native.validate_text(native.reference(row), update["PTBR"])
                if native.is_copy(row["FR"], update["PTBR"]):
                    exc = exceptions.get(rid)
                    if not (exc and exc.get("source_fingerprint") == row["source_fingerprint"]):
                        raise Invalid("UNTRANSLATED_COPY: PTBR repeats the source text (normalization-insensitive); "
                                      "leave it empty or register a reviewed exception in "+EXCEPTIONS)
                if row["PTBR"] and row["PTBR"] != update["PTBR"] and not replace:
                    raise Invalid("Already translated; use --replace after review")
                if row["PTBR"] != update["PTBR"]:
                    row["PTBR"] = update["PTBR"]
                    changed.add(members[rid])
                accepted.append(rid)
            except Invalid as e:
                rejected.append({"id": rid, "error": str(e)})
        if rejected and not partial:
            raise Invalid("No changes applied: "+json.dumps(rejected, ensure_ascii=False))
        changes = {WORK+"translations/"+b: lines_bytes([r for r in rows if members[r["id"]] == b]) for b in changed}
        txid = self.store.commit(changes, expected, "apply")
        return {"accepted": accepted, "rejected": rejected, "changed_batches": sorted(changed), "transaction": txid}

    def sanitize(self, dry=False):
        """Clear PTBR on untranslated copies (empty or FR-identical without a
        valid reviewed exception) so they become pending again. Values that
        differ from FR are never touched; they are reported as review
        candidates. Dry run only reports counts by batch and format."""
        self.integrity()
        manifest, rows, members, expected = self.load()
        exceptions = self.load_exceptions()
        by_batch, by_table = collections.Counter(), collections.Counter()
        cleared_by_batch = collections.defaultdict(list)
        kept, review = 0, 0
        for row in rows:
            ptbr = row["PTBR"]
            if not ptbr.strip():
                continue
            rid = row["id"]
            if native.is_copy(row["FR"], ptbr):
                exc = exceptions.get(rid)
                if exc and exc.get("source_fingerprint") == row["source_fingerprint"]:
                    kept += 1
                    continue
                by_batch[members[rid]] += 1
                by_table[row["table"]] += 1
                cleared_by_batch[members[rid]].append(rid)
            else:
                review += 1
        cleared_count = sum(len(ids) for ids in cleared_by_batch.values())
        already_pending = len(rows)-sum(bool(r["PTBR"].strip()) for r in rows)
        report = {"generation": manifest["generation"], "entries": len(rows),
                  "copies_detected": cleared_count,
                  "kept_by_exception": kept, "review_candidates": review,
                  "already_pending": already_pending,
                  "pending_after": already_pending+cleared_count,
                  "by_table": dict(by_table), "by_batch": dict(by_batch), "dry_run": dry}
        if dry:
            return report
        changes = {WORK+"translations/"+b: lines_bytes(
                       [{**r, "PTBR": ""} if r["id"] in ids else r
                        for r in rows if members[r["id"]] == b])
                   for b, ids in sorted(cleared_by_batch.items())}
        report["transaction"] = self.store.new_id()
        changes[WORK+"reports/sanitize-latest.json"] = json_bytes(report)
        changes[WORK+"reports/sanitize-latest.md"] = (
            "# Saneamento de cópias não traduzidas\n\n"
            f"- Cópias detectadas (PTBR limpo): {report['copies_detected']}\n"
            f"- Mantidas por exceção revisada: {report['kept_by_exception']}\n"
            f"- Candidatos a revisar (PTBR difere do FR): {report['review_candidates']}\n"
            f"- Já pendentes antes: {report['already_pending']}\n"
            f"- Pendentes após: {report['pending_after']}\n\n"
            "Formatos: "+", ".join(f"{k}={v}" for k, v in sorted(report["by_table"].items()))+"\n\n"
            f"Geração: `{report['generation']}`\n"
            "\nDetalhe por lote e formato em sanitize-latest.json.\n").encode("utf-8")
        for key in changes:
            if key not in expected:
                expected[key] = digest(self.path(key))
        self.store.commit(changes, expected, "sanitize", transaction_id=report["transaction"])
        return report

    def build(self):
        self.integrity()
        manifest, rows, _, expected = self.load(deep=True)
        _, pending_ids = self.classify_rows(rows, self.load_exceptions())
        if pending_ids:
            raise Invalid("INCOMPLETE: "+str(len(pending_ids))+" entries still pending (empty PTBR or untranslated copy); "
                          "first: "+pending_ids[0]+"; previous PTBR preserved")
        outputs = native.build(self.read_source(), rows)
        receipt = {"schema": SCHEMA, "complete": True, "entries": len(rows), "completed": len(rows),
                   "generation": manifest["generation"], "source_sha256": manifest["source_sha256"],
                   "translations_sha256": self.translation_hash(manifest),
                   "manifest_sha256": sha(canonical(self.path(MANIFEST).read_bytes())),
                   "profile": manifest["profile"], "provenance": manifest["provenance"],
                   "toolchain_sha256": sha(canonical(self.path(WORK+"toolchain.json").read_bytes())),
                   "outputs": {name: sha(data) for name, data in outputs.items()},
                   "in_game_verified": False}
        changes = {"PTBR/"+name: data for name, data in outputs.items()}
        changes[BUILD] = json_bytes(receipt)
        previous = self.inventory("PTBR")
        if previous and (not self.path(BUILD).exists() or read_json(self.path(BUILD))["outputs"] != previous):
            raise Invalid("Unexpected PTBR inventory; restore previous complete build")
        for name in previous.keys()-outputs.keys():
            changes["PTBR/"+name] = None
        for rel in changes:
            expected[rel] = digest(self.path(rel))
        return {"transaction": self.store.commit(changes, expected, "build"), "build": receipt}

    def inventory(self, prefix):
        folder = self.path(prefix)
        result = {}
        folded = set()
        for base, dirs, files in os.walk(folder, followlinks=False):
            for name in dirs+files:
                safe(self.root, (Path(base)/name).relative_to(self.root).as_posix())
            for name in files:
                p = Path(base)/name
                rel = p.relative_to(folder).as_posix()
                if rel.casefold() in folded:
                    raise Invalid("Case-folded output collision")
                folded.add(rel.casefold())
                result[rel] = digest(p)
        return result

    def verify_output(self):
        self.integrity()
        self.store.clean_state()
        manifest = read_json(self.path(MANIFEST))
        if sorted(manifest["batches"]) != sorted(p.name for p in self.path(WORK+"translations").glob("batch-*.jsonl")):
            raise Invalid("Batch inventory mismatch")
        receipt = read_json(self.path(BUILD))
        expected_outputs = set(self.source["files"])
        _, rows, _, _ = self.load()
        _, pending_ids = self.classify_rows(rows, self.load_exceptions())
        if pending_ids:
            raise Invalid("INVALID_OUTPUT: "+str(len(pending_ids))+" pending translations "
                          "(empty PTBR or untranslated copy); first: "+pending_ids[0])
        if (receipt.get("schema") != SCHEMA or receipt.get("complete") is not True
                or not manifest["entries"] or manifest["entries"] != len(rows)
                or receipt.get("entries") != manifest["entries"] or receipt.get("completed") != manifest["entries"]
                or receipt.get("generation") != manifest["generation"]
                or receipt.get("source_sha256") != self.inventory("EN")
                or receipt.get("source_sha256") != self.source["files"]
                or receipt.get("source_sha256") != manifest["source_sha256"]
                or receipt.get("manifest_sha256") != sha(canonical(self.path(MANIFEST).read_bytes()))
                or receipt.get("translations_sha256") != self.translation_hash(manifest)
                or receipt.get("toolchain_sha256") != sha(canonical(self.path(WORK+"toolchain.json").read_bytes()))
                or receipt.get("profile") != manifest["profile"]
                or receipt.get("provenance") != manifest["provenance"]
                or set(receipt.get("outputs", {})) != expected_outputs
                or self.inventory("PTBR") != receipt["outputs"]):
            raise Invalid("INVALID_OUTPUT: incomplete, stale, tampered or inconsistent build")
        return receipt

    def package(self, destination=None):
        receipt = self.verify_output()
        destination = Path(destination) if destination else self.path("PTBR.zip")
        if destination.is_symlink() or destination.name != "PTBR.zip":
            raise Invalid("Unsafe package destination")
        if destination.resolve().is_relative_to(self.path("PTBR")) or destination.resolve().is_relative_to(self.path("EN")):
            raise Invalid("Package destination may not overlap native trees")
        import tempfile
        with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
            staged = Path(tmp)/"PTBR.zip"
            self.write_zip(staged, receipt)
            self.verify_zip(staged, receipt)
            os.replace(staged, destination)
        return {"zip": str(destination), "sha256": digest(destination), "files": list(receipt["outputs"])}

    def write_zip(self, destination, receipt):
        with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as z:
            for rel in sorted(receipt["outputs"]):
                info = zipfile.ZipInfo(rel, (2020, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100644 << 16
                z.writestr(info, self.path("PTBR/"+rel).read_bytes())

    @staticmethod
    def verify_zip(path, receipt):
        with zipfile.ZipFile(path) as z:
            if z.testzip() or len(z.namelist()) != len(set(z.namelist())) or set(z.namelist()) != set(receipt["outputs"]):
                raise Invalid("ZIP inventory mismatch or duplicate members")
            for rel, expected in receipt["outputs"].items():
                if sha(z.read(rel)) != expected:
                    raise Invalid("ZIP member checksum mismatch")

    def doctor(self, require_arm64=True):
        self.integrity()
        if require_arm64 and (platform.system() != "Linux" or platform.machine().lower() not in {"aarch64", "arm64"}):
            raise Invalid(f"UNSUPPORTED_ARCHITECTURE: expected Linux ARM64; found {platform.system()} {platform.machine()}")
        try:
            path = "Strings/fixture_en.strings"
            data = {path:self.path(WORK+"tests/minimal.bin").read_bytes()}
            rows, _ = parse_source(data)
            for row in rows:
                row["PTBR"] = "Áçã"
            if "Áçã".encode() not in native.build(data, rows)[path]:
                raise Invalid("Fixture rewrite failed")
        except (ValueError, KeyError, OSError) as e:
            raise Invalid(f"MALFORMED_TEST_DATA: {e}")
        if not self.path(MANIFEST).exists():
            raise Invalid("MISSING_SNAPSHOT: missing translations manifest")
        self.load(deep=True)
        return {"doctor": "passed", "system": platform.system(), "architecture": platform.machine(),
                "python": platform.python_version(), "dependencies": "stdlib only",
                "read_only": True, "arm64_execution": require_arm64,
                "in_game_test": "not performed"}


def validate_game(project, root):
    root = Path(root).resolve()
    if root.is_relative_to(project.root) or project.root.is_relative_to(root):
        raise Invalid("OVERLAP: use a separate Genesis FR distribution")
    meta = safe(root, "meta.ini").read_text("utf8")
    for line in ("gameName=Starfield","modid=17913","version="+project.source["edition"].split()[-1]):
        if line not in meta.splitlines():
            raise Invalid("Wrong Genesis FR package: "+line)
    return project.read_source(root), {"kind":"verified Genesis FR"}


def discover_game(project):
    roots = []
    local = project.path(WORK+".state/local-install.json")
    if local.exists():
        roots.append(Path(read_json(local)["game_root"]))
    if os.getenv("GENESIS_FR_ROOT"):
        roots.append(Path(os.environ["GENESIS_FR_ROOT"]))
    for parent in [Path.home()/"Downloads", project.root.parent.parent.parent/"Downloads"]:
        roots.extend(parent.glob("Genesis FR *"))
    valid = []
    for root in set(p.resolve() for p in roots):
        try:
            valid.append((root, *validate_game(project, root)))
        except (OSError, ValueError):
            continue
    if len(valid)!=1:
        raise Invalid("AUTODISCOVERY: expected one verified package. Use --game-root pointing to the extracted Genesis FR folder")
    return valid[0]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["extract", "sync", "update-sources", "check", "diff", "status", "resume", "apply", "sanitize", "build", "verify-output", "package", "doctor", "gc", "recover", "rollback", "docs-status"])
    parser.add_argument("--game-root")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--source-file")
    group.add_argument("--source-root")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--batch-size", type=int, default=500)
    parser.add_argument("--payload")
    parser.add_argument("--replace", action="store_true")
    parser.add_argument("--partial", action="store_true")
    parser.add_argument("--break-lock", action="store_true")
    parser.add_argument("--local", action="store_true", help="doctor: validate locally without requiring Linux ARM64")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        project = Project(Path(__file__).resolve().parent.parent)
        command = args.command
        source_commands = {"extract", "sync", "update-sources", "diff"}
        if command != "extract" and args.batch_size != 500:
            raise Invalid("--batch-size requires extract")
        if args.dry_run and command not in source_commands | {"gc", "sanitize"}:
            raise Invalid("--dry-run is supported only by extract/sync/update-sources/diff/gc/sanitize")
        if args.game_root and (args.source_file or args.source_root):
            raise Invalid("Choose either --game-root or a source snapshot")
        if args.game_root and command not in source_commands:
            raise Invalid("--game-root requires a source command")
        if (args.source_file or args.source_root) and command not in {"extract", "sync", "diff"}:
            raise Invalid("--source-file/--source-root require extract/sync/diff")
        if (args.payload or args.replace or args.partial) and command != "apply":
            raise Invalid("--payload/--replace/--partial require apply")
        if args.local and command != "doctor":
            raise Invalid("--local requires doctor")
        write = command in {"extract", "sync", "update-sources", "apply", "sanitize", "build", "rollback", "recover", "package", "gc"} and not args.dry_run
        if not write and project.path(WORK+".state/operation.lock").exists() and command!="status":
            raise Invalid("LOCKED: wait for the active writer")
        if args.break_lock:
            if command != "recover":
                raise Invalid("--break-lock is only valid with recover")
            project.store.break_lock()
        import contextlib
        with project.store.lock() if write else contextlib.nullcontext():
            if command in {"extract", "sync", "update-sources", "diff"}:
                game = None
                provenance = None
                if args.game_root or command == "update-sources":
                    if args.game_root:
                        game = Path(args.game_root).resolve()
                        data, provenance = validate_game(project, game)
                    else:
                        game, data, provenance = discover_game(project)
                elif args.source_file or args.source_root:
                    if args.source_file:
                        source = Path(args.source_file).resolve()
                        paths = [k for k in project.source["files"] if Path(k).name == source.name]
                        if len(paths)!=1 or source.is_relative_to(project.root):
                            raise Invalid("Ambiguous or overlapping source file")
                        data = {k: (source if k==paths[0] else project.path("EN/"+k)).read_bytes()
                                for k in project.source["files"]}
                    else:
                        data = project.read_source(args.source_root)
                elif command == "diff" and project.path(REPORT).exists():
                    result = read_json(project.path(REPORT))
                    result["accepted_generation_now"] = read_json(project.path(MANIFEST))["generation"]
                    result["candidate_source_sha256"] = sha(json_bytes(project.inventory("EN")))
                    result["report_matches_current_source"] = result["generation"] == result["candidate_source_sha256"]
                    if not args.json:
                        result = {k:v for k,v in result.items() if k not in ("changes","resources","affected_batches")}
                    print(json.dumps(result, ensure_ascii=False, indent=2))
                    return 0
                else:
                    data = project.read_source()
                result = project.sync(data, initial=command == "extract", dry=args.dry_run or command == "diff", batch_size=args.batch_size, provenance=provenance)
                if game:
                    result["detected_game_root"] = str(game)
                    result["provenance"] = provenance
                if game and write:
                    from storage import durable
                    local_path = project.path(WORK+".state/local-install.json")
                    local_data = json_bytes({"game_root": str(game)})
                    if digest(local_path) != sha(local_data):
                        durable(local_path, local_data)
            elif command in {"status", "resume"}:
                result = project.status()
            elif command == "check":
                project.integrity()
                project.load(deep=True)
                result = project.status()
                result["check"] = "passed"
            elif command == "apply":
                if not args.payload:
                    raise Invalid("apply requires --payload <JSON>")
                result = project.apply(read_json(Path(args.payload)), args.replace, args.partial)
            elif command == "sanitize":
                result = project.sanitize(dry=args.dry_run)
            elif command == "build":
                result = project.build()
            elif command == "verify-output":
                result = project.verify_output()
            elif command == "package":
                result = project.package()
            elif command == "doctor":
                result = project.doctor(not args.local)
            elif command == "gc":
                result = {"dry_run": args.dry_run, "eligible": project.store.gc(args.dry_run)}
            elif command == "recover":
                result = {"restored": project.store.recover()}
            elif command == "rollback":
                result = {"transaction": project.store.rollback()}
            else:
                from release import Client, REPOSITORY, SEMVER, docs_status
                client = Client(os.environ.get("GITHUB_TOKEN", ""))
                published = [r for r in client.releases() if not r.get("draft") and not r.get("prerelease") and SEMVER.fullmatch(r["tag_name"])]
                published.sort(key=lambda r: tuple(map(int, SEMVER.fullmatch(r["tag_name"]).groups())))
                latest = client.request("GET", f"/releases/{published[-1]['id']}") if published else None
                result = docs_status(project, latest)
        displayed = result
        if not args.json and isinstance(result, dict) and "changes" in result:
            displayed = {k: v for k, v in result.items() if k not in ("changes","affected_batches","resources")}
            displayed["detailed_report"] = "stdout with --json" if result.get("dry_run") else REPORT
        print(json.dumps(displayed, ensure_ascii=False, indent=2))
        return 1 if command == "apply" and result["rejected"] else 0
    except (Invalid, OSError, KeyError, TypeError, AttributeError, ValueError) as e:
        print(json.dumps({"error": str(e), "command": args.command}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
