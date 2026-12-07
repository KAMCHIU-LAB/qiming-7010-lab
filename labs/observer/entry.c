#include <stdint.h>
#define MMIO(a) (*(volatile uint32_t *)(a))
#define BARRIER() __asm__ volatile ("dmb sy" ::: "memory")
#include "kernel.h"

/* input = (scenario, number of steps, rows of four i32)... ; output is a
   durable mirror of the live mailbox at every checkpoint. */
__attribute__((used,section(".text.entry"),noreturn))
void start(void) {
    volatile uint32_t *m=(volatile uint32_t *)0x22000u;
    volatile uint32_t *live=(volatile uint32_t *)0x22100u;
    const volatile int *input=(const volatile int *)0x23000u;
    volatile int *out=(volatile int *)0x27000u;
    unsigned i=0, records=0, words=m[0]/4;
    volatile int state[180];
    while (i+2<=words) {
        int id=input[i++]; unsigned count=(unsigned)input[i++];
        if (id<1 || id>23 || !count || count>(words-i)/4 || count>1024-records) break;
        for (unsigned j=0;j<180;++j) state[j]=0;
        for (unsigned j=0;j<count;++j,i+=4) {
            int values[4];
            calculate(id,input+i,state,values);
            unsigned seq=records+1;
            out[7*records]=seq; out[7*records+1]=id; out[7*records+2]=j;
            live[2]=id; live[3]=j;
            for (unsigned k=0;k<4;++k) {out[7*records+3+k]=values[k]; live[4+k]=(uint32_t)values[k];}
            BARRIER(); live[0]=seq; BARRIER();
            while (live[1]!=seq) __asm__ volatile ("nop");
            ++records;
        }
    }
    m[3]=(i==words)?records*28:0; m[4]=m[1]; BARRIER();
    m[5]=0x52454144u; __asm__ volatile ("dsb sy" ::: "memory");
    for (;;) __asm__ volatile ("wfe");
}
