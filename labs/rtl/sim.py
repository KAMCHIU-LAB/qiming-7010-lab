"""Run the timer and board-level testbenches and keep both waveforms under build/."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scenes"))
from rtl_check import tools

out = HERE.parents[1] / "build"
out.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(dir="/tmp") as work:
    tmp = Path(work)
    compiler, runtime = tools(tmp)
    for top, waveform in (("tb", "reaction.vcd"), ("board_tb", "reaction_board.vcd")):
        sources = [HERE / "reaction_timer.sv", HERE / f"{top}.sv"]
        if top == "board_tb":
            sources.append(HERE / "board_top.sv")
        subprocess.run([*compiler, "-g2012", "-Wall", "-Wno-timescale", "-s", top,
                        "-o", top, *map(str, sources)], cwd=tmp, check=True)
        subprocess.run([*runtime, top], cwd=tmp, check=True)
        shutil.copy2(tmp / waveform, out / waveform)
        print(out / waveform, flush=True)
