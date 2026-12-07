/* Each input byte contains two paddle commands. Board returns the state
   after each simulation tick. Replay rendering happens on the Mac. */
static inline __attribute__((always_inline))
unsigned process(const volatile unsigned char *cmd, volatile unsigned char *out, unsigned size) {
    if (size == 0 || size > 2000) return 0;
    int x=40, y=18, dx=1, dy=1, left=18, right=18;
    unsigned score_l=0, score_r=0;
    for (unsigned f=0; f<size; ++f) {
        unsigned keys=cmd[f];
        left += ((keys&2)!=0) - ((keys&1)!=0);
        right += ((keys&8)!=0) - ((keys&4)!=0);
        if (left<4) left=4;
        if (left>31) left=31;
        if (right<4) right=4;
        if (right>31) right=31;
        x+=dx; y+=dy;
        unsigned event=0;
        if (y<1 || y>34) {dy=-dy; y+=dy*2; event|=1;}
        if ((x==3 && dx<0 && y>=left-4 && y<=left+4) ||
            (x==76 && dx>0 && y>=right-4 && y<=right+4)) {dx=-dx; event|=2;}
        if (x<=0 || x>=79) {
            if (x<=0) ++score_r; else ++score_l;
            event|=4; x=40; y=18; dx=-dx; dy=((score_l+score_r)&1) ? -1 : 1;
        }
        unsigned j=f*7;
        out[j]=x; out[j+1]=y; out[j+2]=left; out[j+3]=right;
        out[j+4]=score_l; out[j+5]=score_r; out[j+6]=event;
    }
    return size*7;
}
