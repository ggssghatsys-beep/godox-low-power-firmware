#include "cfg.h"
#include "vfont.h"
#include <stddef.h>
#include <stdint.h>
#include "../flash_math.h"
#include "vabi.h"

enum { ROW_STEP = 86, HALF_ROW = ROW_STEP / 2, LIST_TOP = 42, LIST_END = 296,
       LAST_PIXEL = LIST_END - LIST_TOP - 1, FOOTER_TOP = 302 };
static int in_list(int y) { return y >= LIST_TOP && y < LIST_END; }
#define U(a) (*(volatile uint8_t *)(uintptr_t)(a))
#define WORD(a) (*(volatile uint32_t *)(uintptr_t)(a))
#define LEGACY 0x1000fe38u
#define S ((Panel *)PANEL_BASE)
#define SCRATCH_LIMIT 0x1000fe14u
#define LINK_SCRATCH_BASE 0x1000fc7cu
#define SCRATCH_END ((uint8_t *)SCRATCH_LIMIT)
_Static_assert(SC_SIZE * SC_SIZE % 4 == 0 && SC_GLYPH_BYTES <= SCRATCH_LIMIT - LINK_SCRATCH_BASE,
               "caption must fit the smaller Link scratch buffer");
_Static_assert(sizeof sc_idx / sizeof *sc_idx == SC_COUNT, "caption offsets");
_Static_assert(SC_TIAO == SC_LIAN + 1 && SC_HUI == SC_FAN + 1 && SC_SHU == SC_CI + 1,
               "two-character captions require adjacent glyphs");
#define LINK 3
#define SELECT 4
#define PAIR 1
enum { WAIT_RELEASE = 5, LINK_EDGE = 9, LINK_TAP_LIMIT = 18 };

typedef struct {
    uint8_t p, n, h, z;
} Pulse;
typedef struct {
    Pulse row[16];
    uint16_t saved_test, live, dirty, channel;
    uint8_t sel, top, field, page, saved_m, started, active, lock, offset, drag, key, head, down,
        mode, rev, owner;
    int16_t x, y;
    union { unsigned tick, saved_selection; };
    uint16_t *lcd;
    union {
        uint8_t flags;
        struct {
            uint8_t menu : 1, clip : 1, zoom_owned : 1, shortcut : 1, gr_shortcut : 1,
                lamp_touch : 1, gr_zoom : 1, return_sync : 1;
        };
    };
    uint8_t group_shoot : 1, menu_exit : 1, restore_step : 1, saved_step : 1, zoom_pending : 1,
        badge_focus : 1;
    uint16_t owned;
    unsigned selected;
} Panel;
_Static_assert(sizeof(Panel) == 108 && offsetof(Panel, drag) == PANEL_DRAG &&
               offsetof(Panel, owner) == PANEL_OWNER && offsetof(Panel, down) == 84 &&
               offsetof(Panel, flags) == 100 && offsetof(Panel, selected) == 104,
               "CCM reserve");
extern void multi_fire_orig(void);
void multi_fire_guard(void) {
    if (U(POWER) == 255)
        return;
    multi_fire_orig();
}
extern void strobe_start_orig(void);
void multi_test_strobe(void) {
    if (U(POWER) == 255)
        return;
    strobe_start_orig();
    if (U(COUNT) > 1)
        U(STROBE_KEEP) = 1;
}
extern void lv_label_set_text_fmt_native(unsigned, const char *, ...);
extern void lv_obj_set_style_text_color_native(unsigned, unsigned, unsigned);
void v100_multi_dec(unsigned lbl, unsigned raw) {
    if (raw >= 20 && raw <= 59) {
        unsigned trim = (100 - raw) % 10;
        if (trim) {
            lv_label_set_text_fmt_native(lbl, "+0.%d", trim);
            lv_obj_set_style_text_color_native(lbl, 0xffff, 0);
        }
    }
}
extern void tx_native(int, unsigned, unsigned), delay(unsigned), legacy_poll(unsigned),
    invalid(unsigned);
extern unsigned legacy_gate(void), get_mask(void), set_mask(unsigned), now(void);
extern const uint8_t *bitmap(void *, unsigned);
#define clamp bound
static __attribute__((noinline)) int abs1(int n) { return n < 0 ? -n : n; }
static __attribute__((noinline)) int multi(void) { return U(ROLE) == 3 && (U(CTRL) & 3) == 2; }
static __attribute__((noinline)) unsigned ident(void) { return U(ROLE + 1) | (U(ROLE + 3) << 8); }
extern unsigned child(unsigned, int);
static __attribute__((noinline)) int grid(void) {
    unsigned g = WORD(SCREEN + 0x8c);
    if (U(ROLE) != 3 || U(SCREEN + 7) != 5 || U(SCREEN + 2) || !g || (U(g + 28) & 1))
        return 0;
    if (WORD(SCREEN + 0x64) && child(WORD(SCREEN + 0x64), -1) != g)
        return 0;
    unsigned tile = child(g, 11);
    return tile && WORD(tile + 20) == (169u | 128u << 16) && WORD(tile + 24) == (310u | 231u << 16);
}
int menu_tile_ok(int idx) { return (U(CTRL) & 3) != 2 || idx != 5; }
static __attribute__((noinline)) int master(void) { return U(ROLE) == 3 && U(SCREEN + 7) == 1 && WORD(SCREEN + 0x68); }
static __attribute__((noinline)) int drawer_y(void) {
    // The drawer's notification byte can stay latched after an upward swipe.
    unsigned obj = child(WORD(SCREEN + 0x68), -1), attr = obj ? WORD(obj + 8) : 0;
    return attr ? *(volatile int16_t *)(attr + 18) : 0;
}
static __attribute__((noinline)) int closed(void) { return drawer_y() == -360; }
static __attribute__((noinline)) int visible(void) { return master() && multi() && closed(); }
extern void navigate(int, int), event_send(unsigned, int, unsigned),
    scroll_by(unsigned, int, int, int), move_children_by(unsigned, int, int, int);
// Gr owns the scroll position and inertia. A..9 retain the sixteen radio bits.
#define LOCAL 16
#define THIRD U(0x2000005a)
static __attribute__((noinline)) int row_id(int index) { return index < SHIFT ? LOCAL : index - SHIFT; }
static __attribute__((noinline)) int ordinal(int i) { return i == LOCAL ? 0 : i + SHIFT; }
static __attribute__((noinline)) int enabled(int i) { return i == LOCAL ? U(POWER) != 255 : (S->live >> i) & 1; }
static __attribute__((noinline)) unsigned max_count(unsigned, unsigned);
static __attribute__((noinline)) Pulse get_row(int i) {
    if (i != LOCAL)
        return S->row[i];
    unsigned p = clamp(U(POWER), 20, 100), h = clamp(U(HZ), 1, 100);
    return (Pulse){p, clamp(U(COUNT), 1, max_count(p, h)), h, 0};
}
#define MM_VALUE(mm) mm
static const uint8_t focal[] = {0, FOCAL_VALUES(MM_VALUE)};
#undef MM_VALUE
_Static_assert(sizeof focal == ZOOM_MAX + 1, "zoom ABI");
static unsigned max_count(unsigned p, unsigned hz) { return times_limit(LIMIT, p, hz); }
static __attribute__((noinline)) void back(void);
#define LINK_ROWS 17
#define E ((LinkEdits *)((uint8_t *)S + sizeof(Panel)))
#define EDIT_FIELD S->field
#define MEMBERS S->selected
#define ELIGIBLE ((unsigned)S->live | ((SHIFT && enabled(LOCAL)) << LOCAL))
#define ZOOM_MASK 65535u
#define HAS_ZOOM(i) ((i) != LOCAL)
#define THIRDS THIRD
#define CAP 100
#define BOUND clamp
#define LIMIT_N max_count
#define decimal write_decimal
static __attribute__((noinline)) int shoot_all(void) { return WORD(0x1000ffe4u) == 0x41534f4eu; }
static void track_channel(void) {
    int group = shoot_all();
    if (group != S->group_shoot || S->channel != ident()) {
        S->channel = ident();
        S->owned = 0;
        if (group) S->dirty = 0;
        S->group_shoot = group;
        S->active = 0;
    }
}
static void mark_group(unsigned bit) {
    track_channel();
    if (S->group_shoot) S->owned |= bit;
    S->dirty |= bit;
}
static __attribute__((noinline)) void write_row(int i, int p, int n, int h, int z) {
    if (i == LOCAL) {
        U(POWER) = p;
        U(COUNT) = n;
        U(HZ) = h;
        return;
    }
    Pulse *r = S->row + i;
    if (r->p == p && r->n == n && r->h == h && r->z == z)
        return;
    *r = (Pulse){p, n, h, z};
    mark_group(1u << i);
    S->rev++;
}
#define store_row(i, a) write_row(i, (a).power, (a).count, (a).hz, (a).zoom)
#define read_row(i)                                                                                \
    ({                                                                                             \
        Pulse q0 = get_row(i);                                                                     \
        (LinkRow){q0.p, q0.n, q0.h, q0.z};                                                         \
    })
#include "../edit.h"
_Static_assert(sizeof(Panel) + sizeof(LinkEdits) <= 0xbc, "link snapshot");
// Main sliders and the link editor are mutually exclusive. Link entry resets the snapshot.
typedef struct {
    int16_t fine, native_x, last_sy, clip_top;
    uint8_t ring_init, zoom_row;
    uint16_t pad;
    uint32_t key_tick; // SET is independent of the slider time and signed remainder.
} Travel;
_Static_assert(sizeof(Travel) == 16, "travel size");
#define TRAVEL ((Travel *)((uint8_t *)S + sizeof(Panel)))
#define FLUSH_TICK (*(volatile uint16_t *)(uintptr_t)FLUSH_TICK_ADDR)
#define MAIN_SCRATCH_BASE (PANEL_BASE + sizeof(Panel) + sizeof(Travel))
_Static_assert(MAIN_SCRATCH_BASE + 420 <= SCRATCH_LIMIT &&
               PANEL_BASE + 0xbc <= LINK_SCRATCH_BASE, "scratch split");
static void init(void);
static void route_test(unsigned old, int acquire) {
    unsigned m = S->selected;
    track_channel();
    if (shoot_all()) {
        // Only a user choice or edit acquires a remote group. Revoke a
        // previously selected receiver even when its last write drained.
        if (acquire) S->owned |= m;
        S->dirty |= S->owned & (m | ((old ? old : ~0u) ^ (m ? m : ~0u)));
    } else
        S->dirty = 65535;
    S->rev++;
    U(LOCAL_TEST) = m && !(m & (1u << LOCAL)) ? 1 : S->saved_test;
}
static void begin_page(int page) {
    init();
    S->saved_test = U(LOCAL_TEST);
    S->saved_step = THIRD;
    S->restore_step = 1;
    S->saved_selection = S->selected;
    S->selected = 0;
    S->page = page;
    S->menu = 1;
    S->owner = S->down = S->key = 0;
    S->field = 1;
}
// Independent Select keeps the native constructor, All toggle, focus,
// highlight loop, timer and teardown. Replace only its Gr transactions.
extern unsigned gr_pick_mask(void);
extern int gr_pick_apply(unsigned, unsigned), gr_pick_restore(unsigned);
#define MULTI_TAG 0x324c554du
unsigned pick_mask(void) {
    if (!multi()) return gr_pick_mask();
    init();
    return ELIGIBLE;
}
int pick_apply(unsigned ctx, unsigned mask) {
    if (!multi()) return WORD(ctx) == MULTI_TAG ? -2 : gr_pick_apply(ctx, mask);
    if (WORD(ctx) != MULTI_TAG) {
        WORD(ctx) = MULTI_TAG;
        begin_page(SELECT);
        // The native tile remembers the last Gr mask across opens.
        WORD(ctx + 4) = WORD(WORD(ctx + 56) + 16);
        WORD(ctx + 28) = mask = 0;
    }
    unsigned old = S->selected;
    S->selected = mask & ELIGIBLE;
    if (old != S->selected) route_test(old, 1);
    return 0;
}
int pick_restore(unsigned ctx) {
    if (WORD(ctx) != MULTI_TAG) return gr_pick_restore(ctx);
    // During a delete callback the tile may already be gone.
    if (WORD(ctx + 52)) WORD(WORD(ctx + 56) + 16) = WORD(ctx + 4);
    if (S->page == SELECT) back();
    return 0;
}

