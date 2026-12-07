import csv
import struct
def crc(buf):
    # Construct the table once per call. Verify a published check value as well.
    table=[]
    for i in range(256):
        c=i
        for _ in range(8): c=(c>>1)^([0,0xa001][c&1])
        table.append(c)
    c=65535
    for v in buf: c=(c>>8)^table[(c^v)&255]
    return c

def frame(hexbytes):
    b=bytes.fromhex(hexbytes)
    return b+struct.pack("<H",crc(b))

def cases():
    valid=frame("01 03 00 00 00 0A")
    assert valid.hex()=="01030000000ac5cd" and crc(b"123456789")==0x4b37
    return [
        ("站号 1，读 10 个寄存器",8,valid,0),
        ("站号 7，读 1 个寄存器",8,frame("07 03 00 12 00 01"),0),
        ("数据位翻转",8,valid[:3]+bytes([valid[3]^1])+valid[4:],2),
        ("校验尾字节损坏",8,valid[:-1]+bytes([valid[-1]^128]),2),
        ("数量为零",8,frame("01 03 00 00 00 00"),3),
        ("不支持的功能码",8,frame("01 04 00 00 00 01"),3),
        ("声明长度过短",3,b"abc",1),
        ("最后一帧传到一半",8,valid[:5],1),
    ]

def prepare():
    return b"".join(bytes([length])+frame for name,length,frame,code in cases())

def verify(data,result,folder,hz):
    records=list(struct.iter_unpack("<BBH",result))
    if len(records)!=len(cases()): raise ValueError("Reply count mismatch")
    labels=["接收","长度错误","CRC 错误","字段错误"]; rows=[]
    for (name,length,b,expected),(code,address,c) in zip(cases(),records):
        want_crc=crc(b[:-2]) if length>=4 and len(b)==length else 65535
        want_id=b[0] if length>=4 and len(b)==length else 0
        if (code,address,c)!=(expected,want_id,want_crc): raise ValueError(name)
        rows.append([name,b.hex(" ").upper(),labels[code],f"{c:04X}" if want_id else "—"])
    with (folder/"通信校验.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f); w.writerow(["测试情景","输入字节（不含捕获长度）","板端判定","重算 CRC"]);w.writerows(rows)
    return dict(summary="8 个通信案例全部符合预期，接收 2 帧、拒绝 6 帧",rows=rows,files=["通信校验.csv"])
