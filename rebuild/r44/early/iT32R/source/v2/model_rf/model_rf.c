#include <stdint.h>
#include "model_rf.h"
#define MR8(x) (*(volatile uint8_t *)(uintptr_t)(x))
#define MR16(x) (*(volatile uint16_t *)(uintptr_t)(x))
#define MR32(x) (*(volatile uint32_t *)(uintptr_t)(x))
#define MR_LED MR8(0x20000aea)
#define MR_DIM MR8(0x20000aeb)
#define MR_SHADOW MR8(0x20001581)
#define MR_TIME MR32(0x20001100)
#define MR_MOUNT MR8(0x200000c9)
typedef struct {
    uint32_t pending; /* low 16 D3, high 16 D1 */
    uint32_t identity;
    uint32_t last;
    uint16_t on;
    uint8_t level[16];
} ModelRadio;
#define MR ((volatile ModelRadio *)0x1000fc20u)
_Static_assert(sizeof(ModelRadio)<=64,"CCM model RF window");

static uint32_t mr_context(void) {
    uint32_t radio=MR32(0x20000828);
    if ((radio&255)!=3 || (MR8(0x20000afb)&3)==2 ||
        MR8(0x20000be7)!=1 || MR_MOUNT>1) return 0;
    return ((radio>>8)&255) | ((radio>>8)&0xff0000u) |
           (MR8(0x200000bc)<<8) | ((1u+MR_MOUNT)<<24);
}
void model_rf_init(void) {
    MR->pending=0;
    MR->identity=0;
    MR->on=0;
}
unsigned model_rf_local(void) {return !!MR_LED;}
unsigned model_rf_level(void) {
    unsigned v=MR_DIM;
    return v>=9 ? 100 : 10*(v+1);
}
void model_rf_preview(unsigned on) { MR_LED=!!on; }
unsigned model_rf_busy(void) {return !!MR->pending;}
void model_rf_note_tx(void) {if (MR->pending) MR->last=MR_TIME;}
int model_rf_set(unsigned id,unsigned on,unsigned pct) {
    if (id>16 || on>1 || (pct && (pct<10 || pct>100))) return 0;
    if (!id) {
        if (on && pct) MR_DIM=(pct-1)/10;
        MR_SHADOW=on;
        MR_LED=on;
        return 1;
    }
    uint32_t ctx=mr_context();
    if (!ctx) { model_rf_init(); return 0; }
    if (ctx!=MR->identity) {model_rf_init(); MR->identity=ctx;}
    unsigned i=id-1, bit=1u<<i;
    uint32_t mask=MR->pending;
    if (!mask) MR->last=MR_TIME;
    if (!on) {
        MR->on&=~bit;
        mask=(mask&~(bit<<16))|bit;
        MR->level[i]=0;
    } else {
        if (!(MR->on&bit) || !pct) mask|=bit;
        MR->on|=bit;
        if (pct) {
            MR->level[i]=pct;
            mask|=bit<<16;
        }
    }
    MR->pending=mask;
    return 1;
}
void model_rf_poll(void) {
    uint32_t mask=MR->pending;
    if (!mask) return;
    if (mr_context()!=MR->identity) {model_rf_init();return;}
    uint32_t now=MR_TIME;
    if ((MR8(0x200000a5)&128) || MR16(0x1000ff90) ||
        (MR8(0x2000009c)&1) || MR16(0x20000840) ||
        MR8(0x20000ae5) || MR8(0x20000a05) || MR8(0x20000112) ||
        MR8(0x20000b72) || (MR32(0x40003808)&0x81)) {
        MR->last=now; return;
    }
    if (now-MR->last<5) return;
    /* First mute other groups for solo, then turn on, then apply brightness. */
    uint32_t off=(mask&65535u)&~(unsigned)MR->on;
    unsigned k=__builtin_ctz(off ? off : mask);
    unsigned i=k&15;
    unsigned cmd=k<16 ? 0xd3 : 0xd1;
    unsigned value=k<16 ? ((MR->on>>i)&1u) : MR->level[i];
    int slot=(int)i+MR_MOUNT-(i>=6 ? 16 : 0);
    ((void (*)(int,unsigned,unsigned))0x08022e81u)(slot,cmd,value);
    MR->last=MR_TIME;
    if (MR8(0x20000863)==0xa9 && MR8(0x20000864)==((10+i)&15) &&
        MR8(0x20000865)==cmd && MR8(0x20000866)==value)
        MR->pending=mask&~(1u<<k);
}
