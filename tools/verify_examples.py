"""Recompute the reference and the hash of the board's little-endian RAM mirror offline."""
import hashlib
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "labs/observer"))
from cases import CAT, vectors

source = ROOT / "examples"
captured = json.loads((source / "checkpoints.json").read_text())
proof = json.loads((source / "evidence.json").read_text())
if set(captured) != set(CAT):
    raise ValueError("Incomplete archive")
mirror = bytearray()
seq = 0
for key, item in CAT.items():
    rows, expected = vectors(key)
    records = captured[key]
    if len(records) != len(rows):
        raise ValueError("Wrong trace length: " + key)
    for index, (row, ref, event) in enumerate(zip(rows, expected, records)):
        seq += 1
        value = tuple(event["values"])
        if ref is None:
            a, b, channel, selected = value
            match = a in (0,1) and b in (0,1) and channel == row[0] and selected == (a,b)[channel]
        else:
            match = value == ref
        if not match or list(row) != event["input"]:
            raise ValueError(f"Checkpoint mismatch: {key} {index+1}")
        mirror.extend(struct.pack("<7i", seq, item["id"], index, *value))
if seq != proof["checks"] or hashlib.sha256(mirror).hexdigest() != proof["ram_readback_sha256"]:
    raise ValueError("RAM mirror mismatch")
print(f"PASS {len(CAT)} scenarios, {seq} archived checkpoints, RAM SHA-256 matches")
