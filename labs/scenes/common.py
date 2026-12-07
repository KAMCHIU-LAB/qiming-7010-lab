"""Small PNG writer for the two image reports. Input is rows of grayscale or RGB."""
import struct
import zlib

def png(path, rows, width, rgb=False):
    rows=list(rows)
    assert all(len(r)==width*(3 if rgb else 1) for r in rows)
    def chunk(tag,data):
        return struct.pack(">I",len(data))+tag+data+struct.pack(">I",zlib.crc32(tag+data)&0xffffffff)
    path.write_bytes(b"\x89PNG\r\n\x1a\n"+
        chunk(b"IHDR",struct.pack(">IIBBBBB",width,len(rows),8,2 if rgb else 0,0,0,0))+
        chunk(b"IDAT",zlib.compress(b"".join(b"\0"+r for r in rows),9))+chunk(b"IEND",b""))
