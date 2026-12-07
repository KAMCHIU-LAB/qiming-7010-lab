/* 4 bytes/sample: 16-bit timer value, MIO11/12, timer bit 7 reference. */
static inline __attribute__((always_inline))
unsigned process(const volatile unsigned char *in, volatile unsigned char *out, unsigned size) {
    if (size != 4) return 0;
    unsigned count = in[0] | ((unsigned)in[1] << 8);
    unsigned step = in[2];
    if (count < 2 || count > 3000 || !step) return 0;
    volatile unsigned *ttc = (volatile unsigned *)0xf8002020u;
    volatile unsigned *gpio = (volatile unsigned *)0xe000a060u;
    unsigned prev = *ttc & 65535;
    for (unsigned i = 0; i < count; ++i) {
        unsigned t;
        do { t = *ttc & 65535; } while (((t - prev) & 65535) < step);
        prev = t;
        unsigned levels = *gpio;
        out[4*i] = (unsigned char)t;
        out[4*i+1] = (unsigned char)(t >> 8);
        out[4*i+2] = (unsigned char)((levels >> 11) & 3);
        out[4*i+3] = (unsigned char)((t >> 7) & 1);
    }
    return count * 4;
}
