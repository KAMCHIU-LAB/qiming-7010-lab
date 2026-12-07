"""Validate a completed board capture and replace the shareable example tree."""
import fcntl
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.evidence import (ARTIFACTS, CHIP_ID, CPU, EXHIBITS, RAW_FILES, RTL_CASES, SCHEMA_VERSION,
                            check_artifact, check_provenance, fingerprint, git_source, json_text,
                            read_json, require, valid_sha256)
from tools.verify_examples import CAT, MANIFEST, check_tree, verify_examples

SCENES = ROOT / "labs/scenes/验收结果"
OBSERVER = ROOT / "labs/observer/验收记录"
OBSERVER_COMMAND = "python3 labs/observer/inspect_board.py --case all"
SCENE_COMMAND = "python3 labs/scenes/run.py all"


def check_capture(provenance, commit, label, command, rtl=False):
    try:
        source = check_provenance(provenance, label, rtl)
        require(source["commit"] == commit, f"Stale capture: {label} used {source['commit']}, HEAD is {commit}")
        require(not source["dirty"], f"Dirty capture source: {label}")
    except ValueError as exc:
        raise ValueError(f"{exc}. Recapture from a clean checkout with {command}") from exc


def check_readbacks(directory, digests, files):
    require(isinstance(digests, dict) and set(digests) == set(files),
            f"Incomplete readback hashes: {directory}")
    for name, digest in digests.items():
        path = directory / name
        require(path.is_file() and not path.is_symlink(), f"Missing capture file: {path}")
        require(valid_sha256(digest) and fingerprint(path)["sha256"] == digest,
                f"Capture SHA-256 mismatch: {path}")


def load_observer(observer, commit):
    for manifest in sorted((observer / "runs").glob("*/manifest.json"),
                           key=lambda path: path.stat().st_mtime, reverse=True):
        run = read_json(manifest)
        cases = run.get("cases")
        require(isinstance(cases, list) and all(isinstance(case, str) and case in CAT for case in cases),
                f"Invalid case list: {manifest}")
        if set(cases) != set(CAT):
            continue
        require(cases == list(CAT) and type(run.get("count")) is int
                and run["count"] == 440 and run.get("restored") is True,
                f"Incomplete 23-case run: {manifest}. Run {OBSERVER_COMMAND}")
        break
    else:
        raise ValueError(f"A complete 23-case board capture is required. Run {OBSERVER_COMMAND}")

    check_capture(run.get("provenance"), commit, "23-case observer run", OBSERVER_COMMAND)
    check_readbacks(manifest.parent, run.get("sha256"), (*RAW_FILES, "board.log"))
    require(type(run.get("nonce")) is int and run["nonce"] > 0 and isinstance(run.get("timestamp"), str),
            f"Invalid observer run metadata: {manifest}")
    archive = {}
    for key in cases:
        case_file = manifest.parent / f"{key}.json"
        case = read_json(case_file)
        events = case.get("events")
        require(case.get("restored") is True and case.get("nonce") == run["nonce"]
                and case.get("key") == key and case.get("chip") == CHIP_ID
                and case.get("timestamp") == run["timestamp"] and isinstance(events, list)
                and case.get("count") == len(events), f"Incomplete or mismatched observer case: {case_file}")
        require(all(isinstance(event, dict) and "input" in event and "values" in event for event in events),
                f"Invalid checkpoints: {case_file}")
        archive[key] = [{"input": event["input"], "values": event["values"]} for event in events]
    return run, archive


def copy_checked(source, dest, expected, label):
    require(source.is_file() and not source.is_symlink(), f"Missing capture file: {label}")
    shutil.copyfile(source, dest)
    check_artifact(dest, expected, label)


