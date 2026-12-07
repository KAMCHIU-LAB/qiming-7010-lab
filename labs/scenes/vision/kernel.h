/* Source is 128 x 99 grayscale. L1 Sobel magnitude, saturated to a byte. */
static inline __attribute__((always_inline))
unsigned process(const volatile unsigned char *src, volatile unsigned char *dst, unsigned size) {
    enum { W = 128, H = 99 };
    if (size != W * H) return 0;
    for (unsigned i = 0; i < size; ++i) dst[i] = 0;
    for (unsigned y = 1; y < H - 1; ++y) {
        for (unsigned x = 1; x < W - 1; ++x) {
            unsigned i = y * W + x;
            int gx = src[i-W+1] + 2*src[i+1] + src[i+W+1] - src[i-W-1] - 2*src[i-1] - src[i+W-1];
            int gy = src[i+W-1] + 2*src[i+W] + src[i+W+1] - src[i-W-1] - 2*src[i-W] - src[i-W+1];
            int magnitude = (gx < 0 ? -gx : gx) + (gy < 0 ? -gy : gy);
            dst[i] = magnitude > 255 ? 255 : magnitude;
        }
    }
    return size;
}
