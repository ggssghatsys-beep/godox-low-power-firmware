#include <stdint.h>
#define BYTE(a) (*(volatile uint8_t *)(a))
#define PTR(a) (*(void *volatile *)(a))
#define PHASE BYTE(0x1000fa59)
#define TIME (*(volatile uint16_t *)0x1000fa5a)
#define ORIGIN_X (*(volatile uint16_t *)0x1000fa5c)
#define ORIGIN_Y BYTE(0x1000fa5e)
extern void previous_touch(void *), native_toggle(void), refresh_shoe(void), refresh_receiver(void);
extern uint32_t tick(void);
extern void *screen_active(void *);
extern int scroll_y(void *);

enum { IDLE, FIRST, WAITING, SECOND, IGNORE };
static int target(int role, int x, int y) {
    const int16_t *mode = PTR(0x20000cb8);
    if (mode && y >= 0 && y <= 26 && x >= mode[10] - (role == 1 ? 8 : 2) && x <= mode[12]+8) return 1;
    const int16_t *number = PTR(role == 1 ? 0x2000196c : 0x20001bac);
    if (number && x >= 60 && x <= 259 && y >= number[11]-4 && y <= number[13]+4) return 2;
    return 0;
}
static void gesture(int x, int y, int down) {
    int phase = PHASE & 7;
    if (phase == IGNORE || (!down && phase == IDLE)) {
        if (!down) PHASE = IDLE;
        return;
    }
    unsigned now=tick();
    unsigned age=(uint16_t)(now-TIME);
    if (!down && phase == WAITING) {
        if (age>440) PHASE=IDLE;
        return;
    }
    void *screen = screen_active(0);
    int role = screen && screen == PTR(0x20000c28) ? 1 : screen && screen == PTR(0x20000c58) ? 2 : 0;
    int mode = BYTE(0x20000af9) & 3;
    if (!role || mode > 1 || BYTE(0x20000db4) || BYTE(0x20000bdd) || BYTE(0x20000bde) ||
        BYTE(0x20000b86) || BYTE(0x20000b70) || BYTE(0x20000ab7) || (BYTE(0x2000009d)&16) ||
        BYTE(0x1000fda3) || PTR(0x1000fa78) || !PTR(0x20001854) || scroll_y(PTR(0x20001854))!=172) goto cancel;
    int context=(role<<5)|(mode<<4);
    int zone=down ? target(role,x,y) : ((PHASE&8)?2:1);
    if (!zone) goto cancel;
    if (zone==2) context|=8;
    if ((PHASE&~7)!=context) {
        if (phase==FIRST || phase==SECOND) goto cancel;
        phase=IDLE;
    }
    if (phase==WAITING && age>440) phase=IDLE;
    if (phase==IDLE && !down) {PHASE=IDLE;return;}
    int dx=x-ORIGIN_X, dy=y-ORIGIN_Y;
    if (down && (phase==IDLE || phase==WAITING)) {
        phase=phase==WAITING && dx>=-20 && dx<=20 && dy>=-20 && dy<=20 ? SECOND : FIRST;
        ORIGIN_X=x; ORIGIN_Y=y;
    } else if (age>260 || (down && (dx < -8 || dx > 8 || dy < -8 || dy > 8))) goto cancel;
    else if (down) return;
    else if (phase==SECOND) {
        PHASE=IDLE;
        native_toggle();
        if (role==1) refresh_shoe(); else refresh_receiver();
        return;
    } else phase=WAITING;
    PHASE=context|phase;
    TIME=now;
    return;
cancel:
    PHASE=down?IGNORE:IDLE;
}
void home_touch(void *data) {
    int16_t *xy=data;
    gesture(xy[0],xy[1],((uint8_t *)data)[14]);
    previous_touch(data);
}

extern void refresh_link(void), refresh_cards(void *group);
extern int object_valid(void *), has_state(void *, unsigned);
extern int shoot_available(void);

/* The drawer can survive a role change. Its constructor will not run again
 * when this happens, so reconcile stale cards on the normal open path. */
void drawer_open_finish(void) {
    refresh_link();
    void *group = PTR(0x20001058), *grid = PTR(0x20000c88);
    void *preset = PTR(0x200018a8), *shoot = PTR(0x1000ff88);
    if (!group || !grid || !preset || !object_valid(preset) || ((void **)preset)[1] != grid) return;
    int master = BYTE(0x20000be3) == 1;
    int live_shoot = shoot && object_valid(shoot) && ((void **)shoot)[1] == grid;
    if (!!has_state(preset,128) == master || live_shoot != !!shoot_available())
        refresh_cards(group);
}
