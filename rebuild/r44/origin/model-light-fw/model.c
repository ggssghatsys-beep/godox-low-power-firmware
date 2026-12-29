#include "model.h"

static uint32_t identity(void) {
    return R8(0x20000829) | ((uint32_t)R8(0x2000082b)<<8) |
           ((uint32_t)R8(0x200000bc)<<16) | ((uint32_t)R8(0x200000c9)<<24);
}
static int sender(void) {
    return R8(0x20000828)==3 && (R8(0x20000af9)&3)!=2 && R8(0x200000c9)<=1;
}
uint32_t all_groups(void) {
    unsigned mount=R8(0x200000c9);
    uint32_t mask=has_local()?1:0;
    for (unsigned i=0;i<16;i++) {
        unsigned mode=i<4?R8(0x20000afa+i+mount):R8(0x1000ffa0+2*(i-4));
        if (mode==1 || (mode==0 && (i<3 || (!mount && i==3)))) mask |= bit(i+1);
    }
    return mask;
}
static void clear_state(void) {
    volatile uint8_t *p=(volatile uint8_t *)S;
    for (unsigned i=0;i<sizeof *S;i++) p[i]=0;
}
void *boot(void *pool,unsigned size) {
    clear_state();
    return FN(0x080a3584,void *(*)(void *,unsigned))(pool,size-128);
}
void invalidate(void) {
    if (S->active && ROOT) FN(0x0804e398,void (*)(uint32_t))(ROOT);
}
void boundary(void) {
    S->wait_set |= S->key_down || R8(0x20001044);
    S->wait_touch |= S->touch_down;
    S->key_down=S->touch_down=S->editing=S->dragged=0;
    S->pointer=NONE;
    S->transition_frame=0;
    R32(0x20000094)=0;
}
void leave(void) {
    boundary();
    S->active=0;
}
static int test_owns_radio(void) {
    return R32(0x1000fd14)!=0 || R8(0x1000fd19) || R8(0x1000fda3)==4;
}
static void clear_history(void) {
    S->sync=S->pending_level=S->pending_power=0;
    for (int i=0;i<16;i++) S->sent[i]=S->desired[i]=S->pct[i]=S->sent_pct[i]=0;
    S->context_valid=0;
}
/* A normal scene change releases the inputs. Only the same RF context can
 * finish a submitted request, even with the drawer closed. */
int check_context(void) {
    if (!S->context_valid) return 0;
    if (!sender() || S->context!=identity() || test_owns_radio()) {
        int repaint=S->active && R8(0x20000be3)==11 && ROOT;
        if (S->active) leave();
        clear_history();
        if (repaint) FN(0x0804e398,void (*)(uint32_t))(ROOT);
        return 0;
    }
    if (S->active && R8(0x20000be3)!=11) leave();
    return 1;
}
int session(void) {
    if (S->active) check_context();
    return S->active;
}
void construct(void) {
    FN(0x080a3fd4,void (*)(void))();
    if (S->active) leave();
    check_context();
    if (!sender() || test_owns_radio() || !ROOT) return;
    S->context=identity();
    S->context_valid=1;
    S->active=1;
    S->half=S->page=0;
    uint32_t groups=all_groups();
    S->focus=groups?__builtin_ctz(groups):SYNC_KEY;
    S->last_local=LOCAL_ON;
    boundary();
}
int switch_state(uint32_t mask) {
    int result=-1;
    for (int g=0;g<17;g++) if (mask & bit(g)) {
        int state=g?S->desired[g-1]:(LOCAL_ON?ON:OFF);
        if (state==UNKNOWN || (result>=0 && result!=state)) return UNKNOWN;
        result=state;
    }
    return result<0?UNKNOWN:result;
}
static void queue_level(int i) {
    if (S->desired[i]==ON && S->pct[i] && S->pct[i]!=S->sent_pct[i])
        S->pending_level |= bit(i);
    else S->pending_level &= ~bit(i);
}
static void request_power(uint32_t mask,int on) {
    if (mask & 1) {
        LOCAL_ON=on;
        R8(0x2000153d)=on;
    }
    for (int i=0;i<16;i++) if (mask & bit(i+1)) {
        S->desired[i]=on?ON:OFF;
        if (S->sent[i]!=S->desired[i]) S->pending_power |= bit(i);
        else S->pending_power &= ~bit(i);
        queue_level(i);
    }
    S->last_edit=tick();
}
void switch_power(uint32_t mask) {
    mask &= all_groups();
    request_power(mask,switch_state(mask)!=ON);
}
void sync_all(void) {
    /* A second press replaces the outstanding work with a full new pass. */
    uint32_t enabled=all_groups();
    S->sync=0xffff;
    S->pending_power=S->pending_level=0;
    for (int i=0;i<16;i++) {
        if (S->desired[i]!=ON || !(enabled & bit(i+1))) S->desired[i]=OFF;
    }
    S->last_edit=tick();
}
void toggle_inter(void) {
    if (!local_capable()) return;
    R8(0x20001548)=INTER=!INTER;
}
void set_strength(uint32_t mask,unsigned pct,enum LevelInput input) {
    if (pct<10 || pct>100) return;
    mask &= all_groups();
    if (!mask) return;
    if (input==LEVEL_SLIDE && switch_state(mask)!=ON) request_power(mask,1);
    if (mask & 1) LOCAL_LEVEL=(pct-1)/10;
    for (int i=0;i<16;i++) if (mask & bit(i+1)) {
        S->pct[i]=pct;
        queue_level(i);
    }
    /* Repeated slide samples replace the value without restarting the debounce. */
    if (input==LEVEL_COMMIT) S->last_edit=tick();
}
int strength(uint32_t mask) {
    int value=-1;
    for (int g=0;g<17;g++) if (mask & bit(g)) {
        int v=g?S->pct[g-1]:10*(clamp(LOCAL_LEVEL,0,9)+1);
        if (!v || (value>=0 && value!=v)) return 0;
        value=v;
    }
    return value>0?value:0;
}
/* The existing A9 FIFO observer sees only calls that passed both native gates.
 * This confirms submission to the transmitter. It supplies no receiver status. */
