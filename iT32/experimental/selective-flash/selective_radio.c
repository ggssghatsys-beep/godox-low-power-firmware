#include "selective_radio.h"

#define MEM8(addr)  (*(volatile uint8_t *)(addr))
#define MEM16(addr) (*(volatile uint16_t *)(addr))

extern uint8_t sr_fec_raw_to_idx(uint8_t fec_raw);
extern int sr_journal_read_latest(uint8_t *payload36_out, uint32_t *status_out, uint32_t *entry_addr_out);
extern int sr_journal_write_snapshot(const uint8_t *payload36, uint32_t *entry_addr_out);
extern int sr_journal_clear_status_bit(uint32_t entry_addr, uint32_t bit_mask);

typedef struct {
    uint8_t  orig_ch;
    uint8_t  orig_id;
    uint8_t  orig_mount;
    uint8_t  reserved;
    uint8_t  mode[16];
    uint8_t  param[16];
} SrJournalPayload;

_Static_assert(sizeof(SrJournalPayload) == 36, "SrJournalPayload must be 36 bytes");

/* Stock iT32 V1.18 verified native addresses:
 * - 0x08022DBC: Addressed A9 normal route (-> 0x08030B48), takes signed native slot.
 * - 0x08022DFC: Addressed A9 fast route.
 * - 0x080230F8: Stock D5 xx trigger (-> 0x08030D40), r0=9 (TEST), r0=0x19 (hotshoe).
 */
typedef void (*stock_a9_tx_fn)(int32_t slot, uint32_t opcode, uint32_t arg);
#define STOCK_A9_TX ((stock_a9_tx_fn)0x08022DBD)

#define A9_OP_MODE  0xB1u
#define A9_OP_POWER 0xBCu

#define MODE_TTL    0u
#define MODE_M      1u
#define MODE_OFF    2u

/* Minimal verified SRAM ledger (16 bytes at 0x1000fd10, below UI FOCUS_STATE at 0x1000fd30). */
typedef struct {
    uint32_t desired_mask;   /* 17-bit canonical mask from UI */
    uint16_t muted_mask;     /* Bit (g-1) = 1 if remote group g (1..16) is currently muted */
    uint16_t cached_excl_mask; /* Foreground-cached excluded mask for O(1) ISR/A9 reads */
    uint8_t  active;         /* Session active */
    uint8_t  closing;        /* Session closing / restore pending */
    uint8_t  cursor;         /* 0..15 round-robin group cursor */
    uint8_t  busy;           /* Re-entrancy guard */
    uint8_t  initialized;    /* Zero-init guard */
    uint8_t  orig_ch;        /* Captured CH (0x20000829) */
    uint8_t  orig_id;        /* Captured ID (0x2000082b) */
    uint8_t  orig_mount;     /* Captured mount (0x200000c9) */
    uint32_t snapshot_addr;  /* Cached flash address of active JOURNAL_REC_SR */
} SelectiveRadioState;

#define SR_STATE ((volatile SelectiveRadioState *)0x1000fd10u)

/* Canon c9=0 is valid; check RF mode=3 and master mode without rejecting c9==0. */
static uint8_t sr_rf_master_valid(void) {
    return (MEM8(0x20000828u) == 3u && MEM8(0x20000be3u) == 1u && (MEM8(0x20000af9u) & 3u) != 2u) ? 1u : 0u;
}

static uint8_t sr_stock_rf_busy(void) {
    return ((MEM8(0x200000a5u) & 128u) != 0u || MEM16(0x1000ff90u) != 0u) ? 1u : 0u;
}

/* Native slot mapping for remote group g in 1..16 (A=1..9=16). Local M=0 is never sent. */
static int32_t sr_native_slot(uint8_t g) {
    return (int32_t)(g - 1u) + (int32_t)MEM8(0x200000c9u) - (((g - 1u) >= 6u) ? 16 : 0);
}

/* Live sender group mode & power pointers (matching link_group_mode_ptr / link_group_power_ptr). */
static volatile uint8_t *sr_group_mode_ptr(uint8_t g) {
    if (g == 0u) return (volatile uint8_t *)0x20000afau;
    if (g <= 4u) return (volatile uint8_t *)(0x20000afau + (g - 1u) + MEM8(0x200000c9u));
    return (volatile uint8_t *)(0x1000ffa0u + 2u * (g - 5u));
}

