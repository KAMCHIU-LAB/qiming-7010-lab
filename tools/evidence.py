"""Capture shareable provenance and inspect evidence files without external dependencies."""
import hashlib
import json
import platform
import re
import subprocess


EXHIBITS = {"vision": ["轮廓对照.png"], "scope": ["按键波形.svg", "采样.csv"],
            "audio": ["双音色旋律.wav"], "pong": ["球场回放.html", "RTL仿真.txt"],
            "link": ["通信校验.csv", "RTL仿真.txt"]}
ARTIFACTS = {"index.html", "checkpoints.json"} | {
    f"{case}/{name}" for case, names in EXHIBITS.items() for name in names
}
RTL_CASES = {"pong", "link"}
SCHEMA_VERSION = 2
CHIP_ID = "0x13722093"
CPU = "Cortex-A9 CPU0"
RAW_FILES = ("firmware.bin", "input.bin", "result.bin")
BASE_TOOLS = {"python", "clang", "openocd"}
SHA256 = re.compile(r"[0-9a-f]{64}")
COMMIT = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")
_NUMBER = r"[0-9]+(?:\.[0-9]+)+"
_RELEASE = rf"{_NUMBER}(?:(?:a|b|rc)[0-9]+)?"
# Only retain recognizable product versions and build identifiers. Tool banners can
# also contain installation paths, build hosts and inherited environment details.
VERSION = {
    "python": re.compile(_RELEASE),
    "clang": re.compile(rf"(?:Apple )?clang version {_RELEASE}(?:git)?(?: \(clang-{_NUMBER}\))?"),
    "openocd": re.compile(rf"(?:xPack )?Open On-Chip Debugger {_NUMBER}(?:-rc[0-9]+)?(?:\+dev)?"
                          r"(?:-[0-9]+-g[0-9a-f]+)?(?:-dirty)?(?: \([0-9-]+:[0-9]+\))?"),
    "iverilog": re.compile(rf"Icarus Verilog version {_RELEASE}(?: \((?:stable|devel)\))?(?: \(v[0-9_]+\))?"),
    "vvp": re.compile(rf"Icarus Verilog runtime version {_RELEASE}(?: \((?:stable|devel)\))?(?: \(v[0-9_]+\))?"),
}


def require(check, message):
    if not check:
        raise ValueError(message)


def read_json(path):
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"Cannot read {path}: {exc}") from exc
    require(isinstance(value, dict), f"Expected a JSON object in {path}")
    return value


def json_text(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def fingerprint(path):
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as data:
        for block in iter(lambda: data.read(65536), b""):
            size += len(block)
            digest.update(block)
    return {"sha256": digest.hexdigest(), "bytes": size}


def check_artifact(path, expected, label):
    require(isinstance(expected, dict) and type(expected.get("bytes")) is int
            and expected["bytes"] > 0 and valid_sha256(expected.get("sha256")),
            f"Invalid checksum or size entry: {label}")
    require(path.is_file() and not path.is_symlink(), f"Missing regular file: {label}")
    actual = fingerprint(path)
    require(actual["bytes"] == expected["bytes"],
            f"Size mismatch: {label} (expected {expected['bytes']}, got {actual['bytes']})")
    require(actual["sha256"] == expected["sha256"], f"SHA-256 mismatch: {label}")


def valid_sha256(value):
    return isinstance(value, str) and SHA256.fullmatch(value) is not None


def git_source(root):
    unknown = {"commit": None, "dirty": None}
    if not (root / ".git").exists():
        return unknown

    def git(*args):
        return subprocess.check_output(["git", "--no-optional-locks", *args], cwd=root,
                                       stderr=subprocess.DEVNULL, timeout=10)

    try:
        commit = git("rev-parse", "--verify", "HEAD").decode("ascii").strip()
        dirty = bool(git("status", "--porcelain=v1", "--untracked-files=all", "--ignore-submodules=none"))
        if COMMIT.fullmatch(commit) and git("rev-parse", "--verify", "HEAD").decode("ascii").strip() == commit:
            return {"commit": commit, "dirty": dirty}
    except (OSError, UnicodeError, subprocess.SubprocessError):
        pass
    return unknown


def capture_tools():
    return {"python": platform.python_version()}


def tool_version(name, command):
    flag = "-V" if name in {"iverilog", "vvp"} else "--version"
    try:
        output = subprocess.check_output([*command, flag], stderr=subprocess.STDOUT,
                                         text=True, errors="replace", timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    for line in output.splitlines():
        match = VERSION[name].match(line)
        if match and (match.end() == len(line) or line[match.end()].isspace()):
            return match[0]
    return None


def finish_provenance(root, source, tools):
    end = git_source(root)
    if source["commit"] != end["commit"]:
        source = {"commit": None, "dirty": None}
    elif end["dirty"]:
        source = {**source, "dirty": True}
    return {"git": source, "tools": tools}


def check_provenance(provenance, label, rtl=False):
    require(isinstance(provenance, dict), f"Missing capture-time provenance: {label}")
    source = provenance.get("git")
    require(isinstance(source, dict) and set(source) == {"commit", "dirty"}
            and isinstance(source["commit"], str) and COMMIT.fullmatch(source["commit"])
            and type(source["dirty"]) is bool, f"Missing capture-time Git commit or dirty status: {label}")
    versions = provenance.get("tools")
    required = BASE_TOOLS | ({"iverilog", "vvp"} if rtl else set())
    require(isinstance(versions, dict), f"Missing capture-time tool versions: {label}")
    for name in sorted(required):
        version = versions.get(name)
        require(isinstance(version, str) and VERSION[name].fullmatch(version),
                f"Missing or invalid capture-time {name} version: {label}")
    require(set(versions) == required and set(provenance) == {"git", "tools"},
            f"Unexpected capture-time provenance fields: {label}")
    return source