// The persistent native Link context holds the page, group and focus
// handles. Only the transaction prefix belongs to the Gr editor.
#define LINK_CTX WORD(0x1000fe84u)
#define LINK_OBJ(ctx) WORD((ctx) + 0x50)
#define LINK_MASK(ctx) WORD((ctx) + 0x58)
#define LINK_PANE(ctx) U((ctx) + 0x5c)
#define LINK_SCOPE(ctx) U((ctx) + 0x5d)
extern int gr_link_operation(unsigned, int, unsigned, int);
extern void gr_link_event(unsigned), lv_label_set_text_native(unsigned, const char *);
int link_operation(unsigned ctx, int op, unsigned arg, int step) {
    if (!ctx || !multi()) {
        if (ctx && op && WORD(ctx) == MULTI_TAG) return -2;
        return gr_link_operation(ctx, op, arg, step);
    }
    if (!op && S->page != LINK) {
        begin_page(LINK);
        zero_edits();
        for (int i = 0; i < LINK_ROWS; i++) E->base[i] = read_row(i);
        WORD(ctx) = MULTI_TAG;
        WORD(ctx + 4) = 3 | (ident() << 8);
        WORD(ctx + 8) = ELIGIBLE;
        WORD(ctx + 20) = LINK_MASK(ctx) = 0;
    }
    if (S->page != LINK || WORD(ctx) != MULTI_TAG) return -2;
    if (op == 1) offset_edit(step < 0 ? -1 : 1);
    if (op == 2) commit_scope();
    if (op == 3) undo_edits();
    return 0;
}
static void link_readout(unsigned ctx) {
    char buf[12];
    lv_label_set_text_native(child(LINK_OBJ(ctx), 7), enabled_field() ? edit_text(buf) : "--");
}
void link_event(unsigned event) {
    unsigned code = U(event + 8);
    gr_link_event(event);
    if (S->page != LINK || (code != 4 && code != 8 && code != 33)) return;
    unsigned ctx = LINK_CTX;
    if (!ctx || !LINK_OBJ(ctx)) {
        back();
        return;
    }
    if (code == 33) return; // Outgoing pane deleted while the next one is being built.
    if (LINK_PANE(ctx) == 1) {
        E->pane = PICK;
        unsigned old = S->selected;
        if (old != LINK_MASK(ctx)) {
            select_members(LINK_MASK(ctx));
            route_test(old, 1);
        }
    } else if (LINK_PANE(ctx) == 2) {
        int entering = E->pane == PICK;
        E->pane = VALUE;
        E->scope = LINK_SCOPE(ctx);
        if (entering && !S->selected && E->scope)
            event_send(child(LINK_OBJ(ctx), 2), 4, 0);
        else link_readout(ctx);
    }
}
static const char *link_field_label(int f) {
    static const char *const names[] = {"Power", "Times", "Hz", "Zoom"};
    return names[clamp(f - 1, 0, 3)];
}
unsigned local_step(unsigned dimmer, unsigned raw) {
    if (raw == 255)
        return dimmer ? 255 : 100;
    return clamp((int)raw + (dimmer ? 1 : -1), 20, 100);
}
void zero_pulses(void) {
    U(0x1000fe14u) = 0;
    FLUSH_TICK = 0;
    for (unsigned i = 0; i < sizeof(Panel) + sizeof(Travel); i++)
        U(PANEL_BASE + i) = 0;
}
static __attribute__((noinline)) void init(void) {
    if (S->started)
        return;
    S->live = get_mask();
    S->sel = row_id(0);
    unsigned p = clamp(U(POWER), 20, 100), h = clamp(U(HZ), 1, 100),
             n = clamp(U(COUNT), 1, max_count(p, h));
    for (int i = 0; i < 16; i++) {
        Pulse *r = S->row + i;
        r->p = p;
        r->n = n;
        r->h = h;
        r->z = 0;
    }
    S->started = 1;
}
static __attribute__((noinline)) void arm(void) {
    track_channel();
    if (!shoot_all()) {
        S->dirty = 65535;
        S->mode = 1;
    } else
        S->mode = 0;
    S->channel = ident();
    S->active = 1;
    // Input polling can abandon Multi before the OEM return sync runs.
    S->return_sync = 1;
}
static __attribute__((noinline)) void restore_row(void) {
    if (S->down > 1) {
        unsigned row = child(WORD(GR_LIST), S->down - 2);
        if (row)
            U(row + 28) |= 2;
        S->down = 1;
    }
}
static __attribute__((noinline)) void abandon(void) {
    if (!S->active && !S->owned && !S->page && !S->field && !S->menu && !S->down && !S->key && !TRAVEL->ring_init)
        return;
    restore_row();
    back();
    S->page = S->field = S->down = S->key = S->active = S->menu = 0;
    S->owned = 0;
    if (TRAVEL->ring_init) {
        unsigned l = WORD(GR_LIST);
        if (l && WORD(l + 4) == WORD(SCREEN + 0x68) && WORD(l + 8)) {
            int sy = *(volatile int16_t *)(WORD(l + 8) + 18);
            if (sy) {
                scroll_by(l, 0, -sy, 0);
                invalid(l);
            }
            TRAVEL->ring_init = 0;
        }
    }
    unsigned p = WORD(GROUP - 12);
    if (p)
        *(volatile uint32_t *)(p + 0x20) = *(volatile uint32_t *)(p + 0x24) = *(volatile uint32_t *)(p + 0x30) = 0;
    TRAVEL->clip_top = 0;
}
/* Suppress OEM shared power/count/rate and group zoom only during sender Multi.
   Our native adapter enters the original A9 writer at the busy test. */
void filter_old(int slot, unsigned cmd, unsigned val) {
    if (multi() && (cmd == 0xb1 || cmd == 0xb2 || (cmd >= 0xbd && cmd <= 0xbf)))
        return;
    tx_native(slot, cmd, val);
}
static __attribute__((noinline)) int eligible(void) { return multi() && ident() == S->channel && !(U(0x20000035) & 128); }
static __attribute__((noinline)) void drain(int budget) {
    if (S->lock)
        return;
    init();
    track_channel();
    if (!S->active || S->channel != ident() || U(LEGACY + 6) != 1)
        arm();
    int head = clamp(U(HEAD) & 15, 1, ZOOM_MAX);
    if (S->head != head) {
        S->head = head;
        if (!shoot_all())
            for (int i = 0; i < 16; i++)
                if (!zoom_index(S->row[i].z))
                    S->dirty |= S->live & 1u << i;
    }
    if (shoot_all()) {
        S->mode = 0;
        S->dirty &= S->owned;
    }
    S->lock = 1;
    if (S->mode && eligible()) {
        if (shoot_all())
            S->mode = 0;
        else {
            tx_native(80, 0xb1, 2);
            delay(500);
            if (eligible() && U(LEGACY + 6) == 1 && (U(LEGACY + 7) & 1))
                S->mode = 0;
        }
    }
    while (budget-- > 0 && !S->mode && S->dirty && eligible()) {
        int i = __builtin_ctz(S->dirty), bit = 1 << i, slot = ((i + 10) & 15) - 10 + SHIFT;
        Pulse q = S->row[i];
        int live = S->live & bit & (S->selected ? S->selected : ~0u);
        unsigned rev = S->rev;
        unsigned char val[] = {live ? q.p : 255, q.n, q.h, focal[zoom_index(q.z) ? q.z : head]};
        tx_native(slot, 0xb1, 2);
        delay(500);
        for (int j = 0; j < (live ? 4 : 1); j++) {
            if (!eligible())
                goto done;
            tx_native(slot, j == 3 ? 0xb2 : 0xbd + j, val[j]);
            delay(500);
        }
        if (eligible() && S->rev == rev && U(LEGACY + 10 + ((i + 10) & 15)) == val[0])
            S->dirty &= ~bit;
        else
            break;
    }
done:
    S->lock = 0;
}
void service(unsigned full) {
    if (!multi()) {
        abandon();
        legacy_poll(full);
        return;
    }
    if (full)
        arm();
    drain(full ? 16 : 1);
}
// A full native sync also broadcasts both D5 settings. Keep the normal
// Gr and single-shooter paths, including the original role check.
extern void native_full_sync(void);
void full_sync(void) {
    if (U(ROLE) != 3) return;
    if (multi() && shoot_all()) {
        service(1);
        return;
    }
    if (!multi() && S->return_sync) {
        S->return_sync = 0;
        if (shoot_all()) {
            abandon();
            return;
        }
    }
    native_full_sync();
}
unsigned gate(void) {
    if (!multi()) {
        abandon();
        return legacy_gate();
    }
    unsigned id = ident();
    drain(16);
    return eligible() && id == ident() && !S->lock && !S->mode && !S->dirty;
}
extern unsigned native_anim_get(unsigned obj, unsigned callback);
extern void native_scroll_y(unsigned, int, int), native_anim_del(unsigned, unsigned);
static int in_zoom(void);
// The timer has cleared its pending flag. Keep native snapping for Gr and Zoom.
void snap_y(unsigned l, int y, int anim) {
    if (!multi() || in_zoom())
        native_scroll_y(l, y, anim);
}
// LCSR holds -scroll.y. Bypass the finite scroll_to_y clamp at the ring seam.
void restore_y(unsigned l, int y, int anim) {
    unsigned attr = WORD(l + 8);
    if (multi() || !attr || WORD(attr + 4) != 16 + SHIFT) {
        native_scroll_y(l, y, anim);
        return;
    }
    int span = (16 + SHIFT) * ROW_STEP;
    y %= span;
    if (y < 0)
        y += span;
    native_anim_del(l, SCROLL_Y_CB); // Focus can animate even when the delta is zero.
    scroll_by(l, 0, -y - *(volatile int16_t *)(attr + 18), 0);
}
// Zero-heap circular roller matching iT32's placeRows() geometry.
static __attribute__((noinline)) void gr_place_rows(unsigned l, int wrap) {
    unsigned attr = l ? WORD(l + 8) : 0;
    if (!attr)
        return;
    int n = 16 + SHIFT, span = n * ROW_STEP;
    if (WORD(attr + 4) != (unsigned)n)
        return;
    int pos = *(volatile int16_t *)(attr + 18);
    unsigned *rows = (unsigned *)WORD(attr);
    if (!rows)
        return;
    if (abs1(pos) > 4 * span) {
        // LVGL animates absolute Y. Rebase start/current/end together with
        // scroll.y by whole turns, leaving timing, focus and visible rows intact.
        int shift = pos / span * span;
        unsigned anim = native_anim_get(l, SCROLL_Y_CB);
        if (anim) {
            WORD(anim + 32) -= shift;
            WORD(anim + 36) -= shift;
            WORD(anim + 40) -= shift;
        }
        pos -= shift;
        *(volatile int16_t *)(attr + 18) = pos;
    }
    for (int i = 0; i < n; i++) {
        unsigned row = rows[i];
        if (!row)
            continue;
        int off = pos + i * ROW_STEP;
        if (wrap) {
            off = (off + ROW_STEP - 1) % span;
            off += (off < 0 ? span : 0) - (ROW_STEP - 1);
        }
        int target_y1 = LIST_TOP + off;
        volatile int16_t *y1_p = (volatile int16_t *)(row + 22);
        volatile int16_t *y2_p = (volatile int16_t *)(row + 26);
        int dy = target_y1 - *y1_p;
        if (!dy)
            continue;
        *y1_p += dy;
        *y2_p += dy;
        move_children_by(row, 0, dy, 0);
    }
}
static void rebase_scroll(unsigned l, int dy) {
    unsigned anim = native_anim_get(l, SCROLL_Y_CB);
    if (anim) {
        WORD(anim + 32) += dy;
        WORD(anim + 36) += dy;
        WORD(anim + 40) += dy;
    }
    scroll_by(l, 0, dy, 0);
}
static __attribute__((noinline)) void sync_ring(int recenter) {
    unsigned l = WORD(GR_LIST);
    if (!l || WORD(l + 4) != WORD(SCREEN + 0x68) || !WORD(l + 8))
        return;
    if (S->page == LINK || WORD(WORD(l + 8) + 4) != 16 + SHIFT)
        return;
    int n = 16 + SHIFT, span = n * ROW_STEP, mid = -((n - 3) / 2) * ROW_STEP;
    volatile int16_t *sy_p = (volatile int16_t *)(WORD(l + 8) + 18);
    // Rebase both the hidden native rows and any throw by whole turns.
    if (TRAVEL->ring_init != 1 || abs1(*sy_p) > 4 * span)
        gr_place_rows(l, 0);
    int sy = *sy_p;
    if (TRAVEL->ring_init != 1) {
        rebase_scroll(l, mid - sy);
        TRAVEL->last_sy = *sy_p;
        TRAVEL->ring_init = 1;
        return;
    }
    int delta = TRAVEL->last_sy - sy;
    if (delta) {
        int pos = ((int)S->top * ROW_STEP + S->offset + delta) % span;
        if (pos < 0)
            pos += span;
        S->top = pos / ROW_STEP;
        S->offset = pos % ROW_STEP;
        TRAVEL->last_sy = sy;
    }
    // Only recenter near the actual outer edge (within 0.5 row) so LVGL scroll-throw
    // keeps full silky momentum across the ring instead of snapping mid-flick.
    if (recenter && (sy > -HALF_ROW || sy < -(n - 4) * ROW_STEP + HALF_ROW)) {
        rebase_scroll(l, mid - sy);
        TRAVEL->last_sy = *sy_p;
    }
}
static __attribute__((noinline)) void choose(int i) {
    int n = 16 + SHIFT;
    i = (i % n + n) % n;
    S->sel = row_id(i);
    int dist = (i - (int)S->top + n) % n;
    if (dist == n - 1 || (dist == 0 && S->offset)) {
        S->top = i;
        S->offset = 0;
    } else if (dist >= 3) {
        S->top = (i - 2 + n) % n;
        S->offset = 0;
    }
    unsigned l = WORD(GR_LIST);
    if (TRAVEL->ring_init == 1 && l && WORD(l + 8))
        TRAVEL->last_sy = *(volatile int16_t *)(WORD(l + 8) + 18);
}
static __attribute__((noinline)) void toggle(void) {
    if (S->sel == LOCAL) {
        if (enabled(LOCAL)) {
            S->saved_m = U(POWER);
            U(POWER) = 255;
        } else
            U(POWER) = clamp(S->saved_m, 20, 100);
        return;
    }
    mark_group(1u << S->sel);
    S->live ^= 1u << S->sel;
    set_mask(S->live);
    S->rev++;
}
static __attribute__((noinline)) void change(int d) {
    if (!S->field) {
        choose(ordinal(S->sel) + d);
        return;
    }
    int i = S->sel;
    if (enabled(i)) {
        Pulse next = get_row(i), *r = &next;
        if (S->field == 1) {
            r->p = step_power(r->p, d, 100, THIRD);
        } else if (S->field == 2)
            r->n = clamp(r->n + d, 1, 100);
        else if (S->field == 3)
            r->h = clamp(r->h + d, 1, 100);
        else
            r->z = clamp(r->z + d, 0, ZOOM_MAX);
        r->n = clamp(r->n, 1, max_count(r->p, r->h));
        write_row(i, r->p, r->n, r->h, r->z);
    }
}
static void back(void) {
    if (S->page == LINK || S->page == SELECT) {
        if (S->page == LINK) {
            undo_edits();
            unsigned ctx = LINK_CTX;
            if (ctx && WORD(ctx) == MULTI_TAG) WORD(ctx) = LINK_MASK(ctx) = 0;
        }
        unsigned old = S->selected;
        S->selected = S->saved_selection;
        if (old != S->selected) route_test(old, 0);
        U(LOCAL_TEST) = S->saved_test;
        S->menu_exit = S->owner = S->down = S->key = 0;
        TRAVEL->ring_init = TRAVEL->clip_top = 0;
    }
    S->page = S->field = 0;
}
static __attribute__((noinline)) void confirm(void) {
    if (S->page || S->field)
        back();
    else
        toggle();
}
static __attribute__((noinline)) void long_key(void) {
    if (S->page == PAIR)
        S->field = 5 - S->field;
    else if (!S->page && enabled(S->sel)) {
        if (S->field == 1) {
            S->page = PAIR;
            S->field = 2;
        } else
            S->field = 1;
    }
}
/* Keep the native Gr zoom widget tree and its event dispatch. Never claim a
 * release from another screen, or enter a list during a transition. */
