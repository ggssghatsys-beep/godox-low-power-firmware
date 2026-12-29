#include <stdint.h>
#define B(p) (*(volatile uint8_t*)(p))
#define HEAD B(0x1000fc06)
#define SEEN B(0x1000fc07)
/* Filtered group, Auto only. Do not overwrite an exact native code with
   an equivalent but differently calibrated linear code. */
unsigned matched_ttl(unsigned g,unsigned k,unsigned v){
    if(k==0xc0||k==0xb3||k==0xb4||k==0xb1||(B(0x1000fc00)&1)){
        HEAD=SEEN=0;return 0;
    }
    if(g==80){
        if(k==0xe0){HEAD=v;SEEN=0;}
        return 0;
    }
    if(k==0xb9){SEEN=g+1;return 0;}
    if(k!=0xe5)return 0;
    unsigned h=HEAD,seen=SEEN,m=B(0x20000b89);
    HEAD=SEEN=0;
    if(m==1 && (h&0xfe)==0x10)return 0;
    if(m==1 && !h)return 0;
    if(seen==g+1)return 1;
    unsigned idx=B(0x20000b3d),mode=B(0x20000afb);
    if(idx>16 || (mode&3) || (m!=3 && ((mode>>4)&1)!=(h&1)))return 1;
    static const uint8_t table[8][3]={{0},{0},{48,59,75},{32,17,17},{80,10,9},{64,11,2},{0},{96,10,5}};
    if(m<2||m>7||m==6||table[m][0]!=(h&254))return 1;
    int n=((int)v-112)*(m==2?3:5),d=m==2?2:4;
    int code=table[m][1+(h&1)]+(n+(n<0?-d/2:d/2))/d;
    if(code>=0 && code<=255 && !(m==2 && (h&1) && code<64))
        B(0x1000ff48u+idx)=code^((m==2 && (h&1))?128:0);
    return 1;
}
