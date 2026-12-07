static inline __attribute__((always_inline)) int absval(int x) {return x<0?-x:x;}
static inline __attribute__((always_inline)) int limit(int x,int lo,int hi) {return x<lo?lo:(x>hi?hi:x);}
static inline __attribute__((always_inline)) int led(int value) {
    MMIO(0xe000a000u)=0xff7f0000u|((value&1)<<7);
    __asm__ volatile ("dsb sy" ::: "memory");
    return (MMIO(0xe000a040u)>>7)&1;
}
static inline __attribute__((always_inline)) int byteat(int word,int shift) {
    return ((unsigned)word>>shift)&255;
}
/* Each branch is a scenario. The four outputs below are the labelled
   observation fields. State is reset at the start of each scenario. */
static inline __attribute__((always_inline))
void calculate(int id,const volatile int *v,volatile int *s,int *out) {
    int x=v[0], y=v[1], z=v[2], t=v[3], a=x,b=y,c=z,d=0;
    switch(id) {
    case 1:  /* Parsed console operation: 1 on, 2 off, 3 read, others rejected. */
        c=x>=1 && x<=3; if (x==1 || x==2) led(x==1);
        d=(MMIO(0xe000a040u)>>7)&1; break;
    case 2:  /* Compare the actual interval between taps with the target. */
        a=x; b=x-s[0]; c=z ? b-y : 0; d=z && absval(c)<=35; s[0]=x; break;
    case 3:  /* Reaction timing after a cue. */
        c=y<0?-1:y-x; d=y<0||c>3000?2:(c<0?1:0); break;
    case 4:  /* Exit status controls the visible number of LED pulses. */
        c=x==0?1:3; d=led(y<2*c && (y&1)==0); break;
    case 5:  /* Transcript intent with confidence and duplicate suppression. */
        c=y>=80 && x>0 && x<=2 && z!=s[0]; if(c){s[0]=z; s[1]+=1; led(x==1);} d=s[1]; break;
    case 6: case 20: /* Consecutive-sample debouncer. */
        if(t){s[0]=0;s[1]=0;s[2]=0;s[3]=0;}
        if(x==s[0])s[1]++;else {s[0]=x;s[1]=1;}
        if(s[1]>=y && s[2]!=x){s[2]=x;s[3]+=x;}
        a=x;b=s[1];c=s[2];d=s[3]; break;
    case 7: /* UART 8N1 samples (LSB first). */
        if(y==0){s[0]=0;s[1]=x==0;}
        if(y>=1 && y<=8) s[0]|=x<<(y-1);
        a=y;b=x;c=s[0];d=y==9?(s[1]&&x?s[0]:-2):-1;break;
    case 8: /* Pulse-width trigger, consuming timestamped edges. */
        if(y){s[0]=x;s[1]=1;}
        c=(!y && s[1])?x-s[0]:-1;
        if(!y){if(c>=0&&c<z)s[2]++;s[1]=0;} d=s[2];break;
    case 9: /* Detect a beat in short PCM envelope windows, then drive LED. */
        c=x>=y && !s[0];s[0]=x>=y; if(c)s[1]++; a=x;b=c;c=s[1];d=led(b);break;
    case 10: /* A vertical arcade bounce, one frame at a time. */
        if(t){s[0]=x;s[1]=y;} a=s[0];b=s[1];c=a+b;
        if(c<1||c>34){s[1]=-s[1];c=a+s[1];}s[0]=c;d=s[1];break;
    case 11: /* Open/closed hand with two-frame confirmation, using replayed points. */
        a=absval(x-y);b=z;c=z>=80 && a>=28;
        if(z<80){s[1]=0;}else{if(c==s[0])s[1]++;else{s[0]=c;s[1]=1;}if(s[1]>=2)s[2]=c;}
        d=s[2];break;
    case 12: /* Acceleration feature, motion classes. */
        a=absval(x)+absval(y)+absval(z-1000);b=s[0];c=absval(a-b);
        d=a<100?0:(c>650?2:1);s[0]=a;break;
    case 13: { /* Four signed PCM samples, energy and zero-crossing features. */
        a=absval(x)+absval(y)+absval(z)+absval(t);
        b=(x<0)!=(y<0);b+=((y<0)!=(z<0));b+=((z<0)!=(t<0));
        c=absval(x);if(absval(y)>c)c=absval(y);if(absval(z)>c)c=absval(z);if(absval(t)>c)c=absval(t);
        d=a<32?0:(b>=2?2:(c>=70?1:3));break;}
    case 14: { /* Three packed pixel rows, exact 3x3 Sobel gradient. */
        a=t;
        b=byteat(x,16)+2*byteat(y,16)+byteat(z,16)-byteat(x,0)-2*byteat(y,0)-byteat(z,0);
        c=byteat(z,0)+2*byteat(z,8)+byteat(z,16)-byteat(x,0)-2*byteat(x,8)-byteat(x,16);
        d=limit(absval(b)+absval(c),0,255);break;}
    case 15: /* Temperature history; hysteresis and a timestamp for entry. */
        a=x;b=y;c=y>=z?1:(y<=t?0:s[0]);if(c&&!s[0])s[1]=x;
        s[0]=c;d=c?s[1]:-1;break;
    case 16: /* Matched bands on a synchronised synthetic vibration window. */
        if(t&1){s[0]=0;s[1]=0;}s[0]+=x*y;s[1]+=x*z;
        a=x;b=s[0];c=s[1];d=(t&2)?(absval(b)+absval(c)<16?0:(absval(b)>absval(c)?4:8)):-1;break;
    case 17: /* Limit a pan command before conversion to a pulse width (us). */
        if(t)s[0]=90;a=x-y;b=limit(a,-z,z);s[0]=limit(s[0]+b,30,150);
        c=s[0];d=1500+(c-90)*8;break;
    case 18: /* Count only full left-to-right crossings past a hysteresis band. */
        a=x;b=y;c=s[0];
        if(!y){s[0]=0;}else if(x<=45){s[0]=-1;}else if(x>=55){if(s[0]==-1)s[1]++;s[0]=1;}
        d=s[1];break;
    case 19: /* Int8 weights for a 15-pixel, ten-output dense classifier. */
        if(x>=0){a=0;b=x>>1;c=(x&1)*8;d=0;
            for(unsigned j=0;j<8;j++){int w=(signed char)byteat(j<4?y:z,(j&3)*8);
                s[x*8+j]=w;d+=w;}
        }else{int best=-100000,second=-100000,label=-1;
            for(int k=0;k<10;k++){int score=s[16*k+15];for(int j=0;j<15;j++)score+=s[16*k+j]*(((y>>j)&1)?1:-1);
                if(score>best){second=best;best=score;label=k;}else if(score>second)second=score;}
            a=1;b=best;c=best-second;d=label;}break;
    case 21: { /* Genuine GPIO read. x selects which of the levels to display. */
        unsigned raw=MMIO(0xe000a060u);a=(raw>>11)&1;b=(raw>>12)&1;c=x;d=x?b:a;break;}
    case 22: { /* Fixed point phase oscillator (8-bit illustration). */
        a=s[0];b=x;c=y;d=y?(a<128?96:-96):(a<128?2*a-127:383-2*a);
        s[0]=(a+x)&255;break;}
    case 23: { /* Checksum after every received byte. */
        unsigned crc=t?65535u:(unsigned)s[0]; a=x;b=crc;
        crc^=(unsigned)x; c=crc;
        for(int k=0;k<8;k++)crc=(crc>>1)^((crc&1)?0xa001u:0u);
        s[0]=crc;d=crc;break;}
    }
    out[0]=a;out[1]=b;out[2]=c;out[3]=d;
}
