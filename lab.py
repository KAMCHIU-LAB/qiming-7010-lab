"""Explore the labs, replay reference checkpoints or measure a physical user key."""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "labs" / "observer"))
from cases import CAT, vectors

parser = argparse.ArgumentParser(description=__doc__)
actions = parser.add_subparsers(dest="action", required=True)
actions.add_parser("list", help="list checkpoint scenarios")
actions.add_parser("keys", help="predict, press and compare a physical PS user key")
replay = actions.add_parser("replay", help="show the host reference, without JTAG")
replay.add_argument("case", choices=CAT)
args = parser.parse_args()

if args.action == "keys":
    from key_lesson import run
    raise SystemExit(run())
elif args.action == "list":
    for key, item in CAT.items():
        print(f"{key:10s} {item['name']}  ·  {item['source']}")
else:
    item = CAT[args.case]
    print("主机参考 / HOST REFERENCE  · ", item["name"])
    print(item["hint"])
    print("step |", " ".join(item["inputs"]), "|", " ".join(item["fields"]))
    rows, expected = vectors(args.case)
    for step, (row, result) in enumerate(zip(rows, expected), start=1):
        value = "请连接实板读 GPIO / live GPIO required" if result is None else " ".join(map(str, result))
        print(f"{step:4} |", " ".join(map(str, row)), "|", value)