extern void switch_zoom(unsigned, unsigned), focus_row(unsigned);
extern int gr_set(unsigned, unsigned), gr_get(unsigned);
static __attribute__((noinline)) int in_zoom(void) {
    unsigned root = WORD(SCREEN + 0x68);
    return U(SCREEN + 7) == 1 && root && (WORD(root + 16) & 0xfe000000u) == 0x5a000000u;
}
// LVGL owns position, inertia and z-order. Substitute only complete Multi
// children, retaining the native Gr badge masks and Zoom control.
static void paint_multi(uint16_t *p, int buttons);
static int full_frame(const int16_t *a) { return !a[0] && !a[1] && a[2] == 479 && a[3] == 359; }
extern unsigned native_display(void);
static void local_power(int, int, int);
// Both local scenes keep the original labels alive under a full-screen Zoom
// sibling. Only the closed drawer may sit above the main controls here.
static __attribute__((noinline)) unsigned local_root(void) {
    unsigned mode = U(SCREEN + 7), rx = mode == 2;
    if ((mode != 0 && !rx) || U(ROLE) != 4 * rx || (U(CTRL) & 3) != 2 ||
        U(SETTINGS) || U(LOCKED) || U(SCREEN + 2))
        return 0;
    unsigned root = WORD(SCREEN + (rx ? 0x6c : 0x40));
    if (!root || WORD(native_display() + 16) != root || (U(root + 28) & 1))
        return 0;
    unsigned top = child(root, -1), attr = top ? WORD(top + 8) : 0;
    if (!attr || WORD(attr + 4) != 3 || *(volatile int16_t *)(attr + 18) != -360)
        return 0;
    unsigned label = child(root, 16 + rx);
    return label && !(U(label + 28) & 1) ? root : 0;
}
// Replace just the four sibling labels (denominator, slash, numerator,
// decimal) in native paint order. Buttons, slider and overlays draw normally.
static __attribute__((noinline)) int power_label(void *ctx, unsigned obj) {
    unsigned root = local_root();
    if (!root || WORD(obj + 4) != root || !full_frame(((const int16_t **)ctx)[1]) ||
        !full_frame(((const int16_t **)ctx)[2]))
        return 0;
    int rx = U(SCREEN + 7) == 2;
    unsigned idx = rx ? U(SLOT) : 0;
    int v = idx <= 6 ? U(POWER + idx) : 255;
    if (v < 20 || v > 100)
        return 0;
    for (int i = 0; i < 4; i++) {
        if (child(root, 16 + rx + i) != obj)
            continue;
        if (!i) {
            S->lcd = *(uint16_t **)ctx;
            S->clip = 0;
            TRAVEL->clip_top = 0;
            local_power(rx ? 271 : 240, 82, v);
        }
        return 1;
    }
    return 0;
}
static __attribute__((noinline)) int multi_surface(unsigned root) {
    if (!master() || !multi() || in_zoom() || S->page > PAIR ||
        WORD(native_display() + 16) != root || WORD(root + 20) || (U(root + 28) & 1))
        return 0;
    unsigned list = WORD(GR_LIST), buttons = child(root, 17);
    return list && child(root, 13) == list && buttons &&
           !((U(list + 28) | U(buttons + 28)) & 1) && drawer_y() < 0;
}
extern void native_child_draw(void *, unsigned);
void multi_child_draw(void *ctx, unsigned obj) {
    unsigned root = WORD(SCREEN + 0x68);
    if (obj && U(ROLE) != 3 && WORD(obj + 4) == WORD(SCREEN + (U(SCREEN + 7) == 2 ? 0x6c : 0x40)) &&
        power_label(ctx, obj))
        return;
    if (obj && root && WORD(obj + 4) == root) {
        if (obj == WORD(GR_LIST) && !multi() && S->page != LINK) {
            if (TRAVEL->ring_init) {
                int sy = WORD(obj + 8) ? *(volatile int16_t *)(WORD(obj + 8) + 18) : 0;
                if (sy)
                    scroll_by(obj, 0, -sy, 0);
                TRAVEL->ring_init = 0;
            }
            if (in_zoom()) {
                S->gr_zoom = 1;
                gr_place_rows(obj, 0);
                unsigned attr = WORD(obj + 8);
                if (attr && WORD(attr + 4) == 16 + SHIFT) {
                    int sy = *(volatile int16_t *)(attr + 18);
                    int dy = clamp(sy, -(13 + SHIFT) * ROW_STEP, 0) - sy;
                    if (dy)
                        scroll_by(obj, 0, dy, 0);
                }
            } else if (master() && drawer_y() < 0 && WORD(obj + 8)) {
                // Native Zoom uses a finite list and can move the focus to
                // either end. Restore the Gr ring before drawing any badge.
                if (S->gr_zoom) {
                    S->gr_zoom = 0;
                    restore_y(obj, -TRAVEL->last_sy, 0);
                }
                gr_place_rows(obj, 1);
                TRAVEL->last_sy = *(volatile int16_t *)(WORD(obj + 8) + 18);
            }
        }
        // Replace each child synchronously in LVGL paint order. A partial
        // context or an outgoing/moved tree always uses the native renderer.
        // Zoom (16), the drawer and the lock layer retain native z-order.
        if (multi() && S->started && (obj == WORD(GR_LIST) || obj == child(root, 17)) &&
            multi_surface(root) && *(uint16_t **)ctx && full_frame(((const int16_t **)ctx)[1]) &&
            full_frame(((const int16_t **)ctx)[2])) {
            paint_multi(*(uint16_t **)ctx, obj != WORD(GR_LIST));
            return;
        }
    }
    native_child_draw(ctx, obj);
}
int zoom_read(unsigned group) {
    if (!multi() || !S->started || group >= 16)
        return gr_get(group);
    return zoom_index(S->row[group].z);
}
int zoom_write(unsigned group, unsigned z) {
    if (!multi())
        return gr_set(group, z);
    if (group >= 16 || (z > ZOOM_MAX && z != 255))
        return -1;
    init();
    if (z == 255)
        z = 0;
    if (S->row[group].z == z)
        return 0;
    S->row[group].z = z;
    mark_group(1u << group);
    S->rev++;
    return 1;
}
/* The OEM Gr list and the Multi controls share a parent. Only switch the
 * two content panes. The bottom controls are still provided by the master. */
