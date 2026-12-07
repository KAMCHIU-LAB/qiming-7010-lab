"""Run the reaction timer testbench and keep the waveform under build/."""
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
    subprocess.run([*compiler, "-g2012", "-s", "tb", "-o", "sim",
                    str(HERE / "reaction_timer.sv"), str(HERE / "tb.sv")], cwd=tmp, check=True)
    subprocess.run([*runtime, "sim"], cwd=tmp, check=True)
    shutil.copy2(tmp / "reaction.vcd", out / "reaction.vcd")
print(out / "reaction.vcd")
