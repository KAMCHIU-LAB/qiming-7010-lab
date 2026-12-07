import struct
import wave
RATE=8000
# First phrase is triangle, second phrase square; each phrase uses the same notes.
NOTES=(261.63,329.63,392.00,523.25,392.00,329.63)
def prepare():
    events=[]
    for shape in (0,1):
        for i,note in enumerate(NOTES):
            events.append((round(note*(2**32)/RATE),2300 if i==5 else 1700,shape,66))
            events.append((0,160,0,0))
    return b"".join(struct.pack("<IHBB",*e) for e in events)

def verify(data,result,folder,hz):
    ref=bytearray()
    crossings=[]
    at=0
    for step,length,shape,gain in struct.iter_unpack("<IHBB",data):
        segment=result[at:at+length]; at+=length
        for i in range(length):
            phase=((i*step)%2**32)//2**24
            triangle=127-2*abs(phase-127) if phase<128 else 383-2*phase
            val=(96 if phase<128 else -96) if shape else triangle
            amplitude=int(val*gain*min(64,i,length-1-i)/8192)
            ref.append(128+amplitude)
        if gain:
            crossings.append(sum(a<=128<b for a,b in zip(segment,segment[1:])))
            if abs(crossings[-1]-length*step/2**32)>2: raise ValueError("Measured pitch mismatch")
    if result!=ref or min(result)==0 or max(result)==255: raise ValueError("PCM reference or clipping failure")
    with wave.open(str(folder/"双音色旋律.wav"),"wb") as f:
        f.setparams((1,1,RATE,len(result),"NONE","not compressed")); f.writeframes(result)
    return dict(summary=f"{len(result)} 个采样逐一匹配，{len(result)/RATE:.2f} 秒，12 个音符通过音高检查",files=["双音色旋律.wav"])
