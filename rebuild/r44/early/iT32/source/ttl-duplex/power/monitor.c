#include <stdint.h>
#define REG(a) (*(volatile uint32_t *)(a))
#define BYTE(a) (*(volatile uint8_t *)(a))
#define MODE REG(0x40020400)
#define PULL REG(0x4002040c)
#define MUX REG(0x40013814)
#define MASK REG(0x40013c00)
#define RISE REG(0x40013c08)
#define FALL REG(0x40013c0c)
#define PENDING REG(0x40013c14)
#define SELECT (1u<<13) /* OEM software NSS: PC13 low selects SPI2. */
#define DATA (1u<<14)   /* PB14, bidirectional data in slave one-line mode. */
#define FIELD (3u<<28)
#define PORT (15u<<8)
// +0..4 belong to the common standby policy. Cold init clears +5..7 too.
#define ARMED BYTE(0x1000fa65)
#define SEEN BYTE(0x1000fa66)
#define SAVED BYTE(0x1000fa68)
#define EDGES BYTE(0x1000fa69)
static int supported(void) {
    unsigned role = BYTE(0x20000828);
    #ifdef ON_CAMERA_WAKE
    if (role == 0) return !BYTE(0x20000b73);
#endif
    return role == 3 && !BYTE(0x20000b73);
}
void monitor_arm(void) {
    if (ARMED || !supported() || (MASK & DATA)) return;
    unsigned port = (MUX & PORT) >> 8;
    SAVED = (port << 4) | (((PULL & FIELD) >> 28) << 2) | ((MODE & FIELD) >> 28);
    EDGES = !!(RISE & DATA) | (!!(FALL & DATA) << 1);
    MODE &= ~FIELD;
    PULL = (PULL & ~FIELD) | (2u<<28); // bias an undriven line when detached
    MUX = (MUX & ~PORT) | (1u<<8);
    RISE |= DATA;
    FALL |= DATA;
    PENDING = DATA;
    ARMED = 1;
    MASK |= DATA;
    __asm volatile("dsb" ::: "memory");
}
void monitor_disarm(void) {
    if (!ARMED) return;
    MASK &= ~DATA;
    RISE = (RISE & ~DATA) | ((EDGES & 1) ? DATA : 0);
    FALL = (FALL & ~DATA) | ((EDGES & 2) ? DATA : 0);
    MUX = (MUX & ~PORT) | ((unsigned)(SAVED >> 4) << 8);
    MODE = (MODE & ~FIELD) | ((unsigned)(SAVED & 3) << 28);
    PULL = (PULL & ~FIELD) | ((unsigned)((SAVED >> 2) & 3) << 28);
    PENDING = DATA;
    ARMED = SEEN = 0;
}
// Capture at both ends of the shared vector: data may arrive during the OEM
// PC13 debounce. 'selection' belongs only to this IRQ, never to a later visit.
unsigned monitor_irq(unsigned selection) {
    if (!ARMED) return 0;
    unsigned pending = PENDING;
    selection |= pending & SELECT;
    if (pending & DATA) {
        PENDING = DATA;
        if (selection || !(REG(0x40020810) & SELECT)) SEEN = 1;
    }
    return selection;
}
int take_camera_wake(void) { return ARMED && SEEN; }