static volatile uint8_t *sr_group_power_ptr(uint8_t g) {
    if (g == 0u) return (volatile uint8_t *)0x1000ff20u;
    if (g <= 4u) return (volatile uint8_t *)(0x1000ff20u + (g - 1u) + MEM8(0x200000c9u));
    return (volatile uint8_t *)(0x1000ffa0u + 2u * (g - 5u) + 1u);
}

static void sr_refresh_cached_excl(void) {
    if (!SR_STATE->active || SR_STATE->closing) {
        SR_STATE->cached_excl_mask = 0u;
        return;
    }
    uint16_t raw_excl = (uint16_t)((~SR_STATE->desired_mask >> 1u) & 0xFFFFu);
    uint16_t enabled = 0u;
    for (uint8_t idx = 0u; idx < 16u; ++idx) {
        if (*sr_group_mode_ptr((uint8_t)(idx + 1u)) < MODE_OFF) {
            enabled |= (uint16_t)(1u << idx);
        }
    }
    SR_STATE->cached_excl_mask = (uint16_t)(raw_excl & enabled);
}

static void sr_capture_live_payload(SrJournalPayload *out) {
    for (uint32_t i = 0; i < sizeof(*out); ++i) ((uint8_t *)out)[i] = 0u;
    out->orig_ch = MEM8(0x20000829u);
    out->orig_id = MEM8(0x2000082bu);
    out->orig_mount = MEM8(0x200000c9u);
    for (uint8_t g = 1u; g <= 16u; ++g) {
        uint8_t m = *sr_group_mode_ptr(g);
        out->mode[g - 1u] = m;
        if (m == MODE_TTL) {
            int32_t slot = sr_native_slot(g);
            out->param[g - 1u] = (slot >= 0 && slot <= 4) ? MEM8(0x20000b26u + (uint32_t)slot) : 0u;
        } else if (m == MODE_M) {
            out->param[g - 1u] = *sr_group_power_ptr(g);
        } else {
            out->param[g - 1u] = 0xFFu;
        }
    }
}

static void sr_restore_group(uint8_t g, int32_t slot) {
    if (SR_STATE->snapshot_addr == 0u) return;
    const volatile SrJournalPayload *rec = (const volatile SrJournalPayload *)(SR_STATE->snapshot_addr + 4u);
    uint8_t mode = rec->mode[g - 1u];
    uint8_t param = rec->param[g - 1u];
    *sr_group_mode_ptr(g) = mode;
    if (mode == MODE_TTL) {
        if (slot >= 0 && slot <= 4) {
            MEM8(0x20000b26u + (uint32_t)slot) = param;
            MEM8(0x1000ffc0u + 6u * (uint32_t)slot + 2u) = param;
            MEM8(0x20000e20u + (uint32_t)slot) = sr_fec_raw_to_idx(param);
        }
        STOCK_A9_TX(slot, A9_OP_MODE, 0u);
        ((void (*)(void))0x0802a1d5)();
    } else if (mode == MODE_M) {
        *sr_group_power_ptr(g) = param;
        STOCK_A9_TX(slot, A9_OP_MODE, 1u);
        STOCK_A9_TX(slot, A9_OP_POWER, param);
    } else {
        /* MODE_OFF (=2) or unknown: restore as native B1=1 + BC=0xFF, never B1=2 (Multi) */
        STOCK_A9_TX(slot, A9_OP_MODE, 1u);
        STOCK_A9_TX(slot, A9_OP_POWER, 0xFFu);
    }
}

void selective_radio_init(void) {
    volatile uint8_t *p = (volatile uint8_t *)SR_STATE;
    for (uint32_t i = 0; i < sizeof(SelectiveRadioState); ++i) {
        p[i] = 0u;
    }
    SR_STATE->initialized = 1u;
    SrJournalPayload rec;
    uint32_t status = 0u, entry_addr = 0u;
    if (sr_journal_read_latest((uint8_t *)&rec, &status, &entry_addr) && (status & 0x00010000u)) {
        uint16_t pending = (uint16_t)(~status & 0xFFFFu);
        if (pending != 0u) {
            SR_STATE->snapshot_addr = entry_addr;
            SR_STATE->muted_mask = pending;
            SR_STATE->orig_ch = rec.orig_ch;
            SR_STATE->orig_id = rec.orig_id;
            SR_STATE->orig_mount = rec.orig_mount;
            SR_STATE->closing = 1u;
        }
    }
}