static __attribute__((noinline)) int show_zoom(unsigned root, unsigned list, int enable) {
    unsigned body = child(root, 15);
    if (!body || child(root, 13) != list || WORD(body + 20) != (32u << 16) ||
        WORD(body + 24) != (479u | 303u << 16))
        return 0;
    U(list + 28) = (U(list + 28) & 254) | !enable;
    U(body + 28) = (U(body + 28) & 254) | enable;
    return 1;
}
// LVGL's group focus is a pointer to a list node containing the object.
// Remember the last real row before a footer/drawer button takes focus.
static void zoom_focus(unsigned list) {
    unsigned g = WORD(GROUP), node = g ? WORD(g + 12) : 0;
    unsigned obj = node ? WORD(node) : 0;
    if (obj && WORD(obj + 4) == list)
        for (int i = 0; i < 16 + SHIFT; i++)
            if (child(list, i) == obj) {
                TRAVEL->zoom_row = i;
                break;
            }
}
static __attribute__((noinline)) void leave_zoom(void) {
    unsigned root = WORD(SCREEN + 0x68), list = WORD(GR_LIST);
    int capture = S->zoom_owned && S->owner != 4;
    S->zoom_pending = 0;
    S->zoom_owned = S->owner = S->down = S->key = 0;
    if (!master() || U(SCREEN + 2) || !list || WORD(list + 4) != root || !show_zoom(root, list, 1))
        return;

    // A hardware cancel can arrive between a row edit and the next touch.
    if (capture)
        zoom_focus(list);
    if (in_zoom())
        switch_zoom(root, 0);
    // The native drawer rebuilds its focus group on close. Restore the
    // ordinal then, without retaining a pointer to a discarded list node.
    if (!closed())
        S->zoom_pending = 1;
    else if (TRAVEL->zoom_row < 16 + SHIFT) {
        unsigned row = child(list, TRAVEL->zoom_row);
        if (multi()) {
            init();
            choose(TRAVEL->zoom_row);
        }
        if (row)
            focus_row(row);
    }
    native_anim_del(list, SCROLL_Y_CB);
    TRAVEL->ring_init = 0;
    invalid(root);
}
extern int zoom_hook2(unsigned, int, unsigned);
extern int lv_event_orig(unsigned, int, unsigned);
int zoom_event_gate(unsigned obj, int code, unsigned param) {
    if (master() && in_zoom() && !closed()) {
        unsigned before = U(CTRL) & 3;
        int res = lv_event_orig(obj, code, param);
        if (code == 4 && (U(CTRL) & 3) != before)
            leave_zoom();
        return res;
    }
    int result = zoom_hook2(obj, code, param);
    if (S->zoom_owned && !in_zoom())
        leave_zoom();
    return result;
}
static __attribute__((noinline)) void enter_zoom(void) {
    unsigned root = WORD(SCREEN + 0x68), list = WORD(GR_LIST);
    if (!visible() || !root || WORD(root + 16) || !list || WORD(list + 4) != root)
        return;
    unsigned spec = WORD(list + 8), events = spec ? WORD(spec + 12) : 0;
    if (!events || WORD(events) != GR_PAINT || !show_zoom(root, list, 1))
        return;
    S->field = S->page = S->key = 0;
    S->zoom_owned = 1;
    int selected = ordinal(S->sel);
    TRAVEL->zoom_row = selected;
    native_anim_del(list, SCROLL_Y_CB);
    gr_place_rows(list, 0);
    switch_zoom(root, 1);
    TRAVEL->ring_init = 0;
    int ztop = clamp(selected > 2 ? selected - 2 : 0, 0, 13 + SHIFT);
    scroll_by(list, 0, -ROW_STEP * ztop - *(volatile int16_t *)(spec + 18), 0);
    unsigned row = child(list, selected);
    if (row)
        focus_row(row);
    scroll_by(list, 0, -ROW_STEP * ztop - *(volatile int16_t *)(spec + 18), 0);
    invalid(root);
}
static __attribute__((noinline)) int hit_row(int y) {
    int n = 16 + SHIFT;
    int raw = ((int)S->top * ROW_STEP + S->offset + clamp(y - LIST_TOP, 0, LAST_PIXEL)) / ROW_STEP;
    return row_id(raw % n);
}
static void tap(int x, int y) {
    if (S->page == PAIR && y >= FOOTER_TOP) {
        back();
        return;
    }
    if (y < LIST_TOP) {
        if (!S->page && x >= 267 && x < 392) {
            navigate(5, 1);
            S->shortcut = 1;
        }
        else if (!S->page && x >= 58 && x < 178)
            THIRD ^= 1;
        return;
    }
    if (y >= FOOTER_TOP) {
        if (x < 160)
            enter_zoom();
        else if (x < 266 || x >= 374)
            change(x < 266 ? -1 : 1);
        else
            confirm();
        return;
    }
    if (S->page == PAIR) {
        S->field = 2 + (x >= 240);
        if (y < 129 || y >= 215)
            change(y < 129 ? -1 : 1);
        return;
    }
    if (!in_list(y)) return; // black separator before footer
    int i = hit_row(y);
    choose(ordinal(i));
    S->field = 0;
    S->badge_focus = x < 48;
    if (x < 48 || (x >= 100 && x < 315)) {
        toggle();
        return;
    }
    if (x >= 48 && enabled(i)) {
        if (x < 372) {
            S->field = 1;
            if (x < 100 || x >= 315)
                change(x < 100 ? -1 : 1);
        } else {
            S->page = PAIR;
            S->field = 2 + (x >= 426);
        }
    }
}
/* The touch timer is independent of LCD refresh. Accumulate relative travel
 * below one detent, drop the remainder at reversal, and never accelerate SET. */
