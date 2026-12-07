"""Run checkpoints on CPU0 and verify the live stream against a second readback."""
import contextlib
import datetime
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
from cases import CAT,SCENES,ROOT,vectors

REPO=ROOT.parents[1]
sys.path.insert(0,str(REPO))
from tools.evidence import CHIP_ID,RAW_FILES,capture_tools,finish_provenance,git_source,tool_version

spec=importlib.util.spec_from_file_location("board_loader", SCENES/"run.py")
loader=importlib.util.module_from_spec(spec);spec.loader.exec_module(loader)
ARCHIVE=ROOT/"验收记录"
def atomic(path,data):
    part=path.with_name(path.name+".part")
    part.write_bytes(data)
    os.replace(part,path)
def jsonbytes(x):return (json.dumps(x,ensure_ascii=False,indent=2)+"\n").encode()
def signed(v):return v if v<0x80000000 else v-0x100000000
def note(key,inputs,traces):
    final=traces[-1][-1]
    if key=="neural":
        pairs=[(r[2],v[-1]) for r,v in zip(inputs,traces) if r[0]<0]
        return f"原字模 {sum(a==b for a,b in pairs[:10])}/10；留出位置的单像素扰动 {sum(a==b for a,b in pairs[10:])}/60"
    if key=="image":return f"{len(traces)} 个像素的梯度与主机 Sobel 参考计算一致"
    if key=="uart":return "解码 0x41、0xA5，第三帧停止位错误"
    if key=="gpio":return f"最后实读 MIO11={traces[-1][0]}、MIO12={traces[-1][1]}"
    if key=="crc":return f"逐字节校验，最终 0x{final:04X}"
    if key=="fan":return "三个窗口的频带判定为静止、4 Hz、8 Hz"
    if key=="sweep":return "三个消抖阈值分别记录 3、1、1 次按下"
    if key=="rhythm":return "四拍误差分别 +10、−10、+20、+120 毫秒"
    if key=="trigger":return "命中 50 µs 和 42 µs 两个窄脉冲"
    if key=="counter":return f"完成 {final} 次有效过线"
    return f"{len(traces)} 个板端检查点均通过；末步{CAT[key]['fields'][-1]} = {final}"

def execute(keys,callback=None,wait_permission=None,location=None):
    if len(keys)!=len(set(keys)) or not keys or any(k not in CAT for k in keys):raise ValueError("场景无效")
    source=git_source(REPO);versions=capture_tools()
    ARCHIVE.mkdir(exist_ok=True)
    all_input=bytearray(); reference=[]
    for key in keys:
        rows,expected=vectors(key)
        all_input.extend(struct.pack("<II",CAT[key]["id"],len(rows)))
        for j,(row,exp) in enumerate(zip(rows,expected)):
            all_input.extend(struct.pack("<4i",*row))
            reference.append((key,j,row,exp))
    assert len(all_input)<=16384 and len(reference)*28<=28672
    tmp=Path(tempfile.mkdtemp(prefix="qiming-observe-")); stamp=datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    live=[]; evidence={k:[] for k in keys}
    try:
        loader.compile_job("kernels",tmp,ROOT,versions=versions)
        (tmp/"zeros.bin").write_bytes(bytes(65536));(tmp/"input.bin").write_bytes(all_input)
        nonce=1+secrets.randbelow(0x3ffffffe); report_dir=ARCHIVE/"runs"/f"{stamp.replace(':','-')}-{nonce}"
        cmd=[str(loader.JTAG),"-f",str(SCENES/"board.cfg")]
        for name,value in dict(scope=0,nonce=nonce,wants_led=int(bool(set(keys)&{"console","status","voice","beat"})),wants_gpio=int("gpio" in keys),interactive=int(wait_permission is not None)).items():
            cmd.extend(["-c",f"set {name} {value}"])
        cmd.extend(["-f",str(ROOT/"observer.tcl"),"-f",str(SCENES/"board_job.tcl")])
        if location:location(tmp)
        error=None
        with (ARCHIVE/"board.lock").open("a") as lock:
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:raise RuntimeError("观察器已有一场实板实验在运行")
            versions["openocd"]=tool_version("openocd",[str(loader.JTAG)])
            signal_scope=loader.finish_board_job() if threading.current_thread() is threading.main_thread() else contextlib.nullcontext()
            with signal_scope,(tmp/"board.log").open("w") as output,subprocess.Popen(cmd,cwd=tmp,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors="replace",start_new_session=True) as proc:
                for line in proc.stdout:
                    output.write(line);output.flush()
                    if not line.startswith("TRACE ") or error:continue
                    try:
                        seq,cid,idx,*vals=[int(t,0) for t in line.split()[1:]]
                        key,j,row,exp=reference[len(live)]
                        vals=tuple(map(signed,vals))
                        if (seq,cid,idx)!=(len(live)+1,CAT[key]["id"],j):raise ValueError("检查点序号不匹配")
                        if exp is None:
                            a,b,c,d=vals
                            if a not in (0,1) or b not in (0,1) or c!=row[0] or d!=(a,b)[c]:raise ValueError("GPIO 位不一致")
                        elif vals!=exp: raise ValueError(f"{key} 第 {j+1} 步，板端 {vals}，参考 {exp}")
                        event=dict(seq=seq,key=key,step=idx+1,input=row,values=vals)
                        live.append((seq,cid,idx,*vals));evidence[key].append(event)
                        if callback:callback(event)
                        if wait_permission:
                            if not wait_permission(tmp,seq): raise RuntimeError("已结束，等待硬件复原")
                            atomic(tmp/"permit",str(seq).encode())
                    except (Exception,KeyboardInterrupt) as ex:
                        error=ex;(tmp/"abort").touch()
                ret=proc.wait()
            log=(tmp/"board.log").read_text()
            if error:
                state="硬件已复原并回读核验" if "BOARD_RESTORED" in log else "需核对硬件恢复状态"
                raise RuntimeError(f"{error}。{state}。诊断记录 {tmp}/board.log") from error
            if ret or "BOARD_RESTORED" not in log:raise RuntimeError(log[-1150:])
            if len(live)!=len(reference) or list(struct.iter_unpack("<7i",(tmp/"result.bin").read_bytes()))!=live:
                raise ValueError("最终 RAM 回读与实时记录不一致")
            if not re.search(rf"BOARD_RESULT bytes={len(live)*28} hz=0 nonce={nonce}\b",log):raise ValueError("运行编号不一致")
            provenance=finish_provenance(REPO,source,versions)
            report_dir.mkdir(parents=True)
            captured_files=(*RAW_FILES,"board.log")
            for f in captured_files:shutil.copy2(tmp/f,report_dir/f)
            summaries={}
            for key,events in evidence.items():
                summary=note(key,[e["input"] for e in events],[e["values"] for e in events])
                report=dict(**CAT[key],timestamp=stamp,nonce=nonce,chip=CHIP_ID,restored=True,count=len(events),summary=summary,
                            run=str(report_dir.relative_to(ARCHIVE)),events=events)
                atomic(ARCHIVE/(key+".json"),jsonbytes(report));atomic(report_dir/(key+".json"),jsonbytes(report));summaries[key]=summary
            atomic(report_dir/"manifest.json",jsonbytes(dict(timestamp=stamp,nonce=nonce,count=len(live),cases=keys,restored=True,
                provenance=provenance,sha256={f:hashlib.sha256((report_dir/f).read_bytes()).hexdigest() for f in captured_files})))
        shutil.rmtree(tmp)
        return summaries
    except BaseException:
        print(f"诊断目录 {tmp}",flush=True);raise