uint8_t selective_radio_can_enter(void) {
    if (!SR_STATE->initialized) selective_radio_init();
    if (MEM8(0x200000c9u) != 1u || MEM8(0x20000afau) != 2u) return 0u;
    return (SR_STATE->closing || SR_STATE->muted_mask != 0u) ? 0u : 1u;
}

void selective_radio_set_mask(uint32_t mask_17bit) {
    if (!SR_STATE->initialized) selective_radio_init();
    SR_STATE->desired_mask = mask_17bit & SELECTIVE_RADIO_ALL_MASK;
    sr_refresh_cached_excl();
}

void selective_radio_set_session(uint8_t active, uint8_t closing) {
    if (!SR_STATE->initialized) selective_radio_init();
    if (active && !closing && (SR_STATE->closing || SR_STATE->muted_mask != 0u)) {
        return;
    }
    if (active && !SR_STATE->active) {
        SR_STATE->orig_ch = MEM8(0x20000829u);
        SR_STATE->orig_id = MEM8(0x2000082bu);
        SR_STATE->orig_mount = MEM8(0x200000c9u);
    }
    SR_STATE->active = active ? 1u : 0u;
    SR_STATE->closing = closing ? 1u : 0u;
    if (closing) {
        SR_STATE->cursor = 0u;
    } else if (!active && SR_STATE->muted_mask == 0u) {
        SR_STATE->desired_mask = 0u;
    }
    sr_refresh_cached_excl();
}

uint8_t selective_radio_is_ready(void) {
    if (!SELECTIVE_RADIO_ENABLE) return 1u;
    if (!SR_STATE->initialized) return 0u;
    if (SR_STATE->closing || SR_STATE->busy || sr_stock_rf_busy()) return 0u;
    if (!SR_STATE->active) return (SR_STATE->muted_mask == 0u) ? 1u : 0u;
    if (!sr_rf_master_valid()) return 0u;
    return (SR_STATE->muted_mask == SR_STATE->cached_excl_mask) ? 1u : 0u;
}

uint8_t selective_radio_is_busy(void) {
    if (!SR_STATE->initialized) return 0u;
    return (SR_STATE->busy || SR_STATE->closing || sr_stock_rf_busy() ||
            (SR_STATE->active && SR_STATE->muted_mask != SR_STATE->cached_excl_mask)) ? 1u : 0u;
}

