#include <stdint.h>
#define B(a) (*(volatile uint8_t *)(a))
// Quick.directRx, zeroed by start_edit. This hook runs after the group filter.
#define NEXT B(0x1000f534)
#define HEADER B(0x1000f535)
#define GROUP B(0x1000f536)
#define ACTIVE B(0x1000f537)
// X3/X3 Pro F and O send a complete Direct EV transaction without a native B9.
// Never invert the final energy as if it were the fallback from a speedlite.
unsigned direct_ev(unsigned g, unsigned k, unsigned v) {
    unsigned next = NEXT, h = HEADER;
    NEXT = 0;
    if ((IS_R ? (B(0x1000fc00) & 1) : B(0x1000fa4c) != 1) || B(0x20000828) != 4)
        return 0;
    if (k == 0xb9 || k == 0xc0 || (k == 0xe0 && (v & 0xe0) != 0x40))
        ACTIVE = 0;
    // A previous Direct EV sets brand 1. Legacy code would then accept even
    // an orphan E5, so consume incomplete follow-ups until protocol change.
    if (g != 80 && k == 0xe5 && ACTIVE && (next != k || g != GROUP))
        return 2;
    if (g == 80) {
        if (k == 0xe0 && (v & 0xe0) == 0x40 && (v & 5) != 5) {
            ACTIVE = 1;
            HEADER = v;
            NEXT = 0xe1;
        } else if (next == k && k == 0xe1 && v == (h & 1 ? 0x25 : h & 4 ? 0x2d : 0x3d))
            NEXT = 0xb3;
        else if (next == k && k == 0xb3 && v == (h & 1))
            NEXT = 0xe2;
        return 0;
    }
    if (k != next || k < 0xe2 || k > 0xe5 || g < 10 || g > 14)
        return 0;
    if (k == 0xe2)
        GROUP = g;
    if (g != GROUP)
        return 0;
    if (k != 0xe5) {
        NEXT = k + 1;
        return 0;
    }
    if ((B(0x20000af9) & 3) || B(0x20000b3b) > 16)
        return 2;
    return 1;
}
