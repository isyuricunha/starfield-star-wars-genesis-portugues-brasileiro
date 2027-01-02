"""Lossless localization adapter for the reviewed Genesis FR package."""
import collections
import json
from pathlib import Path
import re
import struct
import unicodedata
import zlib

DEPLOY = "MO2/Data"
SHAPES = json.loads(Path(__file__).with_name("engine-shapes.json").read_text("utf8"))
FIELDS = {kind.encode(): set(tags.encode().split()) for kind, tags in SHAPES["esm"].items()}
TOKENS = re.compile(
    r"<[^<>\r\n]+>|\{[^{}\r\n]*\}|\[[A-Za-z_]+=[^\]]+\]|"
    r"https?://\S+|\\[nrt\\]|%(?:\d+\$)?[-+#0 ]*\d*(?:\.\d+)?[difusxXg%]|"
    r"[\x00-\x1f]|\$\w+|\|\|"
)


class Invalid(ValueError):
    pass


def require(ok, message):
    if not ok:
        raise Invalid(message)


def reference(row):
    return row["FR"]


def validate_text(source, value):
    require(isinstance(value, str) and value.strip(), "Expected nonempty PTBR")
    require(TOKENS.findall(source) == TOKENS.findall(value), "Protected syntax or control codes changed")
    require(len(value.encode("utf8")) < 65535, "Native text too long")


def is_copy(source, value):
    """True when value repeats the source text: byte-identical, or equal
    after Unicode normalization and whitespace/line-break folding. Keeps an
    untranslated copy from ever counting as reviewed PT-BR output."""
    if value == source:
        return True
    def fold(text):
        text = unicodedata.normalize("NFKC", text).replace("\r\n", "\n").replace("\r", "\n")
        text = "".join(ch for ch in text if unicodedata.category(ch) != "Cf")
        return " ".join(text.split())
    return fold(source) == fold(value)


def evidence(table, key, source, labels=None):
    clues = {}
    match = re.search(r"(?:Script|Speaker_)(\w+)", table+" "+key)
    if match:
        name = match[1]
        clues["identity_hint"] = [match[0], (labels or {}).get("Speaker_"+name)]
    if re.search(r"(?i)\b(player|joueur|joueuse)\b|<Alias=Player", source):
        clues["player"] = "dynamic"
    pronouns = re.findall(r"(?i)\b(je|moi|il|elle|vous|tu|he|she|you|I)\b", source)
    if pronouns:
        clues["pronouns"] = sorted(set(pronouns))
    return clues


def framed(data):
    require(len(data) <= 65535, "16-bit field overflow")
    return struct.pack("<H", len(data))+data


def interface(raw, emit):
    require(raw.startswith(b"\xff\xfe"), "Missing UTF-16LE BOM")
    lines = raw[2:].decode("utf-16le").splitlines(keepends=True)
    labels = dict(line.rstrip("\r\n").split("\t", 1) for line in lines)
    seen = {}
    result = []
    for line in lines:
        key, tail = line.split("\t", 1)
        text = tail.rstrip("\t\r\n")
        require(key.startswith("$") and seen.setdefault(key, text) == text, "Conflicting interface key "+key)
        value = emit(key, text, evidence("interface", key, text, labels), duplicate=True)
        result.append(key+"\t"+value+tail[len(text):])
    return b"\xff\xfe"+"".join(result).encode("utf-16le")


def strings(raw, sized, emit):
    count, length = struct.unpack_from("<II", raw)
    start = 8+count*8
    require(start+length == len(raw), "STRINGS header/size mismatch")
    directory = bytearray()
    pool = bytearray()
    seen = set()
    changed = False
    for key, offset in struct.iter_unpack("<II", raw[8:start]):
        require(key not in seen and offset < length, "Duplicate key or invalid string offset")
        seen.add(key)
        pos = start+offset
        first = pos+4 if sized else pos
        end = raw.index(b"\0", first)
        if sized:
            require(struct.unpack_from("<I", raw, pos)[0] == end-first+1, "Invalid string length")
        text = raw[first:end].decode("utf8")
        value = emit(str(key), text)
        changed |= value != text
        directory.extend(struct.pack("<II", key, len(pool)))
        data = value.encode("utf8")+b"\0"
        if sized:
            pool.extend(struct.pack("<I", len(data)))
        pool.extend(data)
    if not changed:
        return raw
    return struct.pack("<II", count, len(pool))+directory+pool


def script(path, raw, emit):
    require(raw[:8] == bytes.fromhex("dec057fa030c0400"), "Unsupported Papyrus header")
    pos = 16
    for _ in range(3):
        pos += 2+struct.unpack_from("<H", raw, pos)[0]
    count = struct.unpack_from("<H", raw, pos)[0]
    pos += 2
    slots = SHAPES["pex"][path]
    require(max(slots) < count, "Missing PEX string")
    output = bytearray(raw[:pos])
    for index in range(count):
        size = struct.unpack_from("<H", raw, pos)[0]
        pos += 2
        data = raw[pos:pos+size]
        pos += size
        if index in slots:
            data = emit(str(index), data.decode("utf8"), {"script": Path(path).stem}).encode("utf8")
        output.extend(framed(data))
    require(pos < len(raw), "Truncated PEX")
    return bytes(output)+raw[pos:]


