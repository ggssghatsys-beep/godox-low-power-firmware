#include <stdint.h>

#define B(a) (*(volatile uint8_t *)(uintptr_t)(a))
#define H(a) (*(volatile uint16_t *)(uintptr_t)(a))
#define W(a) (*(volatile uint32_t *)(uintptr_t)(a))
enum { GROUPS=13, ALL=0x1fff, OFF=255, MODE=0xb1, POWER=0xbd, TIMES=0xbe, HZ=0xbf };
enum { IDLE, MULTI, RESTORE, SUSPENDED };
typedef struct {
    uint32_t link;
    uint16_t mask, pending, known, gr_mode;
    uint16_t activity;
    uint8_t phase, shared, count, rate, inflight;
    uint8_t sent[16];
    uint32_t target;
} State;
#define S ((volatile State *)0x1000fc50)
_Static_assert(__builtin_offsetof(State,phase)==14,"poll_fast ABI");
_Static_assert(sizeof(State)<=0x30,"heap reservation");
extern void *r2_boot(void *,unsigned);
extern void r2_poll(void);
extern unsigned checked_a9(int slot,unsigned cmd,unsigned value,unsigned wire);

// The native roller selection indices are CH 0..31, ID 0 (OFF)..99.
#define DEBT_BASE 0x1000fac0u
#define DEBT_SIZE 400u
_Static_assert(DEBT_BASE+DEBT_SIZE==0x1000fc50,"bitmap reservation");
enum { CLEAR, RECORD, LOOKUP };
// Restore responsibility belongs to receivers on the RF link. Camera/mount
// is part of the live send cache, but does not partition the receiver ledger.
__attribute__((section(".linkcode"),noinline))
static unsigned debt(unsigned link,unsigned op) {
    unsigned ch=link & 255, id=(link>>8)&255;
    if (ch>=32 || id>=100) return 0;
    volatile uint32_t *entry=(volatile uint32_t *)(DEBT_BASE+4*id);
    uint32_t bit=1u<<ch, saved=*entry;
    if (op==RECORD) *entry=saved|bit;
    if (op==CLEAR) *entry=saved&~bit;
    return saved&bit;
}
void *boot(void *pool,unsigned size) {
    for (unsigned i=0;i<64+DEBT_SIZE;i++) B(DEBT_BASE+i)=0;
    return r2_boot(pool,size-64-DEBT_SIZE);
}
static int native_layout(void) { return B(0x200000bc)==1 && !B(0x200000c9); }
unsigned get(void) {
    unsigned mask=S->mask;
    if (native_layout()) mask=(mask & ~1u) | (B(0x20000b3f)==1);
    return mask;
}
void set(unsigned mask) {
    S->mask=mask & ALL;
    if (native_layout()) {
        B(0x20000b3f)=mask&1;
        B(0x200009fa)=(B(0x200009fa)&~8u)|((mask&1)<<3);
    }
}
static int sender(void) {
    unsigned scene=B(0x20000be3);
    return B(0x20000828)==3 && B(0x200000c9)<=1 &&
           (scene==1 || (scene==3 && B(0x20000829)<32 && B(0x2000082b)<100));
}
static int multi(void) { return (B(0x20000af9)&3)==2; }
static unsigned wanted(unsigned key,unsigned i) {
    return (key & (1u<<i)) ? key>>16 : OFF;
}
static int context(void);
unsigned native_d(unsigned value,unsigned caller) {
    if (!context() || S->phase!=MULTI) return value;
    value=(get()&1) ? B(0x1000ff34) : OFF;
    // R2 periodic Multi delta uses its own D shadow. Let its caller finish that
    // shadow update even when the extension already put the same D value on the FIFO.
    if ((caller==0x080a23b7 || caller==0x0802764d) &&
        (S->known&1) && S->sent[0]==value) return 256;
    return value;
}
__attribute__((section(".linkcode"),noinline))
static int context(void) {
    if (!sender()) {
        if (S->phase) S->phase=SUSPENDED;
        return 0;
    }
    uint32_t link=B(0x20000829) | B(0x2000082b)<<8 | B(0x200000bc)<<16 | (uint32_t)B(0x200000c9)<<24;
    if (link!=S->link) {
        S->phase=debt(link,LOOKUP) ? SUSPENDED : IDLE;
        S->link=link;
    }
    if (multi() && S->phase!=MULTI) {
        S->phase=MULTI;
        S->known=0;
        S->target=~0u;
        S->shared=0;
        S->pending=0xffff;
    } else if (!multi() && (S->phase==MULTI || S->phase==SUSPENDED)) {
        S->phase=RESTORE;
        S->pending=0xffff;
        S->gr_mode=0;
    }
    return 1;
}
static void applied(unsigned i,unsigned value) {
    unsigned bit=1u<<i;
    S->sent[i]=value;
    S->known|=bit;
    if (wanted(S->target,i)==value) S->pending&=~bit;
    else S->pending|=bit;
}
// Runs after the native four-byte FIFO transfer, also for callers entering at 08022DC8.
void observed(void) {
    S->activity++;
    // These are the four actual data writes captured at R2's synchronous FIFO byte hook.
    if (B(0x1000fc80)!=0xa9) return;
    unsigned wire=B(0x1000fc81), cmd=B(0x1000fc82), value=B(0x1000fc83);
    if (cmd!=MODE && cmd!=POWER && cmd!=TIMES && cmd!=HZ) return;
    if (!context() || S->phase!=MULTI) return;
    debt(S->link,RECORD);
    if (wire==0x50) {
        if (cmd==MODE) {
            if (value==2) S->shared|=1;
            else S->shared&=~1u;
        }
        // Capture the live editor snapshot. OEM camera paths may transform the count.
        if (cmd==TIMES) { S->shared|=2; S->count=B(0x20000ae0); }
        if (cmd==HZ) { S->shared|=4; S->rate=B(0x20000ae2); }
        if (cmd==POWER) for (unsigned i=0;i<16;i++) applied(i,value);
    } else if (wire<16) {
        if (cmd==POWER) applied((wire+3)&15,value);
        if (cmd==MODE && value!=2) S->shared&=~1u;
    }
}
static unsigned gr_restore(void) {
    unsigned i=__builtin_ctz((unsigned)S->pending), wire=(i+13)&15;
    int slot=(int)wire-10+B(0x200000c9);
    unsigned bit=1u<<i, link=S->link;
    unsigned mode, power, ttl=0;
    if (i==0 || i>=GROUPS) {
        mode=B(0x20000afa+slot);
        power=B(0x1000ff20+slot);
        ttl=mode==0 && slot<4;
    } else {
        unsigned record=0x1000ffa0+2*(i-1);
        mode=B(record);
        power=B(record+1);
    }
    if (!(S->gr_mode & bit) || ttl) {
        if (!checked_a9(slot,MODE,!ttl,wire) || S->link!=link || S->phase!=RESTORE) return 0;
        S->gr_mode|=bit;
        if (ttl) S->pending&=~bit;
    } else if (checked_a9(slot,0xbc,mode==1 ? (power>100?100:power) : OFF,wire) &&
               S->link==link && S->phase==RESTORE) {
        S->pending&=~bit;
    } else return 0;
    if (!S->pending) {
        debt(S->link,CLEAR);
        S->phase=IDLE;
    }
    return 1;
}
static int busy(void) {
    return (B(0x200000a5)&0x80) || B(0x20000bdd) || B(0x20000bde) ||
           W(0x1000fd14) || B(0x1000fd19) || B(0x1000fda3)==4;
}
static unsigned target(void) {
    unsigned mask=get(), start=0x20000b3c+B(0x200000c9);
    for (unsigned j=0;j<3;j++) if (B(start+j)==1) mask|=1u<<(GROUPS+j);
    return mask | B(0x1000ff34)<<16;
}
static unsigned pending(void) {
    unsigned key=target();
    if (key==S->target) return S->pending;
    unsigned bits=0xffff & ~S->known;
    for (unsigned i=0;i<16;i++)
        if (S->sent[i]!=wanted(key,i)) bits|=1u<<i;
    S->pending=bits;
    S->target=key;
    return bits;
}
static unsigned common(void) {
    if (!(S->shared&1)) return MODE;
    if (!(S->shared&2) || S->count!=B(0x20000ae0)) return TIMES;
    if (!(S->shared&4) || S->rate!=B(0x20000ae2)) return HZ;
    return 0;
}
static int step(void) {
    unsigned cmd=common();
    if (cmd) {
        unsigned arg=cmd==MODE ? 2 : B(cmd==TIMES ? 0x20000ae0 : 0x20000ae2);
        return checked_a9(0x50,cmd,arg,0x50);
    }
    unsigned bits=pending();
    if (!bits) return 0;
    unsigned i=__builtin_ctz(bits), wire=(i+13)&15;
    return checked_a9((int)wire-10+B(0x200000c9),POWER,wanted(S->target,i),wire);
}
extern void delay(unsigned);
// Foreground mode commit / full-sync return. Never spin on a rejected FIFO write.
static void drain(unsigned limit) {
    if (!S->phase || S->inflight) return;
    if (S->phase==MULTI && !common() && !pending()) return;
    unsigned link=S->link, phase=S->phase;
    S->inflight=1;
    while (limit-- && context() && S->link==link && S->phase==phase && !busy()) {
        if (S->phase==MULTI) {
            if (!step()) break;
        } else if (S->phase!=RESTORE || H(0x1000ff90) || !gr_restore()) break;
        delay(500);
    }
    S->inflight=0;
}
void prepare(void) {
    if (B(0x20000be3)==1 && context()) drain(32);
}
int trigger(unsigned test) {
    if (!context()) return B(0x20000be3)!=3 || B(0x20000828)!=3;
    if (S->phase!=MULTI)
        return S->phase!=RESTORE && !S->inflight && (B(0x20000be3)!=3 || !busy());
    if (test) drain(19);
    return !S->inflight && !busy() && !common() && !pending();
}
// Called from the native sender TEST leg before C0 and the OEM full sync.
__attribute__((section(".linkcode"),noinline))
int test_preflight(void) {
    if (B(0x20000be3)!=3) return 1;
    if (!context() || S->inflight || busy()) return 0;
    unsigned link=S->link, mode=multi();
    drain(32);
    return context() && S->link==link && multi()==mode && !busy() && trigger(0);
}
void poll(void) {
    unsigned before=S->activity;
    r2_poll();
    if (context() && B(0x20000be3)==1 && S->phase && before==S->activity) drain(1);
}
