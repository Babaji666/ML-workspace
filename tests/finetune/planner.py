"""Independent Python oracle for the Stage 11A JSONL and split formats."""

import json
import re
from hashlib import sha256
from unicodedata import normalize

from ml_workspace.bounded_json import check_depth, unique_fields

FIELDS = ("id", "instruction", "response", "input", "group")
PARTITIONS = ("train", "validation", "test")
JS_WHITESPACE = (
    "\t\n\v\f\r \xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006"
    "\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
)


def utf16(value):
    return value.encode("utf-16-be")


def digest(value):
    encoded = json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return sha256(encoded.encode("utf-8")).hexdigest()


def parse_record(line):
    check_depth(line, limit=1)
    record = json.loads(line, object_pairs_hook=unique_fields)
    if not isinstance(record, dict) or record.keys() - set(FIELDS):
        raise ValueError("Expected a flat object with known fields")
    result = {}
    for name in FIELDS:
        value = record.get(name, "")
        if not isinstance(value, str) or len(utf16(value)) > 8192:
            raise ValueError("Expected bounded Unicode strings")
        result[name] = normalize("NFC", value.strip(JS_WHITESPACE))
    if any(not result[name] for name in FIELDS[:3]) or ("group" in record and not result["group"]):
        raise ValueError("Missing required field or blank group")
    return result


def preview(raw, seed):
    if type(seed) is not int or not 0 <= seed <= 0xFFFFFFFF:
        raise ValueError("Invalid split seed")
    if not 0 < len(raw) <= 256 * 1024:
        raise ValueError("Invalid source size")
    raw = bytes(raw)
    source = re.sub(r"\r?\n\Z", "", raw.decode("utf-8"))
    lines = re.split(r"\r?\n", source)
    if len(lines) > 1000:
        raise ValueError("Too many records")
    records = sorted(map(parse_record, lines), key=lambda row: utf16(row["id"]))
    parents = {}
    prompts = {}
    labels = {}

    def root(key):
        while key in parents:
            key = parents[key]
        return key

    def connect(left, right):
        a, b = sorted((root(left), root(right)), key=utf16)
        if a != b:
            parents[b] = a

    ids = set()
    for record in records:
        key = record["id"]
        if key in ids:
            raise ValueError("Duplicate example ID")
        ids.add(key)
        prompt = (record["instruction"], record["input"])
        prior = prompts.setdefault(prompt, record)
        if record["response"] != prior["response"]:
            raise ValueError("Conflicting responses for the same prompt")
        connect(key, prior["id"])
        if record["group"]:
            connect(key, labels.setdefault(record["group"], key))

    grouped = {}
    for record in records:
        key = record["id"]
        grouped.setdefault(root(key), []).append(key)
    components = list(grouped.values())
    membership = {name: [] for name in PARTITIONS}
    for component in components:
        bucket = int(digest(["group-hash-v1", seed, component])[:8], 16) / 2**32
        name = "train" if bucket < 0.6 else "validation" if bucket < 0.8 else "test"
        membership[name].extend(component)
    for values in membership.values():
        values.sort(key=utf16)
    raw_digest = sha256(raw).hexdigest()
    logical = digest(["instruction-v1", records])
    split = digest(["group-hash-v1", seed, components, membership])
    return {
        "rawDigest": raw_digest,
        "logicalDigest": logical,
        "membershipDigest": split,
        "receipt": digest(["split-receipt-v1", raw_digest, logical, split]),
        "components": components,
        "membership": membership,
        "empty": [name for name, ids in membership.items() if not ids],
    }
