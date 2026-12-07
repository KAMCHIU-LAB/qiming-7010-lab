from common import png
W,H=128,99

def prepare():
    # A reproducible ramp, textured area and solid rectangle for Sobel edges.
    return bytes(190 if 30 <= x < 72 and 24 <= y < 68
                 else (x + y + x*y//64 + (x//9 % 2)*12) % 256
                 for y in range(H) for x in range(W))

def verify(data,result,folder,hz):
    sx=((-1,0,1),(-2,0,2),(-1,0,1))
    sy=tuple(zip(*sx))
    expected=bytearray(W*H)
    for y in range(1,H-1):
        for x in range(1,W-1):
            def conv(kernel):
                return sum(kernel[j][i]*data[(y+j-1)*W+x+i-1] for j in range(3) for i in range(3))
            expected[y*W+x]=min(255,abs(conv(sx))+abs(conv(sy)))
    if result!=expected or len(set(result))<40:
        raise ValueError("Sobel pixel mismatch or empty response")
    # Nearest-neighbour magnification keeps individual pixels visible.
    rows=[]
    for y in range(H):
        a=y*W
        line=data[a:a+W]+bytes([200])*4+result[a:a+W]
        big=b"".join(bytes([p])*3 for p in line)
        rows.extend([big]*3)
    png(folder/"轮廓对照.png",rows,(2*W+4)*3)
    return dict(summary=f"{W} × {H}，全部 {W*H} 个像素与独立参考一致",files=["轮廓对照.png"])
