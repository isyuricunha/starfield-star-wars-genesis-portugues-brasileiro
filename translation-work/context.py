"""Inspect nearby source entries and optional unapproved legacy text."""
import argparse
import json
import re
from pathlib import Path
import sys

sys.dont_write_bytecode = True
from native import Invalid, transform, evidence
from storage import safe
from toolkit import Project, WORK, MANIFEST, read_json


def roles(text):
    """Report literal grammatical evidence, never infer a person's identity."""
    clues = {}
    for role, pattern in (
        ("speaker", r"\bje suis (?:très )?(?:contente|heureuse|désolée|prête|seule)\b"),
        ("addressee", r"\b(?:tu|vous)\b"),
        ("referent", r"\b(?:il|elle|ils|elles)\b"),
    ):
        evidence = re.findall(pattern, text, flags=re.I)
        clues[role] = sorted(set(evidence)) or "unknown"
    if re.search(r"<Alias=Player>", text, re.I):
        clues["player"] = "dynamic"
    return clues


def inspect(project, rid, legacy=None):
    project.integrity()
    manifest = read_json(project.path(MANIFEST))
    name, key = rid.split("#", 1)
    if name not in manifest["source_sha256"]:
        raise Invalid("Unknown source file")
    raw = project.path("EN/"+name).read_bytes()
    from storage import sha
    if sha(raw) != manifest["source_sha256"][name]:
        raise Invalid("Source changed, run check")
    rows, _ = transform(name, raw)
    row = next((r for r in rows if r["id"] == rid), None)
    if not row:
        raise Invalid("Unknown source ID")
    pos = row["row"]
    result = {"id": rid, "source": row["FR"], "metadata": row.get("context", {}),
              "clues": evidence(name, key, row["FR"]),
              **roles(row["FR"]),
              "nearby_in_file": [(r["key"],r["FR"]) for r in rows[max(0,pos-2):pos+3]]}
    if legacy:
        path = safe(legacy, name)
        if not path.is_file():
            raise Invalid("No legacy resource for this path")
        others, _ = transform(name, path.read_bytes())
        match = next((r for r in others if r["id"] == rid), None)
        if match:
            result["legacy_unreviewed"] = match["FR"]
            result["legacy_metadata"] = match.get("context", {})
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("id")
    parser.add_argument("--legacy", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(inspect(Project(Path(__file__).resolve().parents[1]), args.id, args.legacy),
                         ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))