def fields(kind, fid, data, emit):
    tags = FIELDS.get(kind, ())
    pos = 0
    parts = []
    counts = collections.Counter()
    context = {}
    parameter = None
    while pos < len(data):
        begin = pos
        tag, size = struct.unpack_from("<4sH", data, pos)
        pos += 6
        large = tag == b"XXXX"
        if large:
            require(size == 4, "Invalid XXXX")
            size, tag = struct.unpack_from("<I4s", data, pos)
            pos += 10
        end = pos+size
        require(end <= len(data), "Subrecord exceeds record")
        if tag == b"EDID":
            context["EDID"] = data[pos:end].rstrip(b"\0").decode("utf8", "backslashreplace")
        if kind == b"INFO" and tag in (b"ANAM", b"DNAM", b"SNAM", b"TRDT", b"CTDA"):
            context.setdefault(tag.decode(), []).append(data[pos:end].hex())
        if tag == b"EPFT":
            parameter = data[pos:end]
        action = kind == b"PERK" and tag == b"EPFD" and parameter == b"\x07"
        if action or tag in tags or tag in (b"FULL", b"DESC") or (
                kind == b"GMST" and tag == b"DATA" and context.get("EDID","").startswith("s")):
            counts[tag] += 1
            parts.append((begin, pos, end, tag, counts[tag], large))
        pos = end
    out = bytearray()
    cursor = 0
    for begin, pos, end, tag, ordinal, large in parts:
        field = data[pos:end]
        if not field.endswith(b"\0") or b"\0" in field[:-1]:
            continue
        key = f"{kind.decode()}:{fid:08X}:{tag.decode()}:{ordinal}"
        # Two reviewed legacy fields in the supplied package.
        suffix = b"\x85\x8f" if key == "MISC:000777FD:FULL:1" and field.endswith(b"\x85\x8f\0") else b""
        codec = "cp1252" if field == b"Caf\xe9 et th\xe9 Prime\0" else "utf8"
        text = field[:len(field)-1-len(suffix)].decode(codec)
        if not text.strip() or any(ord(c)<32 and c not in "\t\r\n" for c in text):
            continue
        clues = dict(context)
        if counts[tag] > 1:
            clues["occurrences"] = counts[tag]
        if kind == b"INFO":
            clues.update(evidence(context.get("EDID",""), key, text))
        value = emit(key, text, clues)
        if value != text:
            out.extend(data[cursor:begin])
            blob = value.encode("utf8")+suffix+b"\0"
            if large:
                out.extend(data[begin:begin+6]+struct.pack("<I",len(blob))+data[pos-6:pos]+blob)
            else:
                out.extend(tag+framed(blob))
            cursor = end
    return bytes(out)+data[cursor:] if cursor else data


def esm(raw, emit):
    require(raw[:4] == b"TES4" and not struct.unpack_from("<I",raw,8)[0]&128, "Expected inline TES4 plugin")

    def walk(start, limit, depth):
        require(depth < 64, "Invalid group nesting")
        output = bytearray()
        cursor = pos = start
        while pos < limit:
            kind, size, flags, fid = struct.unpack_from("<4sIII", raw, pos)
            group = kind == b"GRUP"
            end = pos+size+(0 if group else 24)
            require(pos+24 <= end <= limit, "Invalid plugin record boundary")
            body = None
            if group:
                body = walk(pos+24, end, depth+1)
            else:
                compressed = flags & 0x40000
                data = raw[pos+24:end]
                if compressed:
                    declared = struct.unpack_from("<I", data)[0]
                    data = zlib.decompress(data[4:])
                    require(len(data) == declared, "Invalid compressed record size")
                if kind in FIELDS or kind == b"GMST" or b"FULL" in data or b"DESC" in data:
                    result = fields(kind, fid, data, emit)
                    if result != data:
                        body = struct.pack("<I",len(result))+zlib.compress(result) if compressed else result
            if body is not None:
                output.extend(raw[cursor:pos+4])
                output.extend(struct.pack("<I",len(body)+(24 if group else 0)))
                output.extend(raw[pos+8:pos+24])
                output.extend(body)
                cursor = end
            pos = end
        if cursor != start:
            return bytes(output)+raw[cursor:limit]
        return None

    result = walk(0, len(raw), 0)
    return raw if result is None else result


def transform(path, raw, replacements=None):
    rows = {}
    table = Path(path).suffix.lower()[1:]

    def emit(key, text, context=None, duplicate=False):
        if not text.strip():
            return text
        rid = path+"#"+key
        if rid in rows:
            require(duplicate and rows[rid]["FR"] == text, "Ambiguous identity "+rid)
        else:
            row = {"id": rid, "source_file": path, "table": table, "key": key,
                   "row": len(rows), "FR": text, "PTBR": ""}
            if context:
                row["context"] = context
            rows[rid] = row
        if replacements is None:
            return text
        value = replacements[rid]
        validate_text(text, value)
        return value

    try:
        if table == "esm":
            output = esm(raw, emit)
        elif table == "pex":
            output = script(path, raw, emit)
        elif path == "interface/translate_en.txt":
            output = interface(raw, emit)
        elif table in {"strings","dlstrings","ilstrings"}:
            output = strings(raw, table != "strings", emit)
        else:
            raise Invalid("Unknown format")
    except (ValueError, KeyError, struct.error, zlib.error) as exc:
        raise Invalid(f"{path}: {exc}") from exc
    if replacements is None:
        require(output == raw, "Round-trip failed "+path)
    return list(rows.values()), output


def build(data, rows):
    by_path = collections.defaultdict(dict)
    for row in rows:
        by_path[row["source_file"]][row["id"]] = row["PTBR"]
    output = {}
    for path, raw in data.items():
        values = by_path[path]
        _, blob = transform(path, raw, values)
        parsed, _ = transform(path, blob)
        require({r["id"]: r["FR"] for r in parsed} == values, "Native reparse mismatch "+path)
        output[path] = blob
    return output
