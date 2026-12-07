import csv
import struct

def prepare():
    return struct.pack("<HBB",1536,6,0)

def verify(data,result,folder,hz):
    n,step,_=struct.unpack("<HBB",data)
    if not hz or len(result)!=4*n: raise ValueError("Size or hardware clock invalid")
    raw=list(struct.iter_unpack("<HBB",result))
    t=[0]
    for prev,cur in zip(raw,raw[1:]):
        dt=(cur[0]-prev[0])%65536
        if not step<=dt<=3*step: raise ValueError(f"Sample spacing: {dt} ticks")
        t.append(t[-1]+dt)
    if any(mask>3 or ref!=(tick>>7)&1 for tick,mask,ref in raw): raise ValueError("Invalid trace")
    seconds=t[-1]/hz
    ch=[[v[1]&1 for v in raw],[(v[1]>>1)&1 for v in raw],[v[2] for v in raw]]
    edges=[sum(a!=b for a,b in zip(c,c[1:])) for c in ch]
    if not abs(edges[2]-t[-1]/128)<=1: raise ValueError("Reference edge count mismatch")
    with (folder/"采样.csv").open("w",newline="") as f:
        w=csv.writer(f); w.writerow(["time_ms","MIO11","MIO12","TTC_bit7"])
        w.writerows((round(t[i]*1000/hz,3),*(c[i] for c in ch)) for i in range(n))
    parts=['<svg xmlns="http://www.w3.org/2000/svg" width="960" height="282" viewBox="0 0 960 282" role="img"><title>板上按键和计时器的数字波形</title><rect width="960" height="282" fill="#f6f8f8"/><g font-family="sans-serif" fill="#20393c">']
    start,width=124,800
    for time in range(int(seconds)+1):
        x=start+width*time/seconds
        parts.append(f'<path d="M{x:.1f} 26V232" stroke="#d8e0df"/><text x="{x:.1f}" y="258" font-size="13" text-anchor="middle">{time}s</text>')
    for idx,(name,signal,color) in enumerate(zip(["MIO11","MIO12","TTC bit 7"],ch,["#237857","#2676a3","#984a2e"])):
        base=66+idx*68
        path=f'M{start} {base-25*signal[0]}'
        for i in range(1,n):
            if signal[i]!=signal[i-1]:
                path+=f' H{start+width*t[i]/t[-1]:.1f} V{base-25*signal[i]}'
        path+=f' H{start+width}'
        parts.append(f'<text x="20" y="{base-7}" font-size="15">{name}</text><path d="{path}" fill="none" stroke="{color}" stroke-width="2"/>')
    parts.append('</g></svg>')
    (folder/"按键波形.svg").write_text("".join(parts))
    return dict(summary=f"实采 {n} 点，共 {seconds:.2f} 秒；两路按键跳变 {edges[0]} / {edges[1]} 次，计时参考跳变 {edges[2]} 次",
                hz=hz,seconds=seconds,edges=edges,files=["按键波形.svg","采样.csv"])
