/* V100 state, ABI helpers, Link/Select adapters. */
enum { LCD_W = 480, LCD_H = 360, DRAWER_CLOSED_Y = -360,
       ROW_STEP = 86, HALF_ROW = ROW_STEP / 2, LIST_TOP = 42, LIST_END = 296,
       LAST_PIXEL = LIST_END - LIST_TOP - 1, FOOTER_TOP = 302,
       HDR_STEP_X0 = 58, HDR_STEP_X1 = 178, HDR_LINK_X0 = 267, HDR_LINK_X1 = 392,
       ROW_BADGE_X1 = 48, ROW_MINUS_X1 = 100, ROW_PLUS_X0 = 315,
       ROW_PAIR_X0 = 372, ROW_PAIR_SPLIT = 426,
       FTR_ZOOM_X1 = 160, FTR_MINUS_X1 = 266, FTR_PLUS_X0 = 374,
       FTR_TOP = 304, FTR_H = 55,
       ROW_COUNT = 16 + SHIFT, ROW_SPAN = ROW_COUNT * ROW_STEP,
       LV_HIDDEN = 1, LV_CLICKABLE = 2 };
static int in_list(int y) { return y >= LIST_TOP && y < LIST_END; }
#define U(a) (*(volatile uint8_t *)(uintptr_t)(a))
#define WORD(a) (*(volatile uint32_t *)(uintptr_t)(a))
#define LEGACY LEGACY_ADDR
#define S ((Panel *)PANEL_BASE)
#define SCRATCH_LIMIT STEP_DIRTY_ADDR
#define SCRATCH_END ((uint8_t *)SCRATCH_LIMIT)
_Static_assert(SC_SIZE * SC_SIZE % 4 == 0 && SC_GLYPH_BYTES <= SCRATCH_LIMIT - LINK_SCRATCH_BASE,
               "caption must fit the smaller Link scratch buffer");
_Static_assert(sizeof sc_idx / sizeof *sc_idx == SC_COUNT, "caption offsets");
_Static_assert(SC_TIAO == SC_LIAN + 1 && SC_HUI == SC_FAN + 1 && SC_SHU == SC_CI + 1,
               "two-character captions require adjacent glyphs");
#define LINK 3
#define SELECT 4
#define PAIR 1
enum { OWN_NONE = 0, OWN_MULTI = 1, OWN_NATIVE = 2, OWN_LINK = 3, OWN_ZOOM_ARM = 3,
       OWN_ZOOM_EXIT = 4, WAIT_RELEASE = 5, OWN_HDR_STEP = 6, OWN_HDR_LINK = 7,
       LINK_EDGE = 9, LINK_TAP_LIMIT = 18 };
enum { DRAG_NONE = 0, DRAG_SCROLL_Y = 1, DRAG_POWER_X = 2, DRAG_PAIR_Y = 3,
       DRAG_PAIR_EDGE = 4, DRAG_ENTER_ZOOM = 5, DRAG_OPEN_MENU = 6 };
static inline unsigned lv_parent(unsigned o) { return WORD(o + 4); }
static inline unsigned lv_attr(unsigned o) { return WORD(o + 8); }
static inline unsigned lv_child_cnt(unsigned a) { return WORD(a + 4); }
static inline int lv_scroll_y(unsigned a) { return *(volatile int16_t *)(a + 18); }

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
#define THIRD U(THIRD_ADDR)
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
static __attribute__((noinline)) int shoot_all(void) { return WORD(SHOOT_ALL_ADDR) == 0x41534f4eu; }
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
#define LINK_CTX WORD(LINK_CTX_ADDR)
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
    U(STEP_DIRTY_ADDR) = 0;
    FLUSH_TICK = 0;
    for (unsigned i = 0; i < sizeof(Panel) + sizeof(Travel); i++)
        U(PANEL_BASE + i) = 0;
}
