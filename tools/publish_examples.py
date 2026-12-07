"""Curate shareable results from a completed board run. Exclude workspace dumps and logs."""
import json
from pathlib import Path
import re
import shutil

ROOT = Path(__file__).resolve().parents[1]
out = ROOT / "examples"
scenes = ROOT / "labs/scenes/验收结果"
observer = ROOT / "labs/observer/验收记录"
allowed = {"vision":["轮廓对照.png"], "scope":["按键波形.svg","采样.csv"],
           "audio":["双音色旋律.wav"], "pong":["球场回放.html","RTL仿真.txt"],
           "link":["通信校验.csv","RTL仿真.txt"]}

def read(path):
    return json.loads(path.read_text())

def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")

def require(check, message):
    if not check:
        raise ValueError(message)

for manifest in sorted((observer / "runs").glob("*/manifest.json"),
                       key=lambda p: p.stat().st_mtime, reverse=True):
    run = read(manifest)
    if run["count"] == 440 and len(run["cases"]) == 23 and run["restored"]:
        break
else:
    raise ValueError("Run all 23 cases first")
archive = {}
for key in run["cases"]:
    case = read(manifest.parent / (key + ".json"))
    require(case["restored"] and case["nonce"] == run["nonce"], "Mismatched run")
    archive[key] = [{"input": event["input"], "values": event["values"]} for event in case["events"]]
save(out / "checkpoints.json", archive)
evidence = {"timestamp":run["timestamp"], "chip_id":"0x13722093", "processor":"Cortex-A9 CPU0",
            "checks":run["count"], "restored":True, "ram_readback_sha256":run["sha256"]["result.bin"],
            "scenes":{}}
for key, files in allowed.items():
    src, dest = scenes / key, out / key
    dest.mkdir(exist_ok=True)
    report = read(src / "验收.json")
    require(report["restored"] and report["files"] == files, "Incomplete report for " + key)
    evidence["scenes"][key] = {k:report[k] for k in ("timestamp","summary","rtl","bytes","restored","sha256") if k in report}
    for name in files:
        shutil.copyfile(src / name, dest / name)
save(out / "evidence.json", evidence)
gallery = (scenes / "打开实验台.html").read_text()
gallery = re.sub(r'<a href="[^"]+/(?:验收\.json|board\.log)">[^<]+</a>', '', gallery)
(out / "index.html").write_text(gallery)
