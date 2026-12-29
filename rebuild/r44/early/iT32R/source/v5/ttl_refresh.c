/* Foreground Gr FEC changes. Reassert TTL on the affected group even when
 * the transmitter already shows TTL. Never issue a metering or trigger packet. */
#include <stdint.h>
#include "model_rf.h"
#define B(a) (*(volatile uint8_t*)(uintptr_t)(a))
#define H(a) (*(volatile uint16_t*)(uintptr_t)(a))
#define W(a) (*(volatile uint32_t*)(uintptr_t)(a))
#define TIME W(0x20001100)
typedef struct {
    uint32_t identity,tx;
    uint8_t value[4],pending,repeat,phase;
    uint32_t last[4];
} Fec;
#define S ((volatile Fec*)0x1000f9a0)
_Static_assert(sizeof(Fec)<=64,"Gr FEC");
extern unsigned qs_session(void),qs_send(int,unsigned,unsigned,unsigned),ttl_get(void);
void fec_note(void){S->tx=TIME;}
static uint32_t owner(void){
    unsigned mount=B(0x200000c9);
    if(B(0x20000be7)!=1 || B(0x20000828)!=3 || (B(0x20000afb)&3)==2 || mount>1)return 0;
    return ((mount+1)<<24)|(B(0x200000bc)<<16)|(B(0x2000082b)<<8)|B(0x20000829);
}
void fec_watch(void){
    unsigned id=owner(),m=B(0x200000c9),same=id==S->identity;
    if(!same){S->identity=id;S->pending=S->repeat=S->phase=0;}
    if(!id)return;
    for(unsigned i=0;i<4;i++){
        unsigned j=m+i,bit=1u<<i;
        unsigned v=(j<4 && !B(0x20000afc+j))?B(0x20000b28+j):255;
        unsigned old=S->value[i];S->value[i]=v;
        if(v==255){
            S->pending&=~bit; S->repeat&=~bit; S->phase&=~bit;
        }else if(same && v!=old){
            S->pending|=bit;
            S->repeat&=~bit;
            S->phase&=~bit;
            S->last[i]=TIME;
        }
    }
}
void fec_service(void){
    fec_watch();
    unsigned mask=S->pending;
    if(!mask || (B(0x200000a5)&128) || H(0x1000ff90) || B(0x20000a05) ||
       B(0x20000b72) || B(0x20000b75) || B(0x20000112) || (W(0x40003808)&0x81) ||
       qs_session() || model_rf_busy() || TIME-S->tx<5)return;
    unsigned m=B(0x200000c9);
    while(mask){
        unsigned i=__builtin_ctz(mask),bit=1u<<i,j=i+m;
        mask&=~bit;
        if(TIME-S->last[i] < ((S->repeat&bit)?65u:25u))continue;
        if(owner()!=S->identity || j>=4 || B(0x20000afc+j))return;
        unsigned direct=ttl_get()&2,ext=(S->phase&bit)&&direct;
        /* E6 = signed third-stop index with a reserved prefix. Display only.
           Godox mode always ends on the ordinary B1=0. */
        unsigned v=S->value[i];
        int raw=(int8_t)v;
        if(raw>18 || raw< -18 || (raw&1))direct=ext=0;
        unsigned arg=ext?0xa0u+(18-raw)/2:0;
        S->tx=TIME;
        if(!qs_send(j,ext?0xe6:0xb1,arg,i+10))return;
        if(!ext && direct){S->phase|=bit;return;}
        S->phase&=~bit;
        if(S->repeat&bit)S->pending&=~bit;
        else{S->repeat|=bit;S->last[i]=TIME;}
        return;
    }
}
