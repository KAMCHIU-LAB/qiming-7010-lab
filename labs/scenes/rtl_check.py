"""Exercise RTL with physical CPU0 results as part of the test inputs."""
from pathlib import Path
import os, shutil, struct, subprocess, tempfile
from link.host import crc
BASE=Path(__file__).resolve().parent

def tools(tmp):
    if shutil.which("iverilog") and shutil.which("vvp"):
        return [shutil.which("iverilog")],[shutil.which("vvp")]
    installed=Path.home()/"Library/Application Support/启明星7010/icarus-verilog-13.0"
    roots=[installed]
    if os.getenv("ICARUS_ROOT"): roots.insert(0,Path(os.environ["ICARUS_ROOT"]))
    for p in roots:
        if (p/"bin/iverilog").is_file() and (p/"bin/vvp").is_file():
            # The iverilog driver spawns its backend through a shell; its -B path must be space-free.
            alias=tmp/"icarus"
            alias.symlink_to(p,target_is_directory=True)
            return [str(alias/"bin/iverilog"),"-B",str(alias/"lib/ivl")],[str(alias/"bin/vvp"),"-M",str(alias/"lib/ivl")]
    raise RuntimeError("找不到 Icarus Verilog，可通过 ICARUS_ROOT 指定已解包的目录")

def validate(case, output, data, response):
    with tempfile.TemporaryDirectory(dir="/tmp") as d:
        tmp=Path(d); args=[]
        iv,vvp=tools(tmp)
        if case=="pong":
            (tmp/"frames.hex").write_text("".join(f"{v:02x}\n" for v in response))
            hashes=[]
            for bx,by,ly,ry,*_ in struct.iter_unpack("7B",response):
                pixels=bytearray(80*36)
                for y in range(36):
                    if y%4<2: pixels[y*80+40]=1
                for x,y in [(3,ly),(76,ry)]:
                    for yy in range(y-4,y+5): pixels[yy*80+x]=2
                pixels[by*80+bx]=3
                h=0x811c9dc5
                for colour in pixels: h=(h^colour)*0x01000193 & 0xffffffff
                hashes.append(f"{h:08x}")
            (tmp/"hash.hex").write_text("\n".join(hashes)+"\n"); module="pixel.sv"
        else:
            steps=[]
            def sequence(payload,final):
                steps.append((1<<25)|65535)
                for n,b in enumerate(payload):
                    value=crc(payload[:n+1])
                    steps.extend([(1<<24)|(b<<16)|value, (0xfe<<16)|value])
                assert value==final
            sequence(b"123456789",0x4b37)
            pos=0
            for code,addr,value in struct.iter_unpack("<BBH",response):
                length=data[pos]; pos+=1; frame=data[pos:pos+length]; pos+=length
                if code!=1: sequence(frame[:-2],value)
            (tmp/"steps.hex").write_text("".join(f"{v:08x}\n" for v in steps))
            args=[f"+N={len(steps)}"]; module="crc16.sv"
        subprocess.run([*iv,"-g2012","-Wall","-s","tb","-o",str(tmp/"sim"),str(BASE/case/module),str(BASE/case/"tb.sv")],cwd=tmp,check=True)
        run=subprocess.run([*vvp,str(tmp/"sim"),*args],cwd=tmp,check=True,text=True,capture_output=True)
        line=next(line for line in run.stdout.splitlines() if line.startswith("PASS "))
        (output/"RTL仿真.txt").write_text(line+"\n")
        return line
