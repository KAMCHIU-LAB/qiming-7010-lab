"""Check for a nonzero latched result in a Vivado ILA CSV capture."""
import argparse
import csv
from pathlib import Path


def probe_column(header, name, msb):
    labels = {name, f"{name}[{msb}:0]"}
    matches = [index for index, value in enumerate(header)
               if value.strip().rsplit("/", 1)[-1] in labels]
    if len(matches) != 1:
        raise ValueError(f"expected one {name} bus in the ILA CSV header")
    return matches[0]


def hit_sample(stream):
    rows = csv.reader(stream)
    header = next(rows, [])
    state = probe_column(header, "state", 2)
    result = probe_column(header, "result_cycles", 31)
    for line, row in enumerate(rows, start=2):
        if not row:
            continue
        if len(row) != len(header):
            raise ValueError(f"wrong number of columns on line {line}")
        values = [row[index].strip() for index in (state, result)]
        if line == 2 and any(value.lower().startswith("radix") for value in values):
            if not all(value.partition("-")[2].strip().lower().startswith("unsigned") for value in values):
                raise ValueError("set both probe radices to Unsigned Decimal and export the CSV again")
            continue
        if not all(value.isascii() and value.isdecimal() for value in values):
            raise ValueError(f"expected unsigned decimal probe values on line {line}")
        state_value, cycles = map(int, values)
        if state_value == 2 and 0 < cycles <= 0xFFFFFFFF:
            return line, cycles
    raise ValueError("no HIT sample with a positive 32-bit result_cycles value")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path, help="CSV exported from Vivado Hardware Manager")
    args = parser.parse_args()
    try:
        with args.capture.open(encoding="utf-8-sig", newline="") as stream:
            line, cycles = hit_sample(stream)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"{args.capture}: {error}\n")
    print(f"HIT state=2 result_cycles={cycles} (CSV line {line})")


if __name__ == "__main__":
    main()
