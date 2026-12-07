import struct
import json
# Use a reproducible training rally that exercises both contacts and misses.
def simulate(commands=None):
    x,y=40,18; vx,vy=1,1; pads=[18,18]; scores=[0,0]
    moves=bytearray(); frames=[]
    for tick in range(420 if commands is None else len(commands)):
        target=[y,y]
        # Move the trailing paddle away from the ball twice per replay.
        if 145<=tick<230: target[0]=31 if y<18 else 4
        if 245<=tick<340: target[1]=31 if y<18 else 4
        if commands is None:
            cmd=sum((int(t>p)*2+int(t<p))<<(2*i) for i,(t,p) in enumerate(zip(target,pads)))
        else: cmd=commands[tick]
        moves.append(cmd)
        for i in (0,1):
            bits=(cmd>>(2*i))&3
            pads[i]=max(4,min(31,pads[i]+int(bool(bits&2))-int(bool(bits&1))))
        next_x=x+vx; next_y=y+vy; event=0
        if next_y not in range(1,35):
            vy*=-1; next_y=y+vy; event=1
        paddle=0 if (next_x,vx)==(3,-1) else 1 if (next_x,vx)==(76,1) else None
        if paddle is not None and abs(next_y-pads[paddle])<=4:
            vx*=-1; event|=2
        if next_x not in range(1,79):
            scores[int(next_x<=0)] += 1
            next_x,next_y=40,18; vx*=-1; vy=(-1,1)[sum(scores)%2==0]; event|=4
        x,y=next_x,next_y
        frames.append((x,y,*pads,*scores,event))
    return bytes(moves),frames

def prepare():
    return simulate()[0]

def verify(data,result,folder,hz):
    observed=list(struct.iter_unpack("7B",result))
    if observed!=simulate(data)[1]: raise ValueError("Frame state mismatch")
    events=[sum(bool(r[-1]&e) for r in observed) for e in (1,2,4)]
    if min(events)==0: raise ValueError(f"Missing event types {events}")
    page='''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>板上乒乓球回放</title>
<style>body{margin:0;background:#102d29;color:#edf0df;font:18px system-ui,sans-serif;display:grid;min-height:100vh;place-content:center}main{width:min(90vw,780px)}canvas{width:100%;height:auto;border:2px solid #a6bdb5}button,input{accent-color:#78dbac;margin:8px;vertical-align:middle}button{padding:6px 15px}input{width:45%}output{font-variant-numeric:tabular-nums}</style>
<main><h1>板上乒乓球回放</h1><p>左右球拍使用预录指令。拖动进度条，可逐帧检查碰壁、击球和得分。</p><canvas width="800" height="360" aria-label="球场"></canvas><div><button id="toggle">暂停</button><input type="range" id="slider" min="0" aria-label="回放进度"><output id="status"></output></div></main>
<script>const frames=DATA; const canvas=document.querySelector("canvas"),ctx=canvas.getContext("2d"),slider=document.querySelector("#slider"),statusText=document.querySelector("#status"),toggle=document.querySelector("#toggle");let index=0,playing=true; slider.max=frames.length-1;
function draw(){const [x,y,left,right,a,b,event]=frames[index];ctx.fillStyle="#103d36";ctx.fillRect(0,0,800,360);ctx.fillStyle="#4f7468";for(let row=0;row<360;row+=40)ctx.fillRect(400,row,10,20);ctx.fillStyle="#f3f0cb";ctx.fillRect(30,(left-4)*10,10,90);ctx.fillRect(760,(right-4)*10,10,90);ctx.fillStyle="#f5ae54";ctx.fillRect(x*10,y*10,10,10);ctx.font="24px system-ui";ctx.textAlign="center";ctx.fillStyle="#dcece1";ctx.fillText(a+"  ∶  "+b,400,34);slider.value=index;statusText.value="第 "+(index+1)+" / "+frames.length+" 帧"+(event&4?" · 得分":event&2?" · 击球":event&1?" · 碰壁":"");}
function state(on){playing=on;toggle.textContent=on?"暂停":"播放";}toggle.onclick=()=>state(!playing);slider.oninput=()=>{index=Number(slider.value);state(false);draw()};draw();setInterval(()=>{if(playing){index=(index+1)%frames.length;draw()}},40);</script></html>'''
    (folder/"球场回放.html").write_text(page.replace("DATA",json.dumps(observed,separators=(",",":"))))
    return dict(summary=f"{len(observed)} 帧逐帧一致，碰壁 {events[0]} 次、击球 {events[1]} 次、得分 {events[2]} 次，终场 {observed[-1][4]}∶{observed[-1][5]}",
                events=events,files=["球场回放.html"])