static __attribute__((noinline)) int accelerated_dx(int dx, int gain, int limit) {
    int fine = TRAVEL->fine;
    if ((dx < 0) != (fine < 0)) fine = 0;
    TRAVEL->fine = gain == 1 ? clamp(fine + dx, -limit, limit) : 0;
    return gain * dx + (gain - 1) * fine;
}
static void slide_power(int x) {
    int dx = x - S->x;
    if (!dx)
        return;
    unsigned t = now(), dt = (uint16_t)(t - S->tick);
    int rem = (int16_t)(S->tick >> 16);
    if ((dx < 0) != (rem < 0))
        rem = 0;
    int span = THIRD ? 14 : 9, dist = abs1(dx);
    int gain = dt && dt <= 100 && dist * 2 >= (int)dt ? (dist >= (int)dt ? 5 : 3) : 1;
    int v = accelerated_dx(dx, gain, 64) + rem;
    int edge = dx < 0 ? x - 46 : 368 - x;
    if (gain > 1 && edge <= 32)
        v = (dx < 0 ? -100 : 100) * span;
    S->tick = (uint16_t)t | ((unsigned)(v % span) << 16);
    S->x = x;
    if (v / span)
        change(v / span);
}
static void touch(int x, int y, int down) {
    if (!S->down) {
        if (!down)
            return;
        S->down = 1;
        S->badge_focus = 0;
        S->drag = 0;
        S->x = x;
        S->y = y;
        S->tick = (uint16_t)now();
        if (!S->page)
            TRAVEL->fine = 0;
        return;
    }
    int dx = x - S->x, dy = S->y - y;
    if (!S->drag && (S->page || in_list(S->y))) {
        if (S->page == PAIR) {
            if (S->x < 32 || S->x >= 448) {
                if (abs1(dx) > 32)
                    S->drag = 4;
            } else if (S->y >= LIST_TOP && S->y < FOOTER_TOP && abs1(dy) >= 12) {
                S->drag = 3;
                S->field = 2 + (S->x >= 240);
            }
        } else if (abs1(dy) >= 6 && abs1(dy) > abs1(dx)) {
            S->drag = 1;
            S->field = 0;
        } else if (S->x >= 372 && dx <= -14 && -dx >= 2 * abs1(dy))
            S->drag = 5;
        else if (S->x < 44 && dx >= 14 && dx >= 2 * abs1(dy))
            S->drag = 6;
        else if (S->x >= 48 && S->x < 372 && abs1(dx) >= 6 && abs1(dx) >= abs1(dy)) {
            int i = hit_row(S->y);
            if (enabled(i)) {
                choose(ordinal(i));
                S->field = 1;
                S->drag = 2;
            }
        }
    }
    if (S->drag == 1) {
        S->y = y;
    } else if (S->drag == 2 && !S->page)
        slide_power(x);
    else if (S->drag == 2 || S->drag == 3) {
        int v = S->drag == 2 ? dx / 12 : dy / 12;
        if (v) {
            change(v);
            S->x = x;
            S->y = y;
        }
    }
    if (!down) {
        if (S->drag == 5 && dx <= -28 && -dx >= 2 * abs1(dy))
            enter_zoom();
        else if (S->drag == 6 && dx >= 28 && dx >= 2 * abs1(dy))
            navigate(5, 1);
        if (S->page == PAIR && S->drag == 4 && abs1(dx) > 2 * abs1(dy) &&
            ((S->x >= 448 && dx < -48) || (S->x < 32 && dx > 48))) back();
        if (!S->drag && abs1(dx) < 18 && abs1(dy) < 20 &&
            (S->page || !in_list(S->y) || in_list(y)))
            tap(S->x, S->y);
        S->down = 0;
    }
}
typedef struct {
    int16_t x, y;
    uint32_t key, button;
    int16_t diff;
    uint8_t down, more;
} Data;
extern unsigned old_read(unsigned, Data *);
// A rebuilt list starts with a fresh native scroll origin. LINK owns this memory.
static void check_list(void) {
    if (S->restore_step && !U(SCREEN + 2) && U(SCREEN + 7) != 5) {
        if (multi() && master()) {
            THIRD = S->saved_step;
            TRAVEL->ring_init = 2; // Rebase a rebuilt native list before the next draw.
        }
        S->restore_step = 0;
    }
    if (multi() || U(SCREEN + 7) != 1) S->gr_zoom = 0;
    if (S->page == LINK || S->page == SELECT) {
        if (!multi() || U(SCREEN + 7) != 5 || U(SCREEN + 2)) {
            back();
            S->menu_exit = S->menu = 0;
        }
    } else if (multi() && (U(SCREEN + 7) != 1 || U(SCREEN + 2)))
        TRAVEL->ring_init = 0;
}
// Track only commands from the native Multi lamp panel. A quick return can
// otherwise leave both the switch and level packets queued for the next page.
static int lamp_open(void) {
    if (!multi() || U(SCREEN + 7) != 5)
        return 0;
    unsigned parent = WORD(SCREEN + 0x64), a = parent ? WORD(parent + 8) : 0;
    if (!a || WORD(a + 4) != 2 || !WORD(a))
        return 0;
    unsigned root = WORD(WORD(a) + 4), attr = root ? WORD(root + 8) : 0;
    return attr && WORD(attr + 4) == 32;
}
extern void lamp_refresh(void);
void lamp_check(void) {
    lamp_refresh(); // Original role/channel reset, still under native PRIMASK.
    if (S->lamp_touch && !lamp_open()) {
        WORD(0x1000fff8) = 0; // Pending groups and level-only groups, not levels.
        U(0x1000ffff) = 0;
        S->lamp_touch = 0;
    }
}
static unsigned link_children(unsigned g) {
    unsigned attr = g ? WORD(g + 8) : 0;
    return attr ? WORD(attr + 4) : 0;
}
// Gr owns all ordinary button presses and edge gestures. The native value
// pane has no field selector or relative drag for Multi parameters.
static void link_input(unsigned device, Data *d) {
    unsigned ctx = LINK_CTX, page = ctx ? LINK_OBJ(ctx) : 0;
    if (!page || LINK_PANE(ctx) != 2) {
        if (device == WORD(GROUP - 12) && !d->down) S->owner = 0;
        return;
    }
    if (device == WORD(GROUP - 8) && E->pane == VALUE && d->diff) {
        offset_edit(clamp(d->diff, -100, 100));
        d->diff = 0;
        link_readout(ctx);
    }
    if (device != WORD(GROUP - 12)) return;
    if (!S->owner && d->down) {
        S->x = d->x;
        S->y = d->y;
        S->drag = 0;
        int label = d->y < 80 && d->x >= 100 && d->x < 325;
        int value = d->y >= 155 && d->y < 252 && d->x < 325;
        S->owner = E->pane == PARAM || label || value ? 3 : 2;
    }
    if (S->owner == 3) {
        int dx = d->x - S->x, dy = d->y - S->y;
        // PARAM and VALUE share the native tap threshold. Once either axis
        // reaches it, preserve cancellation through the release sample.
        if (abs1(dx) >= LINK_TAP_LIMIT || abs1(dy) >= LINK_TAP_LIMIT)
            S->drag = 1;
        if (E->pane == VALUE && S->y >= 155 && abs1(dx) >= 12 && abs1(dx) > abs1(dy)) {
            S->drag = 1;
            offset_edit(dx / 12);
            S->x = d->x;
            link_readout(ctx);
        }
        if (!d->down && !S->drag && abs1(dx) < LINK_TAP_LIMIT && abs1(dy) < LINK_TAP_LIMIT) {
            if (E->pane == PARAM) {
                S->field = 1 + (S->x >= 240) + 2 * (S->y >= 180);
                E->pane = VALUE;
                link_readout(ctx);
            } else E->pane = PARAM;
            invalid(page);
        }
        if (!d->down) S->owner = 0;
        d->down = 0;
    } else if (!d->down) S->owner = 0;
}
static __attribute__((noinline)) void exit_selection(unsigned g, int link, int shortcut) {
    if (link && link_children(g) == 8) {
        event_send(child(g, 0), 4, 0);
        g = child(WORD(SCREEN + 0x64), -1);
    }
    if (link_children(g) == 20) {
        if (shortcut) S->gr_shortcut = 1;
        event_send(child(g, link ? 17 : 19), 4, 0);
    }
}
static void close_selection(void) {
    exit_selection(child(WORD(SCREEN + 0x64), -1), S->page == LINK, 0);
    back();
}
void selection_depart(unsigned next) {
    if (next != 5 && U(SCREEN + 7) == 5 && !U(SCREEN + 1) &&
        (S->page == LINK || S->page == SELECT)) {
        close_selection();
        S->menu = S->gr_shortcut = 0;
    }
}
// The key scanner can run outside LVGL. Defer native return events to the
// next input poll, including the two-step VALUE -> PICK -> menu sequence.
extern void gr_menu_key(void);
void menu_key(void) {
    if (multi() && (S->page == LINK || S->page == SELECT)) S->menu_exit = 1;
    else gr_menu_key();
}
unsigned read_input(unsigned device, Data *d) {
    unsigned result = old_read(device, d);
    check_list();
    if (device == WORD(GROUP - 12) && S->owner == WAIT_RELEASE) {
        if (!d->down) S->owner = 0;
        d->down = 0;
        return result;
    }
    if ((S->menu_exit || U(LOCKED)) && (S->page == LINK || S->page == SELECT)) {
        S->menu_exit = 0;
        close_selection();
        if (U(SCREEN + 7) == 5 && !U(SCREEN + 2)) {
            S->menu = S->gr_shortcut = 0;
            navigate(1, 0);
        }
    }
    if (U(LOCKED)) {
        S->shortcut = 0;
        restore_row();
        if (device == WORD(GROUP - 12)) {
            if (d->down) {
                S->owner = WAIT_RELEASE;
                d->down = 0;
            } else
                S->owner = 0;
        }
        S->down = S->key = 0;
        return result; // Preserve the native SET long press.
    }
    if (S->zoom_pending && (!master() || U(SCREEN + 2) || closed()))
        leave_zoom();
    if (d->down && !S->owner && device == WORD(GROUP - 12) && master() && in_zoom() && closed())
        zoom_focus(WORD(GR_LIST));
    if ((d->down || d->diff) && lamp_open())
        S->lamp_touch = 1;
    if (!multi() && !S->page && device == WORD(GROUP - 12) && !U(SCREEN + 2)) {
        // Keep the native slider as the writer. Accumulate motion from the
        // first sample, including slow travel when a swipe accelerates.
        int local = local_root() != 0;
        if (S->owner == LOCAL_SLIDER && !local)
            S->owner = 0;
        if (S->owner == LOCAL_SLIDER) {
            int dx = d->x - S->x, dy = d->y - S->y, dt = now() - S->tick;
            if (!d->down) {
                d->x = TRAVEL->native_x;
                S->owner = 0;
            } else if (abs1(dy) > abs1(dx) && abs1(dy) >= 6)
                S->owner = 2;
            else if (dx) {
                int gain = dt > 0 && abs1(dx) * 2 >= dt ? 2 : 1;
                S->tick = now();
                S->x = d->x;
                S->y = d->y;
                int target = TRAVEL->native_x + accelerated_dx(dx, gain, 60);
                // Limit virtual travel to the bar so reversing never has to cross a dead zone.
                TRAVEL->native_x = clamp(target, 112, 406);
                d->x = TRAVEL->native_x;
            } else
                d->x = TRAVEL->native_x;
            return result;
        }
        if (!S->owner && d->down && d->x >= 120 && d->x < 402 && d->y >= LIST_TOP &&
            (local && d->y < 125)) {
            S->owner = LOCAL_SLIDER;
            S->tick = now();
            S->x = d->x;
            S->y = d->y;
            TRAVEL->native_x = d->x;
            TRAVEL->fine = 0;
            return result;
        }
    }
    // Native Gr LINK interprets a left swipe as PICK -> VALUE. Reserve
    // the right edge and dispatch the native buttons on release so the
    // original close path also clears the selected groups and restores Gr.
    if (device == WORD(GROUP - 12) && !U(SCREEN + 2) && U(SCREEN + 7) == 5 &&
        U(ROLE) == 3 && (!multi() || (S->page == LINK && (S->owner == LINK_EDGE || d->x >= 448))) && !grid()) {
        unsigned root = WORD(SCREEN + 0x64), g = root ? child(root, -1) : 0;
        unsigned n = link_children(g);
        if (!S->owner && d->down) {
            // A menu entry has no shortcut flag. Identify the native LINK
            // layout before taking a gesture from any other menu page.
            unsigned tile = (n == 8 || n == 20) && d->x >= 448 ? child(g, 0) : 0;
            S->owner = tile && WORD(tile + 20) == (20u | 20u << 16) &&
                               WORD(tile + 24) == (89u | (n == 8 ? 73u : 85u) << 16) ? LINK_EDGE : 2;
            if (S->owner == LINK_EDGE) S->drag = 0;
            S->x = d->x;
            S->y = d->y;
        }
        if (S->owner == LINK_EDGE) {
            int dx = S->x - d->x, dy = abs1(S->y - d->y);
            if (abs1(dx) >= LINK_TAP_LIMIT || dy >= LINK_TAP_LIMIT) S->drag = 1;
            if (!d->down) {
                S->owner = 0;
                if (dx > 48 && dx > 2 * dy) {
                    exit_selection(g, 1, 1);
                } else if (!S->drag && multi() && S->page == LINK && E->pane == PARAM && S->x < 465) {
                    // Replay the captured contact through the same PARAM hit
                    // test as an interior tap. Never click a covered VALUE tile.
                    S->owner = 3;
                    link_input(device, d);
                } else if (!S->drag && (n == 8 || n == 20) && S->x < 465) {
                    for (unsigned i = 0; i < n; ++i) {
                        unsigned o = child(g, i);
                        int16_t *a = (int16_t *)(o + 20);
                        if (o && !(U(o + 28) & 1) && S->x >= a[0] && S->x <= a[2] &&
                            S->y >= a[1] && S->y <= a[3]) {
                            event_send(o, 4, 0);
                            break;
                        }
                    }
                }
            }
            d->down = 0;
            return result;
        }
    }
    if (S->shortcut && !U(SCREEN + 2)) {
        S->shortcut = 0;
        if (grid() && !U(LOCKED)) {
            event_send(child(WORD(SCREEN + 0x8c), 11), 4, 0);
            S->gr_shortcut = 1;
        }
    }
    if (!U(SCREEN + 2) && grid()) {
        if (S->gr_shortcut || S->menu) {
            back();
            S->menu = S->gr_shortcut = 0;
            navigate(1, 0);
            check_list();
            return result;
        }
    } else if (U(SCREEN + 7) != 5)
        S->menu = S->gr_shortcut = 0;
    if (multi() && U(SCREEN + 7) == 5 && !U(SCREEN + 2)) {
        if (S->page == LINK) link_input(device, d);
        else S->owner = 0;
        return result;
    }
    if (master() && !multi() && !in_zoom() && closed() && !U(SCREEN + 2) &&
        device == WORD(GROUP - 12)) {
        if (d->down && !S->owner) {
            if (d->y >= 14 && d->y < LIST_TOP && d->x >= 58 && d->x < 392 &&
                (d->x < 178 || d->x >= 267)) {
                S->owner = d->x < 178 ? 6 : 7;
                S->x = d->x;
                S->y = d->y;
            } else {
                S->owner = 2;
                S->x = d->x;
                S->y = d->y;
            }
        }
        // Disabled rows consume the right-edge gesture. Let native handlers
        // run first and only complete a missed horizontal swipe on release.
        if (S->owner == 2 && S->x >= 450 && in_list(S->y)) {
            int dx = S->x - d->x, dy = abs1(d->y - S->y);
            if (dy >= 24 && dy >= dx)
                S->x = 0;
            else if (!d->down && dx > 40 && 2 * dx > 3 * dy)
                switch_zoom(WORD(SCREEN + 0x68), 1);
        }
        if (S->owner >= 6) {
            int dy = abs1(d->y - S->y), dx = abs1(d->x - S->x);
            // Release to native drawer immediately on pull-down or swipe.
            if (dy >= 8 || dx >= 16) {
                S->owner = 2;
            } else {
                if (!d->down && d->y < LIST_TOP &&
                    (S->owner == 6 ? d->x >= 58 && d->x < 178 : d->x >= 267 && d->x < 392)) {
                    if (S->owner == 6) {
                        THIRD ^= 1;
                        invalid(WORD(SCREEN + 0x68));
                    } else {
                        navigate(5, 1);
                        S->shortcut = 1;
                    }
                }
                S->owner = d->down ? S->owner : 0;
                d->down = 0;
                return result;
            }
        }
    }
    if (multi() && S->owner >= 6)
        S->owner = 0;
    if (multi() && in_zoom()) {
        restore_row();
        S->down = S->key = 0;
        if (!closed() || U(SCREEN + 2)) {
            if (device == WORD(GROUP - 12))
                S->owner = 0;
            return result;
        }
        if (device == WORD(GROUP - 12)) {
            if (!S->owner && d->down) {
                S->owner = d->x < 40 && in_list(d->y) ? 3 : 2;
                S->x = d->x;
                S->y = d->y;
            }
            // Pass taps, +/- and the entire footer to the native Zoom handler.
            if (S->owner == 3) {
                int dx = d->x - S->x, dy = abs1(d->y - S->y);
                if (dy >= 18 && dy >= dx)
                    S->owner = 2;
                else if (dx > 28 && dx * 2 > dy * 3)
                    S->owner = 4;
            }
            if (S->owner == 4) {
                // End the native contact before its left-edge menu can open.
                // Keep the focus captured before the finger crossed other rows.
                if (!d->down)
                    leave_zoom();
                d->down = 0;
            } else if (!d->down)
                S->owner = 0;
        }
        return result;
    }
    if (S->zoom_owned)
        leave_zoom();
    if (!visible() || U(SCREEN + 2)) {
        restore_row();
        if ((device == WORD(GROUP - 12) && !d->down) || multi())
            S->owner = 0;
        S->down = S->key = 0;
        if (!multi()) {
            abandon();
            unsigned l = WORD(GR_LIST);
            if (master() && !in_zoom() && closed() && l && WORD(l + 4) == WORD(SCREEN + 0x68))
                gr_place_rows(l, 1);
        }
        else if (U(SCREEN + 7) != 1) {
            back();
            TRAVEL->ring_init = 0;
        }
        return result;
    }
    init();

    int dirty = 0;
    if (device == WORD(GROUP - 8)) {
        int page = S->page, field = S->field;
        dirty = d->diff || d->down != !!S->key;
        if (dirty) S->badge_focus = 0;
        if (d->diff)
            change(clamp(d->diff, -100, 100));
        if (d->down) {
            if (!S->key) {
                S->key = 1;
                TRAVEL->key_tick = now();
            } else if (S->key == 1 && now() - TRAVEL->key_tick >= 500) {
                long_key();
                S->key = 2;
                dirty = 1;
            }
        } else {
            if (S->key == 1) {
                if (now() - TRAVEL->key_tick >= 500)
                    long_key();
                else
                    confirm();
            }
            S->key = 0;
        }
        // SET can change the meaning of a held contact in either direction.
        if (S->down && (page != S->page || field != S->field)) {
            restore_row();
            S->down = S->drag = 0;
            S->owner = WAIT_RELEASE;
        }
        d->diff = d->down = 0;
    } else if (device == WORD(GROUP - 12)) {
        if (!S->owner && d->down)
            S->owner = ((d->y < 10 && (!S->page || (d->x >= 32 && d->x < 448))) ||
                        (!S->page && d->x < 13 && d->y < FOOTER_TOP)) ? 2 : 1;
        if (S->owner == 1) {
            int x = clamp(d->x, 0, 479), y = clamp(d->y, 0, 359);
            // Restore the row immediately after LVGL chose the scroll parent.
            restore_row();
            int first = !S->down;
            int body = !S->page && (S->drag == 1 && !first ||
                                    in_list(first ? y : S->y));
            if (!S->page)
                sync_ring(body && d->down && first);

            int prev_drag = S->drag, prev_field = S->field, prev_page = S->page, prev_sel = S->sel;
            Pulse before = get_row(S->sel);
            touch(x, y, d->down);
            Pulse after = get_row(S->sel);
            dirty = !d->down || (S->drag == 4 && !prev_drag) || prev_page != S->page || prev_field != S->field ||
                    prev_sel != S->sel || (first && (y < LIST_TOP || y >= FOOTER_TOP)) ||
                    before.p != after.p || before.n != after.n || before.h != after.h || before.z != after.z;
            if (body && d->down && (first || !S->drag || S->drag == 1)) {
                unsigned list = WORD(GR_LIST);
                // x=34 is inside the badge column (<46) and >=32 so it never arms
                // the parent left-edge swipe-to-menu detector at 0x808458a.
                d->x = 34;
                if (first) {
                    U(list + 28) &= ~32u;
                    int sy = WORD(list + 8) ? *(volatile int16_t *)(WORD(list + 8) + 18) : 0;
                    int phys = clamp((-sy + y - LIST_TOP) / ROW_STEP, 0, 15 + SHIFT);
                    unsigned row = child(list, phys);
                    if (row && (U(row + 28) & 2)) {
                        U(row + 28) &= ~2;
                        S->down = 2 + phys;
                    }
                }
                if (!S->drag)
                    d->y = S->y;
            } else {
                if (body)
                    d->x = 34;
                d->down = 0;
            }
            if (!S->down)
                S->owner = 0;
        } else if (!d->down)
            S->owner = 0;
    }
    if (dirty)
        invalid(WORD(SCREEN + 0x68));
    return result;
}
/* The original 32 px face still uses its own Unicode lookup and metrics.
 * Outside Multi Link, LinkEdits is idle so unpack can use the remaining space (>= 420 B max 32 px glyph). */
