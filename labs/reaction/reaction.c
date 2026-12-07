/* Standalone Cortex-A9 application. Mailbox words are shared with the Mac. */
typedef unsigned int u32;
#define REG(addr) (*(volatile u32 *)(addr))
#define TTC_COUNT REG(0xf8002020u)  /* TTC1, channel 2 (third counter) */
#define GPIO_IN   REG(0xe000a060u)
#define LED_WRITE REG(0xe000a000u)  /* Masked write to MIO7 alone */
#define BUTTONS   ((1u << 12) | (1u << 11))
#define BARRIER() __asm__ volatile ("dmb sy" ::: "memory")

enum { RELEASE = 1, WAIT = 2, GO = 3, GAP = 4, DONE = 5 };
enum { HIT = 1, EARLY = 2, TIMEOUT = 3, HELD = 4 };
struct result { u32 type, delta, bounces; };
struct mailbox {
    u32 hz, seed, selftest, rounds;
    u32 signature, state, round, completed;
    struct result results[5];
};

__attribute__((section(".text.game"), used, noreturn))
void game(void) {
    volatile struct mailbox *const m = (void *)0x21100u;
    const u32 hz = m->hz, test = m->selftest, rounds = m->rounds;
    const u32 debounce = (hz * 12u + 999u) / 1000u;
    u32 seed = m->seed, phase = RELEASE, now = 0, start = 0, cue = 0;
    u32 deadline = 0, round = 0, bounces = 0;
    u32 last = TTC_COUNT & 0xffffu;
    u32 raw = 0, stable = 0, edge = 0, release_since = 0;
    m->signature = 0x52454143u;
    m->round = 1;
    m->state = phase;
    LED_WRITE = 0xff7f0000u;
    for (;;) {
        u32 tick = TTC_COUNT & 0xffffu;
        now += (tick - last) & 0xffffu;
        last = tick;

        u32 sample = (GPIO_IN & BUTTONS) != BUTTONS;
        if (test) {
            /* Same state machine and real timer, reproducible virtual contacts. */
            sample = 0;
            if (round == 0 && phase == GO && now - cue >= hz / 4u) sample = 1;
            if (round == 1 && phase == WAIT && now - start >= hz / 10u) sample = 1;
            if (round == 3 && phase == GO) {
                u32 t = now - cue;
                sample = (t >= hz / 10u && t < hz / 10u + hz / 500u)
                      || t >= hz / 3u;
            }
            if (round == 4) sample = 1;
        }

        if (sample != raw) {
            if (raw != stable) ++bounces;
            raw = sample;
            edge = now;
        }
        u32 press = 0;
        if (raw != stable && now - edge >= debounce) {
            stable = raw;
            press = stable;
        }

        u32 result = 0, delta = 0;
        if (phase == RELEASE) {
            if (sample || stable) release_since = now;
            if (!sample && !stable && now - release_since >= hz / 10u) {
                seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5;
                /* Range 1–3 seconds, without a division library. */
                deadline = now + hz + (((seed & 0xffffu) * (2u * hz)) >> 16);
                start = now;
                phase = WAIT;
            } else if (now - start >= 3u * hz) {
                result = HELD;
            }
        } else if (phase == WAIT) {
            if (press) result = EARLY;
            else if (now >= deadline && !raw) {
                LED_WRITE = 0xff7f0080u;
                __asm__ volatile ("dsb sy" ::: "memory");
                /* Timestamp immediately after the GPIO write reaches the bus. */
                tick = TTC_COUNT & 0xffffu;
                now += (tick - last) & 0xffffu;
                last = tick;
                cue = now;
                phase = GO;
            }
        } else if (phase == GO) {
            if (press && edge - cue <= 3u * hz) {
                result = HIT;
                delta = edge - cue;  /* first edge of the confirmed stable press */
            } else if (now - cue >= 3u * hz &&
                       !(raw != stable && raw && edge - cue <= 3u * hz)) {
                result = TIMEOUT;
            }
        } else if (phase == GAP && now - start >= hz / 2u) {
            phase = RELEASE;
            start = release_since = now;
            bounces = 0;
            m->round = round + 1;
        }
        if (result) {
            LED_WRITE = 0xff7f0000u;
            m->results[round].type = result;
            m->results[round].delta = delta;
            m->results[round].bounces = bounces;
            BARRIER();
            m->completed = ++round;
            phase = round == rounds ? DONE : GAP;
            start = now;
        }
        m->state = phase;
        if (phase == DONE) {
            BARRIER();
            for (;;) __asm__ volatile ("wfe");
        }
    }
}
