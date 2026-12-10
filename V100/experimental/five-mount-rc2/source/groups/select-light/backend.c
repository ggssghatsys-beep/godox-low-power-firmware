#include "backend.h"
#include "backend_profile.h"

#define BYTE(address) (*(volatile uint8_t *)(uintptr_t)(address))
#define RF_BUSY (BYTE(0x20000035u) & 0x80)
enum { IDLE, APPLYING, READY, RESTORING };
enum { TTL = 0, MANUAL = 1, OFF = 2 };

static unsigned identity(void) {
    return BYTE(ROLE + 1) | ((unsigned)BYTE(ROLE + 3) << 8);
}
static int sender_gr(void) {
    return BYTE(ROLE) == 3 && (BYTE(CONTROL) & 3) != 2;
}
static uintptr_t mode_slot(unsigned row) {
    return row < 5 ? MODE_A + row : 0x1000ff88u + row - 5;
}

/* Change only the columns we own. Selected rows stay live, including an
 * originally OFF row. Re-selection restores before any new radio traffic. */
static void exclude(struct select_light_session *s, unsigned excluded) {
    unsigned changed = s->excluded ^ excluded;
    for (unsigned row = 0; row < 16; row++) {
        unsigned bit = 1u << row;
        if (!(changed & bit)) continue;
        uintptr_t mode = mode_slot(row);
        if (excluded & bit) {
            s->mode[row] = BYTE(mode);
            BYTE(mode) = OFF;
            if (row < 5 - SHIFT) {
                s->enable[row] = BYTE(mode + ENABLE_OFFSET);
                BYTE(mode + ENABLE_OFFSET) = 0;
            }
        } else {
            BYTE(mode) = s->mode[row];
            if (row < 5 - SHIFT) BYTE(mode + ENABLE_OFFSET) = s->enable[row];
        }
    }
    s->excluded = excluded;
}

static unsigned lock_irq(void) {
    unsigned saved;
    __asm__ volatile("mrs %0, primask\n cpsid i" : "=r"(saved) :: "memory");
    return saved;
}
static void unlock_irq(unsigned saved) {
    __asm__ volatile("msr primask, %0" :: "r"(saved) : "memory");
}

static int context_lost(struct select_light_session *s) {
    unsigned saved = lock_irq();
    exclude(s, 0);
    BYTE(LOCAL_TEST) = s->local_test;
    s->phase = IDLE;
    unlock_irq(saved);
    return SELECT_LIGHT_CONTEXT;
}

/* Mirror RC1's Gr wire protocol. Each call to A9_BODY has passed the same
 * bit-7 gate as the stock sender. In particular, never count a silent return
 * from the gated public A9 entry as an accepted frame. RC1 observers and FIFO
 * still run. Delays use the same units as native Gr sync. */
static int sync_groups(struct select_light_session *s) {
    for (;;) {
        if (!sender_gr() || identity() != s->identity) return context_lost(s);
        if (RF_BUSY) return SELECT_LIGHT_RETRY;
        if (s->cursor == 32) break;
        unsigned row = s->cursor / 2;
        unsigned mode = BYTE(mode_slot(row));
        int ttl = row < 5 - SHIFT && mode == TTL;
        unsigned power_step = s->cursor & 1;
        uintptr_t power = row < 5 ? MODE_A + 12 + row : 0x1000ff98u + row - 5;
        unsigned value = power_step ? (mode == MANUAL ? BYTE(power) : 255u) : !ttl;
        int wire = (row + 10) & 15;
        ((void (*)(int, unsigned, unsigned))A9_BODY)(wire - 10 + SHIFT,
                                                     power_step ? 0xbc : 0xb1, value);
        s->cursor += ttl && !power_step ? 2 : 1;
        ((void (*)(unsigned))DELAY)(500);
    }
    if (s->phase == RESTORING) {
        BYTE(LOCAL_TEST) = s->local_test;
        s->phase = IDLE;
    } else {
        s->phase = READY;
    }
    return SELECT_LIGHT_OK;
}

int select_light_enter(struct select_light_session *s, unsigned mask) {
    if (!s || mask > 0xffffu) return SELECT_LIGHT_INVALID;
    if (!sender_gr() || (s->phase && identity() != s->identity))
        return s->phase ? context_lost(s) : SELECT_LIGHT_CONTEXT;
    unsigned excluded = 0xffffu ^ mask;
    if (s->phase == READY && s->excluded == excluded)
        return RF_BUSY ? SELECT_LIGHT_RETRY : SELECT_LIGHT_OK;
    if (s->phase != APPLYING || s->excluded != excluded) {
        unsigned saved = lock_irq();
        if (s->phase == IDLE) {
            /* Initialize R3 F/numbered slots before taking our first copy. */
            ((void (*)(void))0x080bd35bu)();
            s->identity = identity();
            s->local_test = BYTE(LOCAL_TEST);
            BYTE(LOCAL_TEST) = 1;   /* OEM physical TEST skips its local flash tail */
        }
        s->phase = APPLYING;
        exclude(s, excluded);
        s->cursor = 0;
        unlock_irq(saved);
    }
    return sync_groups(s);
}

int select_light_exit(struct select_light_session *s) {
    if (!s) return SELECT_LIGHT_INVALID;
    if (s->phase == IDLE) return SELECT_LIGHT_OK;
    if (s->phase != RESTORING) {
        unsigned saved = lock_irq();
        s->phase = RESTORING;
        exclude(s, 0);
        s->cursor = 0;
        unlock_irq(saved);
    }
    return sync_groups(s);
}

int select_light_ready(const struct select_light_session *s) {
    return s && s->phase == READY && sender_gr() && identity() == s->identity && !RF_BUSY;
}