static __attribute__((noinline)) const uint8_t *unpack(const uint8_t *p) {
    if (!p)
        return 0;
    uint8_t *base = S->page == LINK ? (uint8_t *)LINK_SCRATCH_BASE : (uint8_t *)MAIN_SCRATCH_BASE;
    uint8_t *d = base;
    while (*p) {
        unsigned k = *p++, n = k < 128 ? k : k - 125;
        if (n > (unsigned)(SCRATCH_END - d))
            return 0;
        if (k < 128)
            while (n--)
                *d++ = *p++;
        else {
            int gap = *p++;
            if (!gap || gap > d - base)
                return 0;
            while (n--) {
                *d = *(d - gap);
                d++;
            }
        }
    }
    return base;
}
const uint8_t *decode(void *face, unsigned cp) { return unpack(bitmap(face, cp)); }
extern void set_text_font(unsigned, unsigned, unsigned), center_obj(unsigned);
void settings_back_lbl(unsigned lbl) {
    set_text_font(lbl, BACK_FONT, 0);
    center_obj(lbl);
}
extern void native_set_size(unsigned, int, int), native_clear_flag(unsigned, unsigned);
void proto_row_size(unsigned obj, int w, int h) {
    native_set_size(obj, w, h);
    native_clear_flag(obj, 0x10u); // Clear LV_OBJ_FLAG_SCROLLABLE so row scrolls with parent menu.
}
#define WHITE 0xffff
#define GREY 0xce59
#define DIM 0x7bef
#define ORANGE 0xfd00
#define FILL 0x2945
#define TILE 0x528a
#define CARD FILL
#define BORDER 0x39e8
static __attribute__((noinline)) void rect(int x, int y, int w, int h, unsigned c) {
    int ct = S->page == LINK ? 0 : TRAVEL->clip_top;
    if (S->clip || ct) {
        int lo = S->clip ? (ct > LIST_TOP ? ct : LIST_TOP) : ct, hi = S->clip ? LIST_END : 360;
        int end = clamp(y + h, lo, hi);
        y = clamp(y, lo, hi);
        h = end - y;
    }
    if (x < 0 || y < 0 || x + w > 480 || y + h > 360 || w <= 0 || h <= 0)
        return;
    uint16_t *d = S->lcd + 480 * y + x;
    unsigned value = c | (c << 16);
    for (; h; h--, d += 480) {
        int i = 0;
        if (x & 1)
            d[i++] = c;
        for (; i + 8 <= w; i += 8) {
            uint32_t *t = (void *)(d + i);
            t[0] = t[1] = t[2] = t[3] = value;
        }
        for (; i < w; i++)
            d[i] = c;
    }
}
static void edge(int x, int y, int w, int h, unsigned c) {
    rect(x, y, w, 2, c);
    rect(x, y + h - 2, w, 2, c);
    rect(x, y, 2, h, c);
    rect(x + w - 2, y, 2, h, c);
}
static __attribute__((noinline)) void rrect(int x, int y, int w, int h, int r, unsigned c) {
    static const uint8_t cut[6] = {4, 2, 1, 1, 0, 0};
    if (r > h / 2)
        r = h / 2;
    for (int j = 0; j < r; j++) {
        int d = cut[j];
        rect(x + d, y + j, w - 2 * d, 1, c);
        rect(x + d, y + h - 1 - j, w - 2 * d, 1, c);
    }
    if (h > 2 * r)
        rect(x, y + r, w, h - 2 * r, c);
}
static __attribute__((noinline)) void redge(int x, int y, int w, int h, int r, unsigned c, unsigned bg) {
    rrect(x, y, w, h, r, c);
    rrect(x + 2, y + 2, w - 4, h - 4, r > 2 ? r - 2 : 0, bg);
}
static __attribute__((noinline)) uint16_t blend565(unsigned bg, unsigned fg, unsigned a) {
    unsigned rb = (((fg & 0xf81f) * a + (bg & 0xf81f) * (16 - a)) >> 4) & 0xf81f;
    return rb | ((((fg & 2016) * a + (bg & 2016) * (16 - a)) >> 4) & 2016);
}
// LVGL expands a 4-bit mask to 8-bit opacity and rounds to 32 RGB565 steps.
static __attribute__((noinline)) uint16_t mix32(unsigned bg, unsigned fg, unsigned a) {
    unsigned rb = (((fg & 0xf81f) * a + (bg & 0xf81f) * (32 - a)) >> 5) & 0xf81f;
    return rb | ((((fg & 2016) * a + (bg & 2016) * (32 - a)) >> 5) & 2016);
}
static uint16_t glyph_mix(unsigned bg, unsigned fg, unsigned a) {
    return mix32(bg, fg, (17 * a + 4) >> 3);
}
static __attribute__((noinline)) void cn(int x, int y, int start, int len, int w, int c) {
    const int src_w = SC_SIZE;
    x -= w * len / 2;
    y -= w / 2;
    if (x < 0 || y < 0 || x + w * len > 480 || y + w > 360)
        return;
    for (int k = 0; k < len; k++, x += w) {
        const uint8_t *p = unpack(sc_data + sc_idx[start + k]);
        if (!p)
            continue;
        uint16_t *d = S->lcd + 480 * y + x;
        int ct = S->page == LINK ? 0 : TRAVEL->clip_top;
        int cb = S->clip ? LIST_END : 360;
        for (int j = 0; j < w; j++, d += 480) {
            if (y + j < ct || y + j >= cb)
                continue;
            int sy = (j * src_w + w / 2) / w;
            for (int i = 0; i < w; i++) {
                int sx = (i * src_w + w / 2) / w;
                unsigned a = sy * src_w + sx, v = (p[a / 4] >> (6 - 2 * (a & 3))) & 3;
                if (v == 3)
                    d[i] = c;
                else if (v) {
                    v *= 5;
                    d[i] = blend565(d[i], c, v);
                }
            }
        }
    }
}
typedef struct {
    unsigned v;
    uint8_t w, h;
    int8_t x, y;
} Glyph;
static __attribute__((noinline)) int glyph(int x, int y, char ch, int sz, int c) {
    int i = sz == 6                             ? (ch == '1' ? 7 : 5)
            : (sz == 2 || sz == 3) && ch == 'O' ? 15
            : (sz == 2 || sz == 3) && ch == 'F' ? 13
            : ch >= 'a'                         ? ch - 'a' + 44
            : ch >= 'A'                         ? ch - 'A' + 18
            : ch >= '0'                         ? ch - '0' + (sz == 2 || sz == 3 || sz == 4 ? 3 : 7)
            : ch == '/'                         ? 6
            : ch == '.'                         ? 5
            : ch == '-'                         ? 4
            : ch == '+'                         ? 3
                                                : 1;
    // 4: 56px denominator. 6: the native numerator and slash.
    int scale = sz == 4 ? 56 : 60;
    if (sz == 4)
        sz = 3;
    const Glyph *g = (const Glyph *)(sz == 6   ? FRACTION
                                     : sz == 3 ? BIG
                                     : sz == 2 ? LARGE
                                     : sz      ? MED
                                               : SMALL) +
                     i;
    const uint8_t *p = (const uint8_t *)(sz == 6   ? FRBITS
                                         : sz == 3 ? BIGBITS
                                         : sz == 2 ? LGBITS
                                         : sz      ? MEBITS
                                                   : SMBITS) +
                       (g->v & 1048575);
    int advance = (((g->v >> 20) + 8) >> 4) * scale;
    int aw = (advance + 30) / 60;
    if (c >= 0) {
        int w = (g->w * scale + 30) / 60, h = (g->h * scale + 30) / 60;
        x += (g->x * scale + 30) / 60;
        y += ((sz == 6   ? 14
               : sz == 3 ? 25
               : sz == 2 ? 18
               : sz      ? 10
                         : 9) -
              g->h - g->y) *
             scale / 60;
        if (x >= 0 && x + w <= 480) {
            int ct = S->page == LINK ? 0 : TRAVEL->clip_top;
            int lo = S->clip ? (ct > LIST_TOP ? ct : LIST_TOP) : ct, hi = S->clip ? LIST_END : 360;
            int start = clamp(lo - y, 0, h), end = clamp(hi - y, 0, h);
            if (start >= end)
                return aw;
            if (sz <= 1) {
                p = unpack(p);
                if (!p)
                    return 0;
            }
            uint16_t *d = S->lcd + (y + start) * 480 + x;
            for (int j = start; j < end; j++, d += 480) {
                unsigned row = (scale == 60 ? j : (j * g->h + g->h / 2) / h) * g->w;
                for (int k = 0; k < w; k++) {
                    unsigned a = row + (scale == 60 ? k : (k * g->w + g->w / 2) / w);
                    int v = (a & 1) ? p[a / 2] & 15 : p[a / 2] >> 4;
                    if (v == 15)
                        d[k] = c;
                    else if (v) {
                        d[k] = glyph_mix(d[k], c, v);
                    }
                }
            }
        }
    }
    return aw;
}
static __attribute__((noinline)) int text(int x, int y, const char *t, int sz, int c) {
    int start = x;
    while (*t)
        x += glyph(x, y, *t++, sz, c);
    return x - start;
}
static __attribute__((noinline)) void center(int x, int y, const char *t, int sz, int c) {
    text(x - text(0, 0, t, sz, -1) / 2, y, t, sz, c);
}
static __attribute__((noinline)) void number(int x, int y, int n, int s, int c) {
    char t[6];
    decimal(t, n);
    center(x, y, t, s, c);
}
// Anchor the visible body alone. Glyph advances include asymmetric side bearings.
static __attribute__((noinline)) void power_body(int cx, int y, int v, int local, int c) {
    char digits[6], extra[] = "+0.0";
    int off = v < 0, stop = off ? 0 : (v + 9) / 10;
    int trim = off ? 0 : stop * 10 - v;
    const char *body = "OFF";
    int first = 15, last = 13;
    if (!off) {
        char *end = decimal(digits, 1 << stop);
        body = digits;
        first = digits[0] - '0' + 3;
        last = end[-1] - '0' + 3;
    }
    int size = local ? (stop == 10 && trim ? 2 : 4) : 2;
    int scale = size == 4 ? 56 : 60;
    const Glyph *font = (const Glyph *)(size == 4 ? BIG : LARGE);
    int w = text(0, 0, body, size, -1);
    int start = (font[first].x * scale + 30) / 60;
    int end = w - glyph(0, 0, off ? 'F' : '0' + last - 3, size, -1) +
              (font[last].x * scale + 30) / 60 + (font[last].w * scale + 30) / 60;
    int left = cx - (start + end) / 2 - (!local && trim && stop >= 9 ? 10 : 0);
    text(left, y, body, size, c);
    if (off)
        return;
    int prefix = local ? 6 : 0;
    text(left - (local ? 4 : 3) - text(0, 0, "1/", prefix, -1), y + (local ? 11 : 8), "1/", prefix,
         c);
    if (trim) {
        extra[3] += trim;
        text(left + w + 3, y + (local ? 16 : 8), extra, 0, c);
    }
}
static void local_power(int x, int y, int v) { power_body(x, y, v, 1, WHITE); }
static __attribute__((noinline)) void zoom(int x, int y, int z, int col) {
    z = zoom_index(z);
    if (!z)
        center(x, y, "AUTO", 0, col);
    else {
        char t[10];
        char *p = decimal(t, focal[z]);
        *p++ = ' ';
        *p++ = 'm';
        *p++ = 'm';
        *p = 0;
        center(x, y, t, 0, col);
    }
}
typedef struct {
    const void *resolved_font;
    uint16_t adv_w, box_w, box_h;
    int16_t ofs_x, ofs_y;
    uint8_t bpp, is_placeholder;
} LvGlyphDsc;
// Directly reuse V100's native Gr vertical group badge font (lv_font_t GR_FONT, 29px).
static __attribute__((noinline)) void gr_badge(int cx, int y_mid, int i, int on) {
    char ch = "ABCDEF0123456789M"[i];
    const uint32_t *f = (const uint32_t *)GR_FONT;
    int (*get_dsc)(const void *, void *, unsigned, unsigned) = (void *)f[0];
    const uint8_t *(*get_bmp)(const void *, unsigned) = (void *)f[1];
    LvGlyphDsc d = {0};
    const uint32_t *rf = f;
    int ok = 0;
    while (rf) {
        get_dsc = (void *)rf[0];
        if (get_dsc(rf, &d, (unsigned)ch, 0) && d.box_w && d.box_h) {
            ok = 1;
            break;
        }
        rf = (const uint32_t *)rf[5];
    }
    if (!ok)
        return;
    get_bmp = (void *)rf[1];
    const uint8_t *p = get_bmp(rf, (unsigned)ch);
    if (!p)
        return;
    int w = d.box_w, h = d.box_h;
    int x = cx - w / 2, y = y_mid - h / 2;
    int ct = S->page == LINK ? 0 : TRAVEL->clip_top;
    int lo = S->clip ? (ct > LIST_TOP ? ct : LIST_TOP) : ct, hi = S->clip ? LIST_END : 360;
    int start = clamp(lo - y, 0, h), end = clamp(hi - y, 0, h);
    if (start >= end || x < 0 || x + w > 480)
        return;
    uint16_t *dst = S->lcd + (y + start) * 480 + x;
    // Gr composites the disabled label at reduced opacity. Its 16 mask
    // levels over the fixed disabled tile map to this RGB565 ramp.
    static const uint16_t muted[] = {
        0x4208, 0x4208, 0x4228, 0x4a49, 0x4a49, 0x4a69, 0x4a69, 0x528a,
        0x528a, 0x52aa, 0x52aa, 0x5acb, 0x5acb, 0x5aeb, 0x5aeb, 0x630c};
    int bpp = d.bpp;
    for (int j = start; j < end; j++, dst += 480) {
        for (int k = 0; k < w; k++) {
            int bit = (j * w + k) * bpp;
            int v = (p[bit >> 3] >> (8 - bpp - (bit & 7))) & ((1 << bpp) - 1);
            if (bpp == 2)
                v *= 5;
            else if (bpp == 1)
                v *= 15;
            if (!on)
                dst[k] = muted[v];
            else if (v == 15)
                dst[k] = WHITE;
            else if (v)
                dst[k] = glyph_mix(dst[k], WHITE, v);
        }
    }
}
static __attribute__((noinline)) void badge_sz(int x, int y, int i, int sz, int c) {
    char t[2] = {"ABCDEF0123456789M"[i], 0};
    center(x, y, t, sz, c);
}
static __attribute__((noinline)) void badge(int x, int y, int i, int c) {
    badge_sz(x, y, i, 1, c);
}
static __attribute__((noinline)) void title(void) {
    int hi = multi() && !S->page && S->down && !S->drag && S->y < LIST_TOP;
    rect(58, 0, 329, 41, 0);
    if (!S->page)
        center(106, 20, THIRD ? "1/3" : "1/10", 0, hi && S->x >= 58 && S->x < 178 ? ORANGE : GREY);
    center(208, 20, multi() ? "Multi" : "Gr", 0, WHITE);
    if (S->page == PAIR) {
        rrect(260, 6, 36, 28, 4, FILL);
        badge(278, 20, S->sel, ORANGE);
    }
    if (!S->page) {
        int lh = hi && S->x >= 267 && S->x < 392;
        int en = U(LANGUAGE) == 1;
        redge(290, 5, 84, 30, 4, lh ? ORANGE : FILL, FILL);
        if (en)
            center(332, 20, "LINK", 0, lh ? ORANGE : WHITE);
        else
            cn(332, 20, SC_LIAN, 2, 22, lh ? ORANGE : WHITE);
    }
}
// A touch on either edge can turn into a back swipe. Keep taps on release.
static int page_pressed(void) {
    return S->down && !S->drag && S->x >= 32 && S->x < 448;
}
static __attribute__((noinline)) void return_button(void) {
    int hi = page_pressed() && S->y >= FOOTER_TOP;
    rect(0, FOOTER_TOP, 480, 58, 0);
    redge(6, 306, 468, 50, 4, hi ? ORANGE : FILL, FILL);
    cn(240, 331, SC_FAN, 2, 26, hi ? ORANGE : WHITE);
}
static void footer(void) {
    const int top = 304, h = 55, cy = top + h / 2;
    int hx = S->down && !S->drag && S->y >= FOOTER_TOP ? S->x : -1;
    if (!S->page && (unsigned)hx < 160) {
        rect(0, top, 156, 3, ORANGE);
        rect(0, top + h - 3, 156, 3, ORANGE);
        rect(0, top, 3, h, ORANGE);
        rect(153, top, 3, h, ORANGE);
    }
    rect(162, top, 318, h, FILL);
    Pulse r = get_row(S->sel);
    int on = enabled(S->sel);
    int lo = S->field == 4 ? !r.z : S->field ? (!on || r.p >= 100) : 0;
    int hi = S->field == 4 ? r.z >= ZOOM_MAX : S->field ? (!on || r.p <= 20) : 0;
    rect(185, cy - 2, 26, 4, lo ? DIM : (unsigned)(hx - 160) < 106 ? ORANGE : WHITE);
    rect(311, cy - 10, 20, 20, (unsigned)(hx - 266) < 108 ? ORANGE : WHITE);
    unsigned pc = hi ? DIM : hx >= 374 ? ORANGE : WHITE;
    rect(430, cy - 2, 26, 4, pc);
    rect(441, cy - 13, 4, 26, pc);
}
static void pair_value(int y, Pulse r, int sel) {
    char a[5], b[5];
    decimal(a, r.n);
    decimal(b, r.h);
    int size = 1;
    if (text(0, 0, a, 1, -1) + text(0, 0, b, 1, -1) > 88)
        size = 0;
    int w = text(0, 0, a, size, -1), v = text(0, 0, b, size, -1), x = 426 - (w + v + 14) / 2;
    text(x, y, a, size, sel && S->field == 2 ? ORANGE : WHITE);
    text(x + w + 14, y, b, size, sel && S->field == 3 ? ORANGE : WHITE);
    rect(x + w + 2, y - 2, 10, 5, WHITE);
    center(426, y + 26, "Hz", 0, GREY);
}
// Preserve the native glyph mask and colored underline. Gr uses a muted
// foreground even for active rows. Lift just the grey text ramp to white.
static __attribute__((noinline)) void bright_badge(int y) {
    // Disabled Gr badges use a darker native grey ramp (8..13).
    int top = TRAVEL->clip_top > LIST_TOP ? TRAVEL->clip_top : LIST_TOP;
    if (top >= LIST_END)
        return;
    int mid = clamp(y + 32, top, LIST_END - 1);
    int low = (S->lcd[480 * mid + 4] >> 11) == 8 ? 8 : 10;
    int span = low == 8 ? 4 : 15;
    for (int j = clamp(y + 10, top, LIST_END); j < clamp(y + 59, top, LIST_END); j++) {
        uint16_t *p = S->lcd + 480 * j;
        for (int x = 3; x < 46; x++) {
            unsigned c = p[x], v = c >> 11;
            if (v > low && v <= (low == 8 ? 13 : 25) && (c & 31) == v) {
                v = clamp(low + ((v - low) * (31 - low) + span / 2) / span, low, 31);
                p[x] = v * 2113 + (v >= 16 ? 32 : 0);
            }
        }
    }
}
static void list(void) {
    static const uint16_t bcol[17] = {
        0xf800, 0x07e0, 0x001f, 0x07ff, 0xf81f, 0xffe0, 0xfb20, 0x060e, 0x801f,
        0xf80e, 0xddbf, 0x07f9, 0x04df, 0xcff5, 0xfc10, 0xfdcf, 0xbdd7};
    int offset = S->offset, n = 16 + SHIFT;
    S->clip = 1;
    for (int j = 0; j < 5; j++) {
        int y = LIST_TOP + j * ROW_STEP - offset, i = row_id(((int)S->top + j) % n), on = enabled(i),
            sel = i == S->sel;
        Pulse r = get_row(i);
        if (y >= LIST_END || y + ROW_STEP <= LIST_TOP)
            continue;
        rect(368, y + 2, 2, 78, 0);
        rect(478, y + 2, 2, 78, 0);
        rect(0, y, 480, 2, 0);
        rect(0, y + 80, 480, 6, 0);
        rect(0, y, 2, 82, 0);
        rect(2, y + 2, 44, 78, on ? TILE : 0x4208);
        rect(46, y + 2, 322, 78, FILL);
        rect(370, y + 2, 108, 78, FILL);
        gr_badge(25, y + 38, i, on);
        if (on)
            rect(18, y + 62, 14, 4, bcol[i]);
        else {
            rect(18, y + 62, 14, 4, mix32(0x4208, bcol[i], 7));
            rect(19, y + 62, 12, 4, mix32(0x4208, bcol[i], 10));
            rect(18, y + 63, 14, 2, mix32(0x4208, bcol[i], 11));
        }
        if (on) {
            rect(65, y + 38, 26, 6, WHITE);
            rect(323, y + 38, 26, 6, WHITE);
            rect(333, y + 28, 6, 26, WHITE);
        }
        power_body(46 + 322 / 2, y + 38, on ? (int)r.p : -1, 0, WHITE);
        if (on) {
            pair_value(y + 29, r, sel);
            int hot = sel && S->field == 1;
            rect(46, y + 72, clamp((100 - r.p) * 322 / 80, hot ? 6 : 0, 322), 8,
                 (hot || sel) ? ORANGE : 0x39c7);
        }
        if (sel)
            edge(0, y, 480, 82, S->badge_focus ? 0xfce1 : WHITE);
    }
    S->clip = 0;
}
static void detail(void) {
    Pulse r = get_row(S->sel);
    for (int f = 2; f <= 3; f++) {
        int x = f == 2 ? 120 : 360, v = f == 2 ? r.n : r.h,
            max = f == 2 ? max_count(r.p, r.h) : 100;
        rect(x - 118, 130, 236, 82, 0x39c7);
        if (f == 3) {
            cn(x + 54, 155, SC_PIN, 1, 22, GREY);
            cn(x + 76, 155, SC_LV, 1, 22, GREY);
        } else
            cn(x + 60, 171, SC_CI, 2, 24, GREY);
        for (int j = -1; j < 2; j++)
            if (v + j >= 1 && v + j <= max) {
                int c = j ? DIM : S->field == f ? ORANGE : WHITE, y = 171 + j * 83;
                number(x - 24, y, v + j, j ? 1 : 2, c);
                if (f == 3)
                    center(x + 65, j ? y + 4 : 187, "Hz", 0, c);
            }
    }
}
static void link_fields(uint16_t *p) {
    S->lcd = p;
    if (E->pane == PARAM) {
        rect(0, 0, 480, 360, 0);
        for (int i = 0; i < 4; i++) {
            int x = 20 + i % 2 * 228, y = 20 + i / 2 * 168, on = i + 1 == S->field;
            redge(x, y, 212, 152, 5, on ? ORANGE : BORDER, CARD);
            center(x + 106, y + 76, link_field_label(i + 1), 0, on ? ORANGE : WHITE);
        }
    } else if (E->pane == VALUE) {
        redge(110, 20, 205, 54, 5, BORDER, CARD);
        center(212, 47, link_field_label(S->field), 0, WHITE);
    }
}
// Use the native 8-slot journal and its commit protocol. A Gr record starts
// with mode 0..2. Multi tags the high three spare bits of the packed record.
typedef struct {
    uint8_t index, reserved[3], valid, loaded, pad[2], slot[PRESET_SLOTS][SLOT_BYTES];
} PresetCache;
typedef struct {
    uint8_t zoom[PRESET_SLOTS][ZOOM_BYTES], model[PRESET_SLOTS][ZOOM_BYTES];
    uint8_t mask[PRESET_SLOTS], reserved[20], tail[PRESET_SLOTS][EXT_TAIL];
} PresetExt;
_Static_assert(offsetof(PresetCache, index) == PRESET_INDEX && offsetof(PresetCache, valid) == 4 &&
               offsetof(PresetCache, loaded) == 5 && offsetof(PresetCache, slot) == 8 &&
               sizeof(PresetCache) == 232 && SLOT_MASK == 7, "native preset cache");