void selective_radio_service_idle(void) {
#if SELECTIVE_RADIO_ENABLE
    if (!SR_STATE->initialized || SR_STATE->busy || sr_stock_rf_busy()) return;
    if (!SR_STATE->active && !SR_STATE->closing && SR_STATE->muted_mask == 0u) return;

    if (!sr_rf_master_valid()) {
        /* Left master mode: preserve closing & muted_mask for ordered restore on re-entry */
        return;
    }

    if (MEM8(0x20000829u) != SR_STATE->orig_ch ||
        MEM8(0x2000082bu) != SR_STATE->orig_id ||
        MEM8(0x200000c9u) != SR_STATE->orig_mount) {
        /* CH/ID/mount changed: preserve closing & muted_mask until original RF context returns */
        return;
    }

    sr_refresh_cached_excl();
    uint16_t want_excl = SR_STATE->cached_excl_mask;
    if (SR_STATE->muted_mask == want_excl) {
        if (SR_STATE->closing) {
            if (SR_STATE->muted_mask == 0u) {
                if (SR_STATE->snapshot_addr != 0u &&
                    sr_journal_clear_status_bit(SR_STATE->snapshot_addr, 0x00010000u) != 0) {
                    return; /* Retry retire on next idle tick */
                }
                SR_STATE->snapshot_addr = 0u;
            }
            SR_STATE->closing = 0u;
            SR_STATE->active = 0u;
        }
        return;
    }

    SR_STATE->busy = 1u;
    uint8_t idx = SR_STATE->cursor;
    uint16_t bit = (uint16_t)(1u << idx);
    uint8_t g = (uint8_t)(idx + 1u);
    int32_t slot = sr_native_slot(g);

    if ((want_excl & bit) && !(SR_STATE->muted_mask & bit)) {
        if (SR_STATE->snapshot_addr == 0u) {
            SrJournalPayload rec;
            uint32_t entry_addr = 0u;
            sr_capture_live_payload(&rec);
            if (sr_journal_write_snapshot((const uint8_t *)&rec, &entry_addr) == 0) {
                SR_STATE->snapshot_addr = entry_addr;
            }
        }
        if (SR_STATE->snapshot_addr != 0u &&
            sr_journal_clear_status_bit(SR_STATE->snapshot_addr, (uint32_t)bit) == 0) {
            STOCK_A9_TX(slot, A9_OP_MODE, 1u);
            STOCK_A9_TX(slot, A9_OP_POWER, 0xFFu);
            SR_STATE->muted_mask |= bit;
        }
    } else if (!(want_excl & bit) && (SR_STATE->muted_mask & bit)) {
        if (SR_STATE->snapshot_addr != 0u) {
            sr_restore_group(g, slot);
            SR_STATE->muted_mask &= (uint16_t)~bit;
        }
    }

    SR_STATE->cursor = (uint8_t)((idx + 1u) & 0x0Fu);
    SR_STATE->busy = 0u;
#endif
}

uint32_t selective_radio_gate_trigger(uint32_t trigger_type) {
#if SELECTIVE_RADIO_ENABLE
    if (trigger_type != 0x09u && trigger_type != 0x19u) {
        return 1u;
    }
    if (!SR_STATE->initialized ||
        (!SR_STATE->active && !SR_STATE->closing && SR_STATE->muted_mask == 0u)) {
        /* Inactive normal D5 09/19 passes straight through, unaffected by busy */
        return 1u;
    }
    if (MEM8(0x20000829u) != SR_STATE->orig_ch || MEM8(0x2000082bu) != SR_STATE->orig_id) {
        /* Cross-channel normal D5 must not be blocked by pending restore on another CH/ID */
        return 1u;
    }
    if (!selective_radio_is_ready()) {
        return 0u;
    }
    if (SR_STATE->active && (SR_STATE->desired_mask & SELECTIVE_RADIO_GROUP_MASK) == 0u) {
        return 0u;
    }
#else
    (void)trigger_type;
#endif
    return 1u;
}

uint32_t selective_radio_gate_local_test(void) {
#if SELECTIVE_RADIO_ENABLE
    if (SR_STATE->initialized && SR_STATE->active && !SR_STATE->closing &&
        MEM8(0x20000828u) == 3u) {
        return 0u;
    }
#endif
    return 1u;
}

uint32_t selective_radio_filter_a9(int32_t slot, uint32_t opcode, uint32_t *arg_io) {
#if SELECTIVE_RADIO_ENABLE
    if (!SR_STATE->initialized || !SR_STATE->active || SR_STATE->closing) return 1u;
    if (MEM8(0x20000829u) != SR_STATE->orig_ch ||
        MEM8(0x2000082bu) != SR_STATE->orig_id ||
        MEM8(0x200000c9u) != SR_STATE->orig_mount) return 1u;
    if (opcode != A9_OP_MODE && opcode != A9_OP_POWER) return 1u;

    int32_t wire = slot - (int32_t)MEM8(0x200000c9u) + 10;
    if ((uint32_t)wire < 16u) {
        uint8_t idx = (uint8_t)(((uint32_t)wire + 6u) & 15u);
        if ((SR_STATE->muted_mask & SR_STATE->cached_excl_mask) & (uint16_t)(1u << idx)) {
            if (arg_io) {
                *arg_io = (opcode == A9_OP_MODE) ? 1u : 0xFFu;
            }
        }
    }
#else
    (void)slot;
    (void)opcode;
    (void)arg_io;
#endif
    return 1u;
}

void selective_radio_on_all_shoot_prep(void) {
    /* Ledger is preserved; exclusions stick via A9 normal/fast filters. */
}