void observe_tx(void) {
    FN(0x080a3674,void (*)(void))();
    if (S->context_valid) {
        S->last_rf=tick();
        if (S->sending && R8(0x20000863)==0xa9 &&
            R8(0x20000864)==(S->sending-1+10)%16 &&
            R8(0x20000865)==S->tx_opcode) S->seen=1;
    }
}
void observe_trigger(void) {
    if (S->context_valid) S->last_rf=tick();
    FN(0x08022454,void (*)(void))();
}
static void service(uint32_t now) {
    if (!check_context()) return;
    if (S->transition_frame) advance_transition(now);
    if (S->active && S->last_local!=LOCAL_ON) {
        S->last_local=LOCAL_ON;
        invalidate();
    }
    uint32_t pending=S->sync|S->pending_power|S->pending_level;
    if (!pending || R8(0x20000bdd) || R8(0x20000bde) ||
        (R8(0x200000a5)&0x80) || R16(0x1000ff90) ||
        now-S->last_rf<100 || now-S->last_edit<75) return;
    int i=__builtin_ctz(pending);
    if (!(all_groups() & bit(i+1))) {
        S->desired[i]=OFF;
        S->pending_level &= ~bit(i);
        if ((S->sync & bit(i)) || S->sent[i]==ON) S->pending_power |= bit(i);
        else S->pending_power &= ~bit(i);
        if (!((S->sync|S->pending_power)&bit(i))) return;
    }
    int power=((S->sync|S->pending_power) & bit(i))!=0;
    int slot=i+R8(0x200000c9)-(i>=6?16:0);
    uint8_t opcode=power?0xd3:0xd1;
    uint8_t arg=power?(S->desired[i]==ON):S->pct[i];
    S->sending=i+1;
    S->tx_opcode=opcode;
    S->seen=0;
    FN(0x08022dbc,void (*)(int,unsigned,unsigned))(slot,opcode,arg);
    S->sending=0;
    if (!S->seen) return;
    if (power) {
        S->sync &= ~bit(i);
        S->sent[i]=S->desired[i];
        S->pending_power &= ~bit(i);
        /* Each transmitted ON (including explicit sync) restores the known level. */
        S->sent_pct[i]=0;
        queue_level(i);
    } else {
        S->sent_pct[i]=arg;
        S->pending_level &= ~bit(i);
    }
    invalidate();
}
void radio_poll(void) {
    /* Sole top-level foreground RF poll. Do not insert TX in a nested LVGL refresh. */
    FN(0x080273d0,void (*)(void))();
    if (S->context_valid) service(tick());
}
