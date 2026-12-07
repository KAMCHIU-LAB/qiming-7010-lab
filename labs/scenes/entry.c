#include <stdint.h>
#include "kernel.h"

/* One CPU0 job. The host initializes the mailbox with a fresh run number. */
__attribute__((section(".text.entry"), used, noreturn))
void start(void) {
    volatile uint32_t *m = (volatile uint32_t *)0x22000u;
    unsigned n = process((const volatile unsigned char *)0x23000u,
                         (volatile unsigned char *)0x27000u, m[0]);
    m[3] = n;
    m[4] = m[1];
    __asm__ volatile ("dmb sy" ::: "memory");
    m[5] = 0x52454144u;
    __asm__ volatile ("dsb sy" ::: "memory");
    for (;;) __asm__ volatile ("wfe");
}
