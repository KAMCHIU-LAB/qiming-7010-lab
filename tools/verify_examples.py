"""Verify the published exhibits and replay the board checkpoints offline."""
import hashlib
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "labs/observer"))
from cases import CAT, vectors
from tools.evidence import (ARTIFACTS, CHIP_ID, CPU, EXHIBITS, RAW_FILES, RTL_CASES, SCHEMA_VERSION,
                            check_artifact, check_provenance, read_json, require, valid_sha256)

MANIFEST = "evidence.json"


def check_tree(source, allow_missing=False):
    expected_files = ARTIFACTS | {MANIFEST}
    expected_dirs = set(EXHIBITS)
    if allow_missing and not source.exists() and not source.is_symlink():
        return
    require(source.is_dir() and not source.is_symlink(), "Missing or invalid examples directory")
    entries = {path.relative_to(source).as_posix(): path for path in source.rglob("*")}
    if not allow_missing:
        for name in sorted(expected_files - entries.keys()):
            raise ValueError(f"Missing exhibit: {name}")
    for name, path in sorted(entries.items()):
        require(name in expected_files or name in expected_dirs, f"Unexpected exhibit: {name}")
        valid_type = path.is_file() if name in expected_files else path.is_dir()
        require(valid_type and not path.is_symlink(), f"Invalid exhibit file type: {name}")


def replay(captured, proof):
    require(set(captured) == set(CAT), "Incomplete archive: checkpoints.json does not contain the 23 scenarios")
    mirror = bytearray()
    seq = 0
    for key, item in CAT.items():
        rows, expected = vectors(key)
        records = captured[key]
        require(isinstance(records, list) and len(records) == len(rows), f"Wrong trace length: {key}")
        for index, (row, ref, event) in enumerate(zip(rows, expected, records)):
            label = f"{key} {index + 1}"
            require(isinstance(event, dict), f"Invalid checkpoint: {label}")
            values = event.get("values")
            require(isinstance(values, list) and len(values) == 4
                    and all(type(value) is int for value in values), f"Invalid checkpoint values: {label}")
            value = tuple(values)
            if ref is None:
                a, b, channel, selected = value
                match = a in (0, 1) and b in (0, 1) and channel == row[0] and selected == (a, b)[channel]
            else:
                match = value == ref
            require(match and list(row) == event.get("input"), f"Checkpoint mismatch: {label}")
            seq += 1
            mirror.extend(struct.pack("<7i", seq, item["id"], index, *value))
    require(type(proof.get("checks")) is int and seq == proof["checks"],
            "Checkpoint count mismatch: evidence.json checks")
    require(hashlib.sha256(mirror).hexdigest() == proof.get("ram_readback_sha256"),
            "RAM mirror SHA-256 mismatch: evidence.json ram_readback_sha256")
    return seq


def verify_examples(source):
    check_tree(source)
    proof = read_json(source / MANIFEST)
    # Legacy evidence still replays, with no inferred commit or exhibit fingerprints.
    legacy = not ({"schema_version", "provenance", "artifacts"} & proof.keys())
    if not legacy:
        require(proof.get("schema_version") == SCHEMA_VERSION, "Unsupported or missing evidence.json schema_version")
        artifacts = proof.get("artifacts")
        require(isinstance(artifacts, dict), "Missing exhibit checksum and size table: evidence.json artifacts")
        for name in sorted(ARTIFACTS - artifacts.keys()):
            raise ValueError(f"Missing exhibit checksum and size entry: {name}")
        for name in sorted(artifacts.keys() - ARTIFACTS):
            raise ValueError(f"Unexpected exhibit checksum and size entry: {name}")
        for name in sorted(ARTIFACTS):
            check_artifact(source / name, artifacts[name], name)

    require(proof.get("chip_id") == CHIP_ID and proof.get("processor") == CPU
            and proof.get("restored") is True and valid_sha256(proof.get("ram_readback_sha256")),
            "Invalid board readback metadata: evidence.json")
    scenes = proof.get("scenes")
    require(isinstance(scenes, dict) and set(scenes) == set(EXHIBITS), "Incomplete scene reports: evidence.json")
    if not legacy:
        git = check_provenance(proof.get("provenance"), "23-case observer run")
        require(git["dirty"] is False, "Dirty capture source: 23-case observer run")
        for case, scene in scenes.items():
            require(isinstance(scene, dict) and scene.get("restored") is True, f"Invalid scene report: {case}")
            scene_git = check_provenance(scene.get("provenance"), case, rtl=case in RTL_CASES)
            require(scene_git == git, f"Capture Git source mismatch: {case}")
            hashes = scene.get("sha256")
            require(type(scene.get("bytes")) is int and scene["bytes"] > 0
                    and isinstance(hashes, dict) and set(hashes) == set(RAW_FILES)
                    and all(valid_sha256(digest) for digest in hashes.values()), f"Invalid readback metadata: {case}")
            if case in RTL_CASES:
                rtl = scene.get("rtl")
                require(isinstance(rtl, str) and rtl.startswith("PASS ")
                        and (source / case / "RTL仿真.txt").read_text(encoding="utf-8") == rtl + "\n",
                        f"Incomplete RTL validation: {case}")

    seq = replay(read_json(source / "checkpoints.json"), proof)
    return seq, legacy


if __name__ == "__main__":
    try:
        seq, legacy = verify_examples(ROOT / "examples")
    except (OSError, ValueError) as exc:
        sys.exit(f"ERROR: {exc}")
    print(f"PASS {len(CAT)} scenarios, {seq} archived checkpoints, RAM SHA-256 matches")
    if legacy:
        print("Legacy evidence: capture-time provenance and exhibit checksums are unavailable")
    else:
        print(f"PASS capture-time provenance and SHA-256/size for {len(ARTIFACTS)} exhibits")
