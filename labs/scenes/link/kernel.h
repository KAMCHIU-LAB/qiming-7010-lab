/* A stream of local Modbus RTU-style packages with a one-byte captured
   packet length prefix. Classify only; frames are never transmitted. */
static inline __attribute__((always_inline))
unsigned process(const volatile unsigned char *in, volatile unsigned char *out, unsigned size) {
    unsigned p=0, n=0;
    while (p < size) {
        unsigned len=in[p++], available=size-p;
        unsigned code=0, crc=65535, address=0;
        if (len > available || len < 4) {code=1;}
        else {
            address=in[p];
            for (unsigned j=0; j<len-2; ++j) {
                crc ^= in[p+j];
                for (unsigned k=0;k<8;++k)
                    crc = (crc>>1) ^ ((crc&1) ? 0xa001u : 0);
            }
            if ((in[p+len-2] | (unsigned)in[p+len-1]<<8) != crc) code=2;
            else if (len != 8 || address<1 || address>247 || in[p+1] != 3) code=3;
            else {
                unsigned quantity=((unsigned)in[p+4]<<8) | in[p+5];
                if (!quantity || quantity>125) code=3;
            }
        }
        if (n+4>28672) return 0;
        out[n++]=code; out[n++]=address; out[n++]=crc; out[n++]=crc>>8;
        if (len>available) break;
        p+=len;
    }
    return n;
}
