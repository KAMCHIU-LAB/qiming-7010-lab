"""Compile, execute and validate one or more of the five board experiments."""
import argparse
import datetime
import hashlib
import importlib.util
import json
import os
from contextlib import contextmanager
from pathlib import Path
import re
import secrets
import shutil
import signal
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
CASES = {"vision":"测试图轮廓", "scope":"按键波形", "audio":"数字合成器", "pong":"乒乓球", "link":"通信校验"}
JTAG = ROOT / "jtag"
RESULTS = ROOT / "验收结果"

def compile_job(case, tmp, root=ROOT):
    obj = tmp / "job.o"
    subprocess.run([os.environ.get("CLANG", "clang"), "--target=arm-none-eabi", "-mcpu=cortex-a9", "-marm",
                    "-mfloat-abi=soft", "-O2", "-ffreestanding", "-fno-builtin", "-fno-stack-protector",
                    "-fno-vectorize", "-fno-slp-vectorize", "-fno-jump-tables", "-Wall", "-Wextra", "-Werror",
                    "-I", str(root / case), "-c", str(root / "entry.c"), "-o", str(obj)], check=True)
    elf = obj.read_bytes()
    off, = struct.unpack_from("<I", elf, 32)
    width, count, idx = struct.unpack_from("<HHH", elf, 46)
    sections = [struct.unpack_from("<10I", elf, off+n*width) for n in range(count)]
    def data(s):
        return elf[s[4]:s[4]+s[5]]
    names = data(sections[idx])
    entry, = [i for i,s in enumerate(sections) if names[s[0]:].split(b"\0",1)[0] == b".text.entry"]
    if any(s[1] in (4,9) and s[7]==entry and s[5] for s in sections):
        raise ValueError("Firmware contains unresolved references")
    code = data(sections[entry])
    if not 0 < len(code) <= 8192:
        raise ValueError("Firmware exceeds code window")
    (tmp/"firmware.bin").write_bytes(code)

@contextmanager
def finish_board_job():
    # A bounded JTAG operation must restore the core before terminal closure.
    previous={sig:signal.signal(sig,signal.SIG_IGN) for sig in (signal.SIGINT,signal.SIGHUP)}
    try:
        yield
    finally:
        for sig,handler in previous.items():
            signal.signal(sig,handler)

def run(case):
    spec = importlib.util.spec_from_file_location(case, ROOT / case / "host.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    input_data = module.prepare()
    if not 0 < len(input_data) <= 16384:
        raise ValueError("Input exceeds reserved memory")
    tmp = Path(tempfile.mkdtemp(prefix=f"qiming-{case}-"))
    print(f"开始调试 {CASES[case]}。",flush=True)
    try:
        compile_job(case, tmp)
        (tmp/"input.bin").write_bytes(input_data)
        (tmp/"zeros.bin").write_bytes(bytes(65536))
        nonce = secrets.randbelow(0x3ffffffe)+1
        command = [str(JTAG),
                   "-f", str(ROOT/"board.cfg"), "-c", f"set scope {int(case=='scope')}",
                   "-c", f"set nonce {nonce}", "-f", str(ROOT/"board_job.tcl")]
        with finish_board_job(), (tmp/"board.log").open("w") as log:
            with subprocess.Popen(command,cwd=tmp,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                  text=True,errors="replace") as job:
                for line in job.stdout:
                    log.write(line)
                    if line.strip()=="SCOPE_ARMED":
                        print("正在实采约八秒，现在可以按下、松开板上的 PS 用户键。",flush=True)
                status=job.wait()
        log = (tmp/"board.log").read_text()
        marker = re.search(r"^BOARD_RESULT bytes=(\d+) hz=(\d+) nonce=(\d+)$",log,re.M)
        if status or not marker or int(marker[3])!=nonce or "BOARD_RESTORED" not in log:
            raise RuntimeError(log[-1700:])
        result = (tmp/"result.bin").read_bytes()
        if len(result)!=int(marker[1]):
            raise ValueError("Incomplete output readback")
        report = module.verify(input_data, result, tmp, int(marker[2]))
        if case in ("pong","link"):
            from rtl_check import validate
            report["rtl"] = validate(case,tmp,input_data,result)
            report["files"].append("RTL仿真.txt")
        for name in ("firmware.bin","input.bin","result.bin"):
            report.setdefault("sha256",{})[name]=hashlib.sha256((tmp/name).read_bytes()).hexdigest()
        report.update(case=case, timestamp=datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
                      board_id="0x13722093", cpu="Cortex-A9 CPU0", bytes=len(result), restored=True, nonce=nonce)
        (tmp/"验收.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
        dest=RESULTS/case
        dest.mkdir(parents=True,exist_ok=True)
        for name in ["input.bin","result.bin","firmware.bin","board.log",*report["files"],"验收.json"]:
            os.replace(tmp/name,dest/name)
        print(f"通过 · {report['summary']}",flush=True)
    except BaseException:
        print(f"诊断文件保留在 {tmp}",flush=True)
        raise
    else:
        shutil.rmtree(tmp)

if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("case",nargs="?",default="all",choices=["all",*CASES])
    case=parser.parse_args().case
    for task in CASES if case=="all" else [case]:
        run(task)
    from report import render
    render()
