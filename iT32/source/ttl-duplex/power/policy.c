#include <stdint.h>
#define U8(a) (*(volatile uint8_t *)(a))
#define U16(a) (*(volatile uint16_t *)(a))
#define U32(a) (*(volatile uint32_t *)(a))
#define STATE ((volatile struct state *)0x1000fa60)
struct state { uint16_t ticks; uint8_t contact, touch_irq, grant, armed, seen, unused, mux, edges, owner, selector; uint32_t idle; };
_Static_assert(sizeof(struct state) <= 24, "reserved CCM tail");
extern int read_touch(unsigned, unsigned, uint8_t *, unsigned);
extern void delay(unsigned);
static unsigned setting(unsigned index) { return U8(0x2000152c + U8(index)); }
static unsigned role(void) { return U8(0x20000828); }
static int camera_mode(void) { return role() == 0 || role() == 3; }
static int private_off(void) { return role() == 0 || role() == 4; }
static void activity(void) { STATE->idle = 0; STATE->ticks = 0; }
static unsigned standby_limit(void) {
    unsigned screen = setting(0x200000d6);
    return (screen == 2 ? 120 : screen == 3 ? 180 : 90) * 50 + 249;
}
// +12 is word aligned. Tick and RTC accounting run with interrupts masked.
static int account_idle(unsigned delta) {
    unsigned selector = setting(0x200000d5);
    if (STATE->selector != selector || U8(0x20000b73) || !selector || selector > 4) {
        STATE->selector = selector;
        STATE->idle = 0;
    }
    if (!selector || selector > 4 || U8(0x20000b73)) return 0;
    unsigned limit = selector * 90000u;
    if (STATE->idle < limit) STATE->idle += delta;
    return STATE->idle >= limit;
}
static unsigned keys(void) {
    return ((~U32(0x40020010) >> 8) & 3) | ((~U32(0x40020810) >> 10) & 4);
}
// 20 ms foreground tick, serialized against local input IRQs by the caller.
int timer(void) {
    unsigned current = role();
    if (STATE->owner != current + 1) {
        activity();
        STATE->contact = 0;
        STATE->owner = current + 1;
    }
    int managed = private_off();
    int held = keys() && U8(0x20000078);
    if (managed) {
        if (held) STATE->idle = 0;
        account_idle(1);
    }
    if (!camera_mode() || setting(0x200000d4) || U8(0x20000b73) || U8(0x200009ec) == 2 || (current == 3 && (U8(0x200000a6) & 128))) {
        STATE->ticks = 0;
        return managed ? 2 : 0;
    }
    unsigned limit = standby_limit();
    if (held) STATE->ticks = 0;
    unsigned t = STATE->ticks;
    if (t < limit) STATE->ticks = ++t;
    if (current == 3 && t >= limit) {
        U8(0x200009ec) = 0;
        U8(0x20000b70) = 1;
    }
    return managed ? 2 : 1;
}
// At the actual consumer, after OEM display service and generic idle resets.
unsigned request_stop(void) {
    if (role() == 0 && !U8(0x20000b73) && U8(0x200009ec) != 2 &&
        !setting(0x200000d4) && STATE->ticks >= standby_limit()) {
        U8(0x200009ec) = 0;
        U8(0x20000b70) = 1;
    }
    return U8(0x20000b70);
}
unsigned consume_off(void) {
    if (private_off() && account_idle(0)) {
        STATE->idle = 0;
        return 1;
    }
    return U8(0x20000ab2);
}
// -1 selects the original master/other-role accounting routine.
int rtc_idle(void) {
    if (!private_off()) return -1;
    if (!U16(0x20000ac0)) return 0;
    U16(0x20000ac0) = 0;
    if (!account_idle(50)) return 0;
    STATE->idle = 0;
    return 1;
}
static int contact(const uint8_t *p) {
    if (!p[2] || p[2] > 2) return 0;
    for (unsigned i=0; i<p[2]; ++i) {
        const uint8_t *q = p + 3 + i*6;
        unsigned event = q[0] >> 6, id = q[2] >> 4;
        unsigned y = (q[0]&15)*256u + q[1], x = (q[2]&15)*256u + q[3];
        if (id < 2 && (event==0 || event==2) && y < 172 && x < 320) return 1;
    }
    return 0;
}
void touch_sample(const uint8_t *p) {
    if (contact(p)) { activity(); STATE->contact=1; }
    else if (STATE->contact && !p[2]) { activity(); STATE->contact=0; }
}
// RTC accounting uses the alarm ISR's marker at AC0. Other IRQs never earn a second.
int wake(void) {
    if (!camera_mode() || U8(0x20000b73)) return 0; // original decision
    #ifdef HOTSHOE_WAKE
    extern int take_camera_wake(void);
    if (take_camera_wake()) {
        activity();
        STATE->contact = STATE->touch_irq = 0;
        STATE->grant = 1;
        return 1;
    }
#endif
    unsigned pressed = keys();
    if (pressed) { delay(10); pressed &= keys(); }
    unsigned touch = STATE->touch_irq;
    STATE->touch_irq=0;
    if (!pressed && touch) {
        uint8_t packet[15] = {0};
        pressed = !read_touch(0, 1, packet, sizeof packet) && contact(packet);
    }
    if (pressed) { activity(); STATE->contact=0; STATE->grant=1; return 1; }
    return U16(0x20000ac0) ? 2 : 3;
}