def export_scenes(scenes, dest, commit):
    suite_file = scenes / "suite.json"
    require(suite_file.is_file(), f"A complete five-scene board capture is required. Run {SCENE_COMMAND}")
    suite = read_json(suite_file)
    reports = suite.get("reports")
    require(isinstance(reports, dict) and set(reports) == set(EXHIBITS),
            f"Incomplete five-scene capture. Run {SCENE_COMMAND}")
    exported = {}
    for case, files in EXHIBITS.items():
        src = scenes / case
        label = f"{case}/验收.json"
        snapshot = dest.parent / "scene-report.json"
        try:
            copy_checked(src / "验收.json", snapshot, reports[case], label)
        except ValueError as exc:
            raise ValueError(f"{exc}. Refresh the five-scene capture with {SCENE_COMMAND}") from exc
        report = read_json(snapshot)
        require(report.get("restored") is True and report.get("files") == files and report.get("case") == case
                and report.get("board_id") == CHIP_ID and report.get("cpu") == CPU
                and isinstance(report.get("timestamp"), str) and isinstance(report.get("summary"), str),
                f"Incomplete scene report: {label}")
        check_capture(report.get("provenance"), commit, case, SCENE_COMMAND, rtl=case in RTL_CASES)
        check_readbacks(src, report.get("sha256"), RAW_FILES)
        require(type(report.get("bytes")) is int and report["bytes"] == (src / "result.bin").stat().st_size,
                f"Readback size mismatch: {case}/result.bin")
        exhibits = report.get("exhibits")
        require(isinstance(exhibits, dict) and set(exhibits) == set(files), f"Incomplete exhibit metadata: {label}")
        (dest / case).mkdir()
        for name in files:
            copy_checked(src / name, dest / case / name, exhibits[name], f"{case}/{name}")
        keys = ("timestamp", "summary", "bytes", "restored", "sha256", "provenance")
        exported[case] = {key: report[key] for key in keys}
        if case in RTL_CASES:
            exported[case]["rtl"] = report.get("rtl")

    gallery = dest / "index.html"
    copy_checked(scenes / "打开实验台.html", gallery, suite.get("gallery"), "打开实验台.html")
    public_html = re.sub(r'<a href="[^"]+/(?:验收\.json|board\.log)">[^<]+</a>', '',
                         gallery.read_text(encoding="utf-8"))
    gallery.write_text(public_html, encoding="utf-8")
    return exported


def stage_examples(stage, observer, scenes, commit):
    run, archive = load_observer(observer, commit)
    (stage / "checkpoints.json").write_text(json_text(archive), encoding="utf-8")
    evidence = {"schema_version": SCHEMA_VERSION, "timestamp": run["timestamp"], "chip_id": CHIP_ID,
                "processor": CPU, "checks": run["count"], "restored": True,
                "ram_readback_sha256": run["sha256"]["result.bin"], "provenance": run["provenance"],
                "scenes": export_scenes(scenes, stage, commit),
                "artifacts": {name: fingerprint(stage / name) for name in sorted(ARTIFACTS)}}
    (stage / MANIFEST).write_text(json_text(evidence), encoding="utf-8")
    verify_examples(stage)


def publish(out, observer, scenes, commit):
    # The parent directory lock serializes publishers, including recovery from a
    # process interruption between the two renames. Staging stays on its volume.
    descriptor = os.open(out.parent, os.O_RDONLY)
    backup = out.with_name(f".{out.name}-publish-previous")
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if backup.exists() or backup.is_symlink():
            check_tree(backup, allow_missing=True)
            if not out.exists() and not out.is_symlink():
                os.replace(backup, out)
            else:
                verify_examples(out)
                shutil.rmtree(backup)
        check_tree(out, allow_missing=True)
        with tempfile.TemporaryDirectory(dir=out.parent, prefix=f".{out.name}-stage-") as tmp:
            stage = Path(tmp) / "examples"
            stage.mkdir()
            stage_examples(stage, observer, scenes, commit)
            try:
                if out.exists():
                    os.replace(out, backup)
                os.replace(stage, out)
            except BaseException:
                if backup.exists() and not out.exists():
                    os.replace(backup, out)
                raise
        if backup.exists():
            shutil.rmtree(backup)
    finally:
        os.close(descriptor)


if __name__ == "__main__":
    try:
        commit = git_source(ROOT)["commit"]
        require(commit is not None, "Publication requires a Git checkout with a known HEAD commit")
        publish(ROOT / "examples", OBSERVER, SCENES, commit)
    except BlockingIOError:
        sys.exit("ERROR: Another examples publication is in progress")
    except (OSError, ValueError) as exc:
        sys.exit(f"ERROR: {exc}")
    print(f"Published {len(ARTIFACTS)} verified exhibits from {commit}")
