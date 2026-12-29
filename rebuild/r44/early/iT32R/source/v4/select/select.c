/* iT32R V1.02. Mirrors the mounted-idle selector at 080a2c9e, 0808d350,
 * 080a2f26 and 080a2fac. The host journals the restore set before the first mute. */
#include <stdint.h>
#define B(a) (*(volatile uint8_t *)(uintptr_t)(a))
#define H(a) (*(volatile uint16_t *)(uintptr_t)(a))
#define TIME H(0x20001100)
#define MODE B(0x20000afc)
extern unsigned lamps_live(void);
extern unsigned qs_send(int slot,unsigned opcode,unsigned value,unsigned wire);
typedef struct {
    uint32_t mask;
    uint16_t muted,last,pair;
    uint8_t active,closing,busy,ch,id,index,phase,mute,delay;
} Session;
_Static_assert(sizeof(Session)<=32,"CCM selector window");
#define S ((volatile Session*)0x1000f980)
static int master(void){
    return B(0x200000c9)==1 && MODE<=2 && B(0x20000828)==3 &&
        B(0x20000be7)==1 && (B(0x20000afb)&3)!=2;
}
static int channel(void){
    return S->ch==B(0x20000829) && S->id==B(0x2000082b);
}
static unsigned blocked(void){
    return S->busy || (B(0x200000a5)&128) || H(0x1000ff90);
}
unsigned qs_enter(void){
    if(S->active || !master())return 0;
    S->ch=B(0x20000829);S->id=B(0x2000082b);
    S->mask=0; S->active=1;
    return 1;
}
void qs_mask(unsigned bits){S->mask=bits&0x1ffff;}
void qs_leave(void){if(S->active) S->closing=1;}
unsigned qs_busy(void){
    return S->active && (S->closing || S->phase || S->delay || blocked() ||
        !channel() || !master() || S->muted!=((lamps_live()&~S->mask)>>1));
}
unsigned qs_gate(unsigned cmd,unsigned caller){
    if(!S->active || (cmd!=256 && cmd!=9 && cmd!=0x19))return 1;
    if(!master()||!channel())return S->closing;
    if(qs_busy())return 0;
    if(cmd==256)return (S->mask&1) && MODE<2;
    if(cmd==0x19 && MODE!=2 && (B(0x1000fcda)!=4 || (!(caller>=0x0800ed10 && caller<0x0801227c)
       && !(caller>=0x08013944 && caller<0x08014134))))return 0;
    return !!(S->mask & lamps_live() & ~1u);
}
/* Called before writing A9 into the native TX buffer. Accept signed and
 * zero-extended slot forms. Negative return suppresses a broadcast. */
int qs_filter(int slot,unsigned cmd,unsigned arg){
    if(S->active && master() && (cmd==0xb1 || cmd==0xbc) && channel() && B(0x200000c9)==1){
        if(slot==0x50)return -1;
        unsigned i=(uint8_t)(slot+9);
        if(i<16){
            i=(i+6)&15;
            if(S->phase && i==S->index ? S->mute : (S->muted>>i)&1)
                return cmd==0xb1?1:255;
        }
    }
    return (uint8_t)arg;
}
static unsigned pair(unsigned i){
    unsigned mode=i<4?B(0x20000afd+i):B(0x1000ff98+2*i);
    unsigned p=mode==1?(i<4?B(0x1000ff21+i):B(0x1000ff99+2*i)):
        (!mode && i<4?B(0x20000b29+i):255);
    return mode|(p<<8);
}
void qs_service(void){
    if(!S->active || blocked() || !master() || !channel())return;
    if(S->delay && (uint16_t)(TIME-S->last)<5)return;
    S->delay=0;
    if(!S->phase){
        unsigned diff=S->muted^(S->closing?0:(lamps_live()&~S->mask)>>1);
        if(!diff){
            if(S->closing){S->active=0; S->closing=0;}
            return;
        }
        S->index=__builtin_ctz(diff);
        S->mute=!(S->muted&1u<<S->index);
        S->phase=1;
    }
    S->busy=1;
    unsigned i=S->index, value=S->mute?0xff02:pair(i);
    if(S->pair!=value){S->pair=value; S->phase=1;}
    unsigned phase=S->phase,m=value&255,p=value>>8;
    if((phase&1)||m){
        unsigned opcode=phase&1?0xb1:0xbc;
        unsigned arg=phase&1?!!m:(m==1?p:255);
        if(!qs_send((int)i+1-(i>=6?16:0),opcode,arg,(i+10)&15))goto out;
    }else if(phase==4 && i<4){
        B(0x1000ffc8+6*i)=p;
        B(0x20000e1d+i)=((int(*)(unsigned))0x08017349)(p);
        ((void(*)(void))0x0802a181)();
    }
    S->last=TIME; S->delay=1;
    if(!S->mute && pair(i)!=value){S->phase=1;goto out;}
    if(phase==4){
        S->muted^=1u<<i;
        S->phase=0;
    }else S->phase=phase+1;
out:
    S->busy=0;
}

unsigned qs_session(void){return S->active;}
void qs_resume(unsigned ch,unsigned id,unsigned bits){
    if(S->active || !master() || B(0x20000829)!=ch || B(0x2000082b)!=id)return;
    S->ch=ch;S->id=id;S->muted=bits;S->closing=1;S->active=1;
}