_Static_assert(offsetof(PresetExt, model) == 64 && offsetof(PresetExt, mask) == 128 &&
               offsetof(PresetExt, tail) == EXT_NATIVE && sizeof(PresetExt) == EXT_BYTES &&
               EXT_NATIVE + PRESET_SLOTS * EXT_TAIL == EXT_BYTES && EXT_BYTES == 244 &&
               6 + EXT_TAIL + SLOT_BYTES == 45 && 17 * 21 + 3 == 45 * 8, "VPM2 journal");
#define CACHE ((volatile PresetCache *)PRESET_CACHE)
extern unsigned preset_query(unsigned), preset_native(unsigned, unsigned), preset_commit(unsigned),
    preset_latest(const uint8_t **, const uint8_t **);
int preset_tx(void) { return U(ROLE) == 3; }
unsigned preset_menu(unsigned slot, unsigned page) {
    if (multi())
        U(page + 0x99) &= 3; // Model is not a Multi preset field.
    return preset_query(slot);
}
unsigned preset_hash(const uint8_t *ext, unsigned len, unsigned (*hash)(const uint8_t *, unsigned)) {
    // Preserve the original checksum for Gr-only journals and legacy ZOM1.
    if (len == EXT_NATIVE)
        for (int i = EXT_NATIVE; i < EXT_BYTES; i++)
            if (ext[i] != 255)
                return hash(ext, EXT_BYTES);
    return hash(ext, len);
}
// 17 x 21 bits fit in 45 bytes. Keep zoom in its native nibbles. Store
// 28 bytes in the slot, 11 in the extension tail, and 6 in the unused
// Model field (three bits per nibble to preserve native range checks).
static __attribute__((noinline)) unsigned preset_rows(PresetExt *ext, unsigned mask, int save) {
    unsigned slot = CACHE->index & SLOT_MASK;
    volatile uint8_t *main = CACHE->slot[slot];
    uint8_t *zoom = ext ? ext->zoom[slot] : 0;
    uint8_t *tail = ext ? ext->tail[slot] : 0;
    uint8_t bits[48];
    for (unsigned j = 0; j < 48; j++)
        ((volatile uint8_t *)bits)[j] = 0;
    if (!save && ext) {
        for (unsigned j = 0; j < SLOT_BYTES; j++)
            bits[44 - j] = main[j];
        for (unsigned j = 0; j < EXT_TAIL; j++)
            bits[j + 6] = tail[j];
        for (unsigned j = 0; j < ZOOM_BYTES; j++) {
            unsigned v = ext->model[slot][j];
            v = (v & 7) | ((v >> 1) & 56);
            bits[j * 6 / 8] |= v << (j * 6 % 8);
            bits[j * 6 / 8 + 1] |= v >> (8 - j * 6 % 8);
        }
    }
    init();
    unsigned before = S->live, live = 0;
    for (unsigned i = 0; i < 16 + SHIFT; i++) {
        unsigned shift = i * 21 % 8, pos = i * 21 / 8;
        Pulse r = get_row(i);
        if (save) {
            unsigned p = i == LOCAL && !enabled(i) ? clamp(S->saved_m, 20, 100) : r.p;
            unsigned v = !(mask & 1) ? 0 : (((p - 20) * 100 + r.n - 1) * 100 + r.h - 1) * 2 + enabled(i);
            for (unsigned j = 0; j < 4; j++)
                bits[pos + j] |= (v << shift) >> (8 * j);
            if (i != LOCAL) {
                unsigned z = mask & 2 ? zoom_index(r.z) : 15;
                zoom[i / 2] = i & 1 ? zoom[i / 2] | (z << 4) : z;
            }
        } else {
            if (mask & 1) {
                unsigned v = 0;
                for (unsigned j = 0; j < 4; j++)
                    v |= (unsigned)bits[pos + j] << (8 * j);
                v = ext ? (v >> shift) & 0x1fffff : 0;
                live |= (v & 1) << i;
                v >>= 1;
                r.h = v % 100 + 1;
                r.p = clamp(v / 10000 + 20, 20, 100);
                r.n = clamp(v / 100 % 100 + 1, 1, max_count(r.p, r.h));
                if (i == LOCAL) {
                    S->saved_m = r.p;
                    if (!(live & (1 << LOCAL)))
                        r.p = 255;
                }
            }
            if ((mask & 2) && i != LOCAL) {
                unsigned z = ext ? (zoom[i / 2] >> (i % 2 * 4)) & 15 : 0;
                // 15 means unsaved. Ignore corrupt 10..14 too, preserving the live row.
                if (z <= ZOOM_MAX) r.z = z;
            }
            if (i != LOCAL || (mask & 1))
                write_row(i, r.p, r.n, r.h, r.z);
        }
    }
    if (save) {
        bits[44] |= 0xa0;
        for (unsigned j = 0; j < SLOT_BYTES; j++)
            main[j] = bits[44 - j];
        for (unsigned j = 0; j < EXT_TAIL; j++)
            tail[j] = bits[j + 6];
        for (unsigned j = 0; j < ZOOM_BYTES; j++) {
            unsigned pos = j * 6 / 8;
            unsigned v = (bits[pos] | bits[pos + 1] << 8) >> (j * 6 % 8);
            ext->model[slot][j] = (v & 7) | ((v & 56) << 1);
        }
        ext->mask[slot] = mask & 3;
        CACHE->valid |= 1 << slot;
    } else if (mask & 1) {
        S->live = live;
        set_mask(S->live);
        // write_row already queued parameter changes. Include enable-only
        // changes, excluding LOCAL and untouched receivers on a shared channel.
        mark_group(before ^ S->live);
        if (!S->group_shoot) S->dirty = 65535;
        S->rev++;
    }
    return 8;
}
void preset_pack(uint8_t *ext, unsigned mask) { preset_rows((PresetExt *)ext, mask, 1); }
unsigned preset_action(unsigned action, unsigned mask) {
    if (action == 7)
        return multi() ? preset_rows(0, 3, 0) : preset_native(7, 0);
    unsigned status = preset_native(3, 0), slot = status & SLOT_MASK;
    if ((status & 32) || ((status & 8) && ((CACHE->slot[slot][0] >> 5) == 5) != multi()))
        return 32;
    if (!multi() || action == 6)
        return preset_native(action, action == 6 ? 0 : mask);
    mask &= 3;
    if (!mask)
        return 32;
    if (action == 2) {
        if (!preset_commit(mask | MULTI_SAVE))
            return 8;
        CACHE->loaded = 0; // Reload last committed slot after any write failure.
        preset_native(3, 0);
        return 32;
    }
    const uint8_t *main, *ext;
    if (!(status & 8) || preset_latest(&main, &ext) || !ext ||
        !(mask &= ((const PresetExt *)ext)->mask[slot]))
        return 32;
    return preset_rows((PresetExt *)ext, mask, 0);
}

