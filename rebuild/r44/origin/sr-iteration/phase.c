#include <stdint.h>

#define BYTE(a) (*(volatile uint8_t *)(uintptr_t)(a))
#define HALF(a) (*(volatile uint16_t *)(uintptr_t)(a))
#define LEDGER 0x1000fd10u
enum { ACTIVE = 6, RECORD = 16, PHASE = 22, MUTING = 23, TARGET = 26 };
enum { TTL = 0, MANUAL = 1, OFF = 2 };
extern unsigned checked_a9(int slot, unsigned command, unsigned value, unsigned wire);
extern unsigned fec_index(unsigned raw);
extern void ttl_refresh(void);

static uint16_t live_target(volatile uint8_t *mode, volatile uint8_t *power, int slot) {
    unsigned m = *mode;
    unsigned value = 255;
    if (m == MANUAL) value = *power;
    if (m == TTL && (unsigned)slot <= 4) value = BYTE(0x20000b26u + slot);
    return m | (value << 8);
}

unsigned send_phase(unsigned group, int slot) {
    unsigned i = group - 1;
    volatile uint8_t *mode = group <= 4 ? &BYTE(0x20000afau + slot)
                                        : &BYTE(0x1000ffa0u + 2 * (group - 5));
    volatile uint8_t *power = group <= 4 ? &BYTE(0x1000ff20u + slot) : mode + 1;
    unsigned phase = BYTE(LEDGER + PHASE);
    unsigned muting = BYTE(LEDGER + MUTING);
    unsigned live = BYTE(LEDGER + ACTIVE) && !muting;
    uint16_t target = OFF | (255u << 8);
    if (live) {
        target = live_target(mode, power, slot);
        // Keep both mode/value repeats together when a new edit arrives.
        if (phase != 1 && HALF(LEDGER + TARGET) != target) {
            phase = 1;
            BYTE(LEDGER + PHASE) = phase;
        }
        HALF(LEDGER + TARGET) = target;
    } else if (!muting) {
        const volatile uint8_t *rec = *(const volatile uint8_t *volatile *)(LEDGER + RECORD);
        target = rec[8+i] | ((uint16_t)rec[24+i] << 8);
    }
    unsigned m = target & 255, value = target >> 8;
    if ((phase & 1) || m != TTL) {
        unsigned cmd = phase & 1 ? 0xb1 : 0xbc;
        unsigned data = phase & 1 ? m != TTL : m == MANUAL ? value : 255;
        if (!checked_a9(slot, cmd, data, (i+10) & 15)) return 0;
    } else if (phase == 4 && (unsigned)slot <= 4) {
        // The OEM TTL value stage updates metering mirrors without an A9 BC.
        if (!live) BYTE(0x20000b26u+slot) = value;
        BYTE(0x1000ffc2u+6u*slot) = value;
        BYTE(0x20000e20u+slot) = fec_index(value);
        ttl_refresh();
    }
    if (live && live_target(mode, power, slot) != target) {
        // Service records the quiet interval and increments this to phase 1.
        BYTE(LEDGER + PHASE) = 0;
    } else if (!muting && !live && phase == 4) {
        *mode = m;
        if (m == MANUAL) *power = value;
    }
    return 1;
}
