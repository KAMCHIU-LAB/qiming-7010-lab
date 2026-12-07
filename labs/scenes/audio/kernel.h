/* Events: little-endian phase increment, number of samples, waveform, gain. */
static inline __attribute__((always_inline))
unsigned process(const volatile unsigned char *in, volatile unsigned char *out, unsigned size) {
    if (size == 0 || size % 8u) return 0;
    unsigned pos = 0;
    for (unsigned i = 0; i < size; i += 8) {
        unsigned inc = in[i] | ((unsigned)in[i+1] << 8) | ((unsigned)in[i+2] << 16) | ((unsigned)in[i+3] << 24);
        unsigned count = in[i+4] | ((unsigned)in[i+5] << 8);
        unsigned gain = in[i+7], phase = 0;
        if (count > 28672u-pos || gain > 100 || in[i+6] > 1) return 0;
        for (unsigned j=0; j<count; ++j) {
            unsigned p = phase >> 24;
            int value = in[i+6] ? (p < 128 ? 96 : -96) : (p < 128 ? (int)p*2-127 : 383-(int)p*2);
            unsigned env = j;
            if (count-1-j < env) env=count-1-j;
            if (env > 64) env=64;
            int amplitude=value*(int)gain*(int)env;
            out[pos++] = (unsigned char)(128 + amplitude / 8192);
            phase += inc;
        }
    }
    return pos;
}