extern void preset_clear_model(unsigned, unsigned);
void preset_clear_group(unsigned i, unsigned v) {
    if (!multi())
        preset_clear_model(i, v);
}
static void preset_caption(uint16_t *p) {
    unsigned parent = WORD(SCREEN + 0x64);
    unsigned root = parent ? child(parent, -1) : 0;
    unsigned attr = root ? WORD(root + 8) : 0;
    if (!attr || WORD(attr + 4) != 24 || !WORD(attr))
        return;
    unsigned model = child(root, 19);
    if (!model || (U(model + 28) & 1) || WORD(model + 20) != (298u << 16 | 320))
        return;
    // Stack the mode under the native slot status in the first header column.
    unsigned bg = p[3 * 480 + 90];
    for (int y = 0; y < 48; y++)
        for (int x = 8; x < 84; x++)
            p[y * 480 + x] = y < 27 ? p[(y + 9) * 480 + x] : bg;
    S->lcd = p;
    S->clip = 0;
    center(36, 36, multi() ? "Multi" : "Gr", 0, GREY);
    if (multi())
        for (int y = 298; y < 350; y++)
            for (int x = 320; x < 468; x++) {
                uint16_t *q = p + y * 480 + x;
                if (*q != bg)
                    *q = ((*q >> 7) & 15) * 0x841;
            }
}

// IRQ 88. RRIE is the one-shot ownership bit for the single display.
// A line match can never retire a buffer. Preserve unrelated error sources.
#define SRCR WORD(0x40016824)
#define IER WORD(0x40016834)
#define ISR WORD(0x40016838)
#define ICR WORD(0x4001683c)
enum { LINE = 1, VBR = 2, ERR = 6, RELOAD = 8 };
extern void native_ready(unsigned);

static __attribute__((noinline)) void ltdc_complete(void) {
    IER &= ~RELOAD;
    U(LCD_FLAGS) = U(LCD_FLAGS + 1) = 1;
    native_ready(WORD(LCD_FLAGS + 4));
}

// Called at the refresh timer's tick read, before layout and invalidation
// collection. Never move rows, recenter a throw or change focus while drawing.
unsigned refresh_tick(void) {
    unsigned t = now();
    if ((!U(LCD_FLAGS) || !U(LCD_FLAGS + 1)) && !(SRCR & VBR)) {
        if (!FLUSH_TICK)
            FLUSH_TICK = (uint16_t)(t | 1);
        else if ((uint16_t)(t - FLUSH_TICK) >= 120) {
            unsigned mask;
            __asm volatile("mrs %0, primask\n cpsid i\n dsb" : "=r"(mask) :: "memory");
            if ((!U(LCD_FLAGS) || !U(LCD_FLAGS + 1)) && !(SRCR & VBR)) {
                ICR = RELOAD;
                ltdc_complete();
            }
            FLUSH_TICK = 0;
            __asm volatile("dsb\n msr primask, %0" :: "r"(mask) : "memory");
        }
    } else
        FLUSH_TICK = 0;
    check_list();
    if (multi_surface(WORD(SCREEN + 0x68))) {
        init();
        if (!S->page) {
            sync_ring(!S->down);
            int n = 16 + SHIFT, k = ((int)S->top + (S->offset >= HALF_ROW)) % n;
            int rel = (ordinal(S->sel) - k + n) % n;
            if (rel >= 3) {
                S->sel = row_id(rel > n / 2 ? k : (k + 2) % n);
                S->field = 0;
            }
        }
    }
    return t;
}

static void paint_multi(uint16_t *p, int buttons) {
    S->lcd = p;
    TRAVEL->clip_top = 0;
    S->clip = 0;
    if (buttons) {
        rect(0, FOOTER_TOP, 480, 2, 0);
        rect(156, 304, 6, 56, 0);
        if (!S->page)
            footer();
        else
            return_button();
        return;
    }
    rect(0, 41, 480, 1, 0);
    title();
    if (!S->page) {
        list();
        rect(0, LIST_END, 480, FOOTER_TOP - LIST_END, 0);
    } else {
        rect(0, LIST_TOP, 480, 88, 0);
        rect(0, 212, 480, 90, 0);
        rect(0, 130, 2, 82, 0);
        rect(238, 130, 4, 82, 0);
        rect(478, 130, 2, 82, 0);
        detail();
    }
}

void ltdc_irq(void) {
    unsigned err = ISR & ERR;
    unsigned events = ISR & IER & (LINE | RELOAD);
    if (events | err)
        ICR = events | err;
    // Read VBR after W1C so a concurrent reload is either observed here
    // or remains pending. The CFBAR shadow alone does not prove scanout.
    if ((events & RELOAD) && !(SRCR & VBR))
        ltdc_complete();
    __asm volatile("dsb" ::: "memory");
}

typedef void (*Flush)(void *, const int16_t *, uint16_t *);
void display(void *driver, const int16_t *a, uint16_t *p, Flush flush) {
    unsigned mask;
    if (p && full_frame(a)) {
        int mode = U(SCREEN + 7);
        // Navigation queues the new root before LVGL replaces the outgoing screen.
        if ((mode == 1 || mode == 5) && WORD(native_display() + 16) !=
            WORD(SCREEN + (mode == 1 ? 0x68 : 0x64)))
            goto submit;
        if (U(LOCKED) && (WORD(SCREEN + 0x84) || !multi() || !master() || in_zoom()))
            goto submit;
        if (mode == 5 && S->page == LINK) link_fields(p);
        else if (mode == 5 && S->page != SELECT && !grid() && U(ROLE) == 3)
            preset_caption(p);
        if (master() && !multi() && !in_zoom() && drawer_y() < 0 && S->page != LINK) {
            S->lcd = p;
            int dy = drawer_y();
            TRAVEL->clip_top = dy > -360 ? 360 + dy : 0;
            title();
            unsigned l = WORD(GR_LIST);
            unsigned attr = l && WORD(l + 4) == WORD(SCREEN + 0x68) ? WORD(l + 8) : 0;
            if (attr && WORD(attr + 4) == 16 + SHIFT) {
                gr_place_rows(l, 1);
                unsigned *rows = (unsigned *)WORD(attr);
                if (rows) {
                    for (int i = 0; i < 16 + SHIFT; i++) {
                        unsigned mode_addr =
                            i < 5 + SHIFT ? CTRL + 1 + i : 0x1000ff88u + i - (5 + SHIFT);
                        if (rows[i] && U(mode_addr) < 2) {
                            int ry = *(volatile int16_t *)(rows[i] + 22);
                            if (ry + ROW_STEP > LIST_TOP && ry < LIST_END)
                                bright_badge(ry);
                        }
                    }
                }
            }
            TRAVEL->clip_top = 0;
        }
    }
submit:
    // LVGL already set flushing/last and waits before drawing the next frame.
    // Clear stale peripheral status before CFBAR, never after requesting VBR.
    __asm volatile("mrs %0, primask\n cpsid i\n dsb" : "=r"(mask) :: "memory");
    ICR = LINE | RELOAD;
    flush(driver, a, p);
    if (SRCR & VBR)
        IER |= RELOAD;
    else if (ISR & RELOAD) {
        ICR = RELOAD;
        ltdc_complete();
    } else
        IER &= ~RELOAD;
    __asm volatile("dsb\n msr primask, %0" :: "r"(mask) : "memory");
}
