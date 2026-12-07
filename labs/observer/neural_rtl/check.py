"""Compare a clocked RTL MAC against independently evaluated checkpoint data."""
import importlib.util
import json
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from cases import SCENES
sys.path.insert(0,str(SCENES))
from rtl_check import tools
from cases import CAT

def run():
    report=json.loads((ROOT/"验收记录/neural.json").read_text())
    w=[[0]*16 for _ in range(10)]; clocks=[]; first=[]
    def clock(clear,wgt,pos,acc):clocks.append((clear<<26)|((1-clear)<<25)|(pos<<24)|((wgt&255)<<16)|(acc&65535))
    passed=0
    for event in report["events"]:
        op,p,q,_=event["input"]
        if op>=0:
            w[op//2][op%2*8:op%2*8+8]=struct.unpack("8b",struct.pack("<ii",p,q));continue
        logits=[]
        for k,row in enumerate(w):
            clock(1,0,0,0); acc=0
            for j,weight in enumerate(row):
                pos=1 if j==15 else ((p>>j)&1); acc+=weight*(1 if pos else -1)
                clock(0,weight,pos,acc)
                if not passed and k==0:first.append(dict(cycle=j+1,weight=weight,activation=1 if pos else -1,acc=acc))
            logits.append(acc)
        top=sorted(logits,reverse=True); assert event["values"]==[1,top[0],top[0]-top[1],logits.index(top[0])]
        passed+=1
    folder=ROOT/"验收记录/神经元仿真";folder.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir="/tmp") as d:
        tmp=Path(d);iv,vvp=tools(tmp)
        (tmp/"vectors.hex").write_text("".join(f"{v:08x}\n" for v in clocks))
        src=ROOT/"neural_rtl"
        subprocess.run([*iv,"-g2012","-s","tb","-o",str(tmp/"sim"),str(src/"neuron.sv"),str(src/"tb.sv")],check=True,cwd=tmp)
        proc=subprocess.run([*vvp,str(tmp/"sim"),f"+N={len(clocks)}"],check=True,cwd=tmp,capture_output=True,text=True)
        assert f"PASS {len(clocks)} clock edges" in proc.stdout
        shutil.copy2(tmp/"first_digit.vcd",folder/"首个字模.vcd")
    result=dict(samples=passed,clock_edges=len(clocks),weights="板端输入回读记录",first_neuron=first,run=report["run"])
    (folder/"仿真验收.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
    print(passed,"个字模，",len(clocks),"个时钟沿，全部匹配")
if __name__=="__main__":run()
