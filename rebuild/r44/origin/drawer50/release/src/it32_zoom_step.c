#include <stdint.h>
#include <stddef.h>

#define MEM8(address) (*(volatile uint8_t *)(address))
#define MEM16(address) (*(volatile uint16_t *)(address))
#define PTR(address) (*(void *volatile *)(address))
#define NATIVE(type, address) ((type)((address) | 1U))

#include "selective_radio.h"

typedef struct { int16_t x1, y1, x2, y2; } Area;
typedef struct {
    uint8_t zoom[16];
    uint8_t sent[16];
    uint16_t managed;
    uint8_t cap, page, saved_focus, zoom_focus, lock, pressed, flags;
    uint8_t drag_flags;
    int16_t start_x, start_y;
    volatile uint16_t zoom_tx_tick;
    void *screen;
    uint16_t set_tick;
    uint8_t zoom_target;
    uint8_t power_tap_focus;
    int16_t drag_x, drag_carry;
    uint16_t drag_tick;
    uint8_t drag_vel;
    uint8_t nav_card;
} State;

#define STATE ((State *)0x1000fd80)
_Static_assert(sizeof(State) <= 64, "Settings must fit in the reserved RAM");
_Static_assert(offsetof(State, cap) == 34, "State.cap offset must remain stable");
_Static_assert(offsetof(State, page) == 35, "State.page offset must remain stable");

/* The build reserves the 72-byte range immediately below the UI State. */
typedef struct {
    uint32_t changed:17;
    int32_t all_ev_units:13;
    uint32_t scope_all:1;
    uint32_t resume_tune:1;
    uint32_t selected_mask:17;
    uint32_t select_thirds_only:1;
    uint32_t reserved_bits:3;
    uint32_t saved_step:3;
    uint32_t step_dirty:1;
    uint32_t step_tick:7; /* 16 ms units, modulo 128 */
    uint16_t ttl_rem;
    uint8_t ttl_mask;
    uint8_t mount;
    uint8_t original[17];
    uint8_t latest[17];
    int16_t select_ev_units;
    uint32_t base_valid;
    uint16_t base_ttl_rem;
    uint8_t base_ttl_mask;
    uint8_t base_raw[17];
} LinkReset;

#define LINK_RESET ((LinkReset *)0x1000fd38)
_Static_assert(sizeof(LinkReset) <= 72, "Link reset state must fit in 72 reserved RAM bytes");
_Static_assert(offsetof(LinkReset, select_ev_units) == 46, "LinkReset.select_ev_units offset");

#if SELECTIVE_RADIO_ENABLE
typedef struct {
    uint32_t mask;
    uint8_t mount;
    uint8_t cursor;
    uint8_t pad[2];
} FocusState;
#define FOCUS_STATE ((FocusState *)0x1000fd30)
_Static_assert(sizeof(FocusState) <= 8, "FocusState must fit in 8 bytes at 0x1000fd30..0x1000fd37");
#endif

enum { POWER, ZOOM, STEP, LINK, FOCUS };
enum {
    FREE, OPEN_ZOOM, OPEN_STEP, SCROLL, SLIDER, BACK, NAV_BACK, MENU_SCROLL,
    SWIPE_ZOOM, SWIPE_POWER, OPEN_LINK, OPEN_FOCUS, RESUME_PULL
};
enum {
    DRAG_ACTIVE = 1,
    DRAG_NATIVE = 2,
    DRAG_DIR_POS = 4,
    DRAG_DIR_NEG = 8,
    DRAG_DIR_MASK = 12,
    DRAG_SLOW = 16,
    DRAG_SLOW_CNT_SHIFT = 5,
    DRAG_SLOW_CNT_MASK = 0xE0
};
enum {
    ZF_STEP_SET = 1, ZF_SET_DOWN = 2, ZF_SET_LONG = 4, ZF_M_DISABLED = 8,
    ZF_ZOOM_MENU = 16, ZF_DRAWER_STEP = 32, ZF_DRAWER_SET = 64,
    ZF_TX_WAIT = 128
};
enum { WHITE = 0xffff, GRAY = 0x94b2, YELLOW = 0xfd20, SHADE = 0x18c3 };
enum { WIDTH = 320, HEIGHT = 172, ZOOM_RIGHT_EDGE = 280, ZOOM_LEFT_EDGE = 40 };
enum {
    EDGE_MOVED = 1, EDGE_ARMED = 2, EDGE_REJECTED = 3,
    EDGE_LONG_DX = 36, EDGE_FAST_DX = 26, EDGE_FAST_MS = 180, EDGE_HORIZ_MARGIN = 12,
    EDGE_CANCEL_DX = 14, EDGE_VERT_ABORT = 10, EDGE_DRAWER_DY = 7,
    EDGE_OPPOSITE_ABORT = 7, EDGE_TAP_DX = 6, EDGE_TAP_DY = 9
};
enum { SWIPE_ANIM_MS = 90, SWIPE_STEP_MS = 30, SWIPE_ANIM_STEPS = 3 };
enum { ZOOM_SET_LONG_MS = 400, ZOOM_TX_QUIET_MS = 5, ZOOM_M_ID = 16U, ZOOM_NONE = 0xFFU };

#define FOCAL_STEP(mm) {mm, #mm}
static const struct {
    uint8_t mm;
    char label[4];
} focal_steps[] = {
    {0, ""}, FOCAL_STEP(24), FOCAL_STEP(28), FOCAL_STEP(35), FOCAL_STEP(50),
    FOCAL_STEP(70), FOCAL_STEP(80), FOCAL_STEP(105), FOCAL_STEP(135), FOCAL_STEP(200)
};
#undef FOCAL_STEP
static const char min_power[4][8] = {"1/128", "1/256", "1/512", "1/1024"};
static const char increments[2][4] = {"0.1", "0.3"};

static int bound(int x, int lo, int hi) {
    if (x < lo) return lo;
    return x > hi ? hi : x;
}

static int magnitude(int n) { return n < 0 ? -n : n; }

static unsigned step_index(void) { return (STATE->cap - 70) / 10; }

static int active_cap(void) {
    int c = STATE->cap;
    if (c < 70 || c > 100) return 100;
    return c;
}

static int third_max(int cap) { return (cap / 10) * 3; }

static int third_to_deci(int idx) {
    int rem = idx % 3;
    return (idx / 3) * 10 + (rem == 2 ? 7 : rem == 1 ? 3 : 0);
}

/* The linker binds these calls directly to the stock V1.18 LVGL code. */
extern uint32_t lv_tick_get(void);
extern void lv_bar_set_range(void *obj, int32_t min, int32_t max);
extern void lv_bar_set_value(void *obj, int32_t value, int anim);
extern int stock_lv_obj_is_valid(void *obj);
extern void *stock_lv_group_get_focused(void *group);
extern int stock_lv_group_get_editing(void *group);
extern void stock_lv_group_set_editing(void *group, int en);
extern void stock_lv_group_focus_freeze(void *group, int en);
extern void stock_lv_group_focus_obj(void *obj);
extern void *stock_lv_obj_get_child(void *parent, int32_t idx);
extern uint32_t stock_lv_obj_get_child_cnt(void *parent);
extern void lv_obj_add_flag(void *obj, uint32_t flag);
extern void lv_obj_clear_flag(void *obj, uint32_t flag);
extern void lv_obj_align(void *obj, uint32_t align, int16_t x, int16_t y);
extern void lv_obj_invalidate(void *obj);
extern void lv_obj_add_state(void *obj, unsigned state);
extern void lv_obj_clear_state(void *obj, unsigned state);
extern void lv_obj_set_style_text_font(void *obj, uint32_t font, uint32_t sel);
extern void lv_obj_set_style_bg_color(void *obj, uint16_t color, uint32_t sel);
extern void lv_obj_set_local_style_prop(void *obj, uint32_t prop, uint32_t val, uint32_t sel);
extern void lv_label_set_text(void *obj, const char *text);
extern void zoom_label_set_text(void *obj, const char *text);

static void set_bar_range_and_value(void *obj, int max, int value) {
    if (!obj) return;
    lv_bar_set_range(obj, 0, max);
    lv_bar_set_value(obj, value, 0);
}

static int set_manual_power_bar(void *bar, int cap, int power) {
    int bright = cap - (power > cap ? cap : power);
    set_bar_range_and_value(bar, cap + 1, bright + 1);
    return bright;
}

static int lv_obj_is_valid(void *obj) {
    return obj && stock_lv_obj_is_valid(obj);
}

static void *lv_group_get_focused(void *g) {
    return g ? stock_lv_group_get_focused(g) : NULL;
}

static int lv_group_get_editing(void *g) {
    return g ? stock_lv_group_get_editing(g) : 0;
}

static void lv_group_set_editing(void *g, int en) {
    if (g) stock_lv_group_set_editing(g, en);
}

static void lv_group_focus_freeze(void *g, int en) {
    if (g) stock_lv_group_focus_freeze(g, en);
}

static void lv_group_focus_obj(void *obj) {
    if (obj) stock_lv_group_focus_obj(obj);
}

static void *lv_obj_get_child(void *parent, int32_t idx) {
    return parent ? stock_lv_obj_get_child(parent, idx) : NULL;
}

static uint32_t lv_obj_get_child_cnt(void *parent) {
    return parent ? stock_lv_obj_get_child_cnt(parent) : 0;
}

static void set_zoom_label(void *obj, const char *text) {
    /* All Zoom labels point to immutable firmware strings. */
    if (obj && *(const char * const *)((const uint8_t *)obj + 0x24) != text)
        zoom_label_set_text(obj, text);
}

static void lv_obj_set_text_font(void *obj, uint32_t font) {
    if (obj) lv_obj_set_style_text_font(obj, font, 0);
}

static void lv_obj_set_local_prop(void *obj, uint32_t prop, uint32_t val, uint32_t sel) {
    if (obj) lv_obj_set_local_style_prop(obj, prop, val, sel);
}

static void lv_obj_set_bg_color(void *obj, uint16_t color, uint32_t sel) {
    if (obj) lv_obj_set_style_bg_color(obj, color, sel);
}

static void lv_obj_set_hidden(void *obj, int hidden) {
    if (!obj) return;
    if (hidden) lv_obj_add_flag(obj, 1);
    else lv_obj_clear_flag(obj, 1);
}

static void set_row_adjust_buttons_hidden(void *row, int hidden) {
    lv_obj_set_hidden(lv_obj_get_child(row, 8), hidden);
    lv_obj_set_hidden(lv_obj_get_child(row, 9), hidden);
}

static void set_bar_color(void *bar, uint16_t color) {
    if (!bar) return;
    uint16_t cur = (uint16_t)NATIVE(uint32_t (*)(void *, uint32_t, uint32_t), 0x0804d950)(
        bar, 0x20000, 0x20);
    if (cur != color) lv_obj_set_bg_color(bar, color, 0x20000);
}

void zoom_refresh_view(void);
void zoom_refresh_group(unsigned group_idx);
void zoom_refresh_native_rows(void);
static void zoom_refresh_native_row(unsigned row, int full);

static int native_hss_capped(unsigned row) {
    return row == 0 && MEM8(0x2000010b) &&
           (MEM8(0x200000bc) != 1 || MEM8(0x20000b30) != 0);
}

static void format_power_widgets(void **w, uint32_t formatter, const void *value) {
    NATIVE(void (*)(void *, void *, void *, void *, void *, void *, void *, const void *), formatter)(
        w[0], w[1], w[2], w[3], w[4], w[5], w[6], value);
}

static void format_native_power(unsigned row, uint32_t formatter, const void *value) {
    format_power_widgets((void **)((uint8_t *)0x200019e8 + 28 * row + 0x54), formatter, value);
}

static void refresh_native_row_text(unsigned row) {
    format_native_power(row, 0x08020010, (void *)(0x1000ff20 + row));
}

void sync_native_row_bar(unsigned row) {
    if (STATE->page == ZOOM) {
        zoom_refresh_native_row(row, 1);
        return;
    }
    uint8_t *slot = (uint8_t *)0x200019e8 + 28 * row;
    void *slider = *(void **)(slot + 0x64);
    void *bar = *(void **)(slot + 0x68);
    int cap = active_cap();
    set_manual_power_bar(bar, cap, MEM8(0x1000ff20 + row));
    int s_max = MEM8(0x20000115) ? third_max(cap) : cap;
    if (slider) lv_bar_set_range(slider, 0, s_max);
    if (MEM8(0x20000e20 + row) > (uint8_t)s_max)
        MEM8(0x20000e20 + row) = (uint8_t)s_max;
}

void set_d_bars_c(uint8_t *record, int mode) {
    if (STATE->page == ZOOM) return;
    void *slider = *(void **)(record + 12);
    void *bar = *(void **)(record + 16);
    int cap = active_cap();
    int s_max, s_val;
    if (mode == 1) {
        int bright = set_manual_power_bar(bar, cap, **(uint8_t **)(record + 32));
        if (MEM8(0x20000115)) {
            s_max = third_max(cap);
            s_val = bound((bright * 3 + 5) / 10, 0, s_max);
        } else {
            s_max = cap;
            s_val = bright;
        }
    } else {
        s_max = cap;
        s_val = 0;
        set_bar_range_and_value(bar, cap, 0);
    }
    set_bar_range_and_value(slider, s_max, s_val);
}

unsigned numeric_bar_width(int power) {
    int cap = active_cap();
    power = bound(power, 0, cap);
    return (unsigned)((cap - power + 1) * 270) / (unsigned)(cap + 1);
}

int ext_slide_scale(int slider_val) {
    int cap = active_cap();
    if (MEM8(0x20000115)) {
        int tmax = third_max(cap);
        int idx = bound(slider_val, 0, tmax);
        return cap - third_to_deci(idx);
    }
    return cap - bound(slider_val, 0, cap);
}

static int power_slider_position(int x, int max) {
    return (bound(x - 98, 0, 168) * max + 84) / 168;
}

int numeric_drag_scale(int x) {
    int cap = active_cap();
    if (MEM8(0x20000115)) {
        return cap - third_to_deci(power_slider_position(x, third_max(cap)));
    }
    return cap - power_slider_position(x, cap);
}

int native_slider_power(int slider_val, unsigned row) {
    if (STATE->page == ZOOM) return 0;
    int cap = active_cap();
    int old_p = MEM8(0x1000ff20 + row);
    int power = old_p;
    if (power == 255) {
        power = cap;
        MEM8(0x1000ff20 + row) = (uint8_t)cap;
    }
    if (power > cap) power = cap;
    int thirds = MEM8(0x20000115) != 0;
    int max = thirds ? third_max(cap) : cap;
    int cur = cap - power;
    if (thirds) cur = bound((cur * 3 + 5) / 10, 0, max);
    int prev = MEM8(0x20000e20 + row);
    if (prev > max) prev = max;
    slider_val = bound(slider_val, 0, max);

    int val;
    if (slider_val == 0 && prev == 0) val = cur > 0 ? cur - 1 : 0;
    else if (slider_val == max && prev == max) val = cur < max ? cur + 1 : max;
    else val = bound(cur + (slider_val - prev), 0, max);
    int new_p = cap - (thirds ? third_to_deci(val) : val);
    if (new_p == old_p) return 0;
    MEM8(0x1000ff20 + row) = (uint8_t)new_p;
    void *bar = *(void **)((uint8_t *)0x200019e8 + 28 * row + 0x68);
    if (bar && *(int32_t *)((uint8_t *)bar + 0x2c) != cap + 1)
        lv_bar_set_range(bar, 0, cap + 1);
    refresh_native_row_text(row);
    return (cap - new_p) + 1;
}

static void *active_screen(void) {
    void *display = NATIVE(void *(*)(void), 0x08042f54)();
    return display ? *(void **)((uint8_t *)display + 0x10) : NULL;
}

static void *top_layer(void) {
    void *display = NATIVE(void *(*)(void), 0x08042f54)();
    return display ? *(void **)((uint8_t *)display + 0x20) : NULL;
}

static int master(void) {
    return MEM8(0x20000be3) == 1 && (MEM8(0x20000af9) & 3) != 2;
}

static void invalidate(void *object) {
    if (object) lv_obj_invalidate(object);
}

int zoom_native_widgets_active(void) {
    return STATE->page == ZOOM && master() && PTR(0x200019e8) != NULL;
}

int zoom_owns_power_label(void *label) {
    if (STATE->page != ZOOM || !label) return 0;
    void *root = PTR(0x200019e8);
    if (!root) return 0;
    void *parent = *(void **)((uint8_t *)label + 4);
    if (!parent || *(void **)((uint8_t *)parent + 4) != root) return 0;
    for (int i = 4; i <= 7; ++i)
        if (lv_obj_get_child(parent, i) == label) return 1;
    return 0;
}

static int find_native_row(void *row) {
    void *volatile *native_rows = (void *volatile *)0x200019ec;
    for (int i = 0; i < 4; ++i)
        if (native_rows[i] == row) return i;
    return -1;
}

extern uint8_t *native_ext_record_from_row(void *row);

static uint8_t *find_ext_record(void *row) {
    if (!row || *(void **)((uint8_t *)row + 4) != PTR(0x200019e8)) return NULL;
    return native_ext_record_from_row(row);
}

/* Map a live Gr row widget to remote group index 0..15 (A..F, 0..9), or -1 for local M / non-row. */
static unsigned local_row_count(void) {
    return MEM8(0x200000c9) != 0;
}

static int native_row_to_zoom_group(unsigned row_idx) {
    unsigned offset = local_row_count();
    return row_idx >= offset && row_idx < 4 ? (int)(row_idx - offset) : -1;
}

static int ext_rec_to_zoom_group(const uint8_t *rec) {
    return rec && rec[36] < 16 ? rec[36] : -1;
}

static int row_to_remote_group(void *row) {
    if (!row) return -1;
    int native_row = find_native_row(row);
    return native_row >= 0 ? native_row_to_zoom_group((unsigned)native_row)
                           : ext_rec_to_zoom_group(find_ext_record(row));
}

/* Canonical physical row ID invariant to continuous-ring child reordering:
 * 0..15 = remote A..F, 0..9; 16 = local M (mount != 0); -1 = none. */
static int row_to_canonical_id(void *row) {
    int grp = row_to_remote_group(row);
    if (grp >= 0) return grp;
    if (row && MEM8(0x200000c9) != 0 && find_native_row(row) == 0) return (int)ZOOM_M_ID;
    return -1;
}

int sender_touch_action(void *row) {
    if (STATE->page == ZOOM) return 0;

    void *group = NATIVE(void *(*)(void *), 0x0804cd88)(row);
    if (!group) return 0;

    if (lv_group_get_focused(group) == row) {
        if (STATE->page != POWER || !master()) return 1;
        int id = row_to_canonical_id(row);
        if (id >= 0 && STATE->power_tap_focus == id + 1) {
            STATE->power_tap_focus = 0;
            return 1;
        }
    }

    NATIVE(void (*)(void *), 0x0809d064)(row);
    return 0;
}

static void *canonical_id_to_row(void *root, unsigned id) {
    if (id == ZOOM_M_ID) {
        if (MEM8(0x200000c9) == 0) return NULL;
        void *m_row = ((void *volatile *)0x200019ec)[0];
        return lv_obj_is_valid(m_row) ? m_row : NULL;
    }
    if (id >= 16U || !root) return NULL;
    uint32_t n = lv_obj_get_child_cnt(root);
    for (uint32_t i = 0; i < n; ++i) {
        void *r = lv_obj_get_child(root, (int32_t)i);
        if (row_to_remote_group(r) == (int)id) return r;
    }
    return NULL;
}

static int row_is_visible(void *root, void *row) {
    if (!root || !row) return 0;
    const Area *ra = (const Area *)((const uint8_t *)root + 0x14);
    const Area *ca = (const Area *)((const uint8_t *)row + 0x14);
    return ca->y2 >= ra->y1 && ca->y1 <= ra->y2;
}

static void *find_visible_remote_row(void *root, int pick_last) {
    if (!root) return NULL;
    void *fallback = NULL;
    void *best = NULL;
    int best_y = pick_last ? -32768 : 32767;
    uint32_t n = lv_obj_get_child_cnt(root);
    for (uint32_t i = 0; i < n; ++i) {
        void *r = lv_obj_get_child(root, (int32_t)i);
        if (row_to_remote_group(r) < 0) continue;
        if (!fallback) fallback = r;
        if (row_is_visible(root, r)) {
            const Area *ca = (const Area *)((const uint8_t *)r + 0x14);
            int y = pick_last ? ca->y2 : ca->y1;
            if (!best || (pick_last ? y > best_y : y < best_y)) {
                best = r;
                best_y = y;
            }
        }
    }
    return best ? best : fallback;
}

static void *find_row_at_y(void *root, int y) {
    if (!root) return NULL;
    const Area *ra = (const Area *)((const uint8_t *)root + 0x14);
    if (y < ra->y1 || y > ra->y2) return NULL;
    uint32_t n = lv_obj_get_child_cnt(root);
    for (uint32_t i = 0; i < n; ++i) {
        void *r = lv_obj_get_child(root, (int32_t)i);
        if (!r) continue;
        const Area *ca = (const Area *)((const uint8_t *)r + 0x14);
        if (y >= ca->y1 && y <= ca->y2) return r;
    }
    return NULL;
}

static unsigned zoom_choice(unsigned group) {
    return STATE->zoom[group] & 15U;
}

static int set_zoom(unsigned group, unsigned choice) {
    if (group >= 16U) return 0;
    if (choice > 9U) choice = 9U;
    unsigned previous = zoom_choice(group);
    if (previous != choice || !(STATE->managed & (1U << group))) {
        STATE->zoom[group] = (uint8_t)choice;
        STATE->managed |= (uint16_t)(1U << group);
        if (STATE->page == ZOOM) zoom_refresh_group(group);
        return 1;
    }
    return 0;
}

static int step_zoom(unsigned group, int delta) {
    int choice = (int)zoom_choice(group);
    int next = bound(choice + delta, 0, 9);
    return next != choice && set_zoom(group, (unsigned)next);
}

static unsigned read_step(void);
static void apply_step(unsigned code);
static void flush_step(void);

void *init_settings(void *pool, unsigned size) {
    for (unsigned i = 0; i < 64; ++i) ((volatile uint8_t *)STATE)[i] = 0;
    for (unsigned i = 0; i < sizeof(LinkReset); ++i) ((volatile uint8_t *)LINK_RESET)[i] = 0;
    LINK_RESET->mount = 0xFFU;
#if SELECTIVE_RADIO_ENABLE
    FOCUS_STATE->mask = 0;
    FOCUS_STATE->mount = 0xFFU;
    selective_radio_init();
#endif
    apply_step(read_step());
    STATE->saved_focus = ZOOM_NONE;
    STATE->zoom_focus = ZOOM_NONE;
    STATE->zoom_target = ZOOM_NONE;
    return NATIVE(void *(*)(void *, unsigned), 0x08053686)(pool, size);
}

static int group_active(unsigned group) {
    if (group < 4) return MEM8(0x20000afa + MEM8(0x200000c9) + group) < 2;
    return MEM8(0x1000ffa0 + 2*(group-4)) == 1;
}

/* A pending zoom packet waits through a quiet RF service interval. */
void note_direct_tx(void) {
    if (STATE->flags & ZF_TX_WAIT) STATE->zoom_tx_tick = (uint16_t)lv_tick_get();
}

#if SELECTIVE_RADIO_ENABLE
__attribute__((noinline))
static void service_selective_radio_ui(void) {
    uint8_t was_busy = (STATE->page == FOCUS) ? selective_radio_is_busy() : 0U;
    selective_radio_service_idle();
    if (was_busy && !selective_radio_is_busy() && STATE->page == FOCUS) {
        invalidate(top_layer());
    }
}
#endif

void service_zoom(void) {
    if (LINK_RESET->step_dirty &&
        (((lv_tick_get() >> 4) - LINK_RESET->step_tick) & 127U) >= 16U)
        flush_step();
#if SELECTIVE_RADIO_ENABLE
    service_selective_radio_ui();
#endif
    if (!STATE->managed || !master() || MEM8(0x20000828) != 3 ||
        (MEM8(0x200000a5) & 128) || MEM16(0x1000ff90)) return;
    unsigned mount = MEM8(0x200000c9);
    if (mount > 1) return;
    unsigned groups_left = STATE->managed;
    while (groups_left) {
        unsigned i = (unsigned)__builtin_ctz(groups_left);
        groups_left &= groups_left-1;
        if (!group_active(i)) {
            STATE->sent[i] = 0;
            continue;
        }
        unsigned selected = zoom_choice(i);
        unsigned mm = selected ? focal_steps[selected].mm : MEM8(0x200009f7);
        if (!mm) continue;
        if (!selected && mm < 24) mm = 24;
        if (mm == STATE->sent[i]) continue;
        uint16_t last_tx = STATE->zoom_tx_tick;
        uint16_t now = (uint16_t)lv_tick_get();
        if (!(STATE->flags & ZF_TX_WAIT)) {
            STATE->zoom_tx_tick = now;
            STATE->flags |= ZF_TX_WAIT;
            return;
        }
        if ((uint16_t)(now - last_tx) < ZOOM_TX_QUIET_MS) return;
        int group_slot = (int)i + (int)mount - (i >= 6 ? 16 : 0);
        NATIVE(void (*)(int, unsigned, unsigned), 0x08022dbc)(group_slot, 0xb2, mm);
        STATE->sent[i] = mm;
        break;
    }
    STATE->flags &= (uint8_t)~ZF_TX_WAIT;
}

static int nonmaster_manual_m(void) {
    uint8_t scene = MEM8(0x20000be3);
    uint8_t rf = MEM8(0x20000828);
    if (!((scene == 0 && rf == 0) || (scene == 2 && rf == 4))) return 0;
    return (MEM8(0x20000af9) & 3) == 1 && !MEM8(0x2000010b);
}

int clamp_power(int power) {
    if (!master() && !nonmaster_manual_m()) return power;
    int cap = active_cap();
    if (power != 255 && power > cap) return cap;
    return power;
}

void clamp_raw_groups(void) {
    int cap = active_cap();
    if (cap == 100) return;
    if (!master()) {
        if (nonmaster_manual_m()) {
            uint8_t slot = MEM8(0x20000be3) == 2 ? MEM8(0x20000b18) : MEM8(0x20000b17);
            if (slot < 17) {
                uint8_t v = MEM8(0x1000ff20 + slot);
                if (v > (uint8_t)cap && v != 255) MEM8(0x1000ff20 + slot) = (uint8_t)cap;
            }
        }
        return;
    }
    unsigned mount = MEM8(0x200000c9);
    if (mount > 1) return;
    for (unsigned i = 0; i < 5; ++i) {
        if (MEM8(0x20000afa+i) == 1) {
            uint8_t v = MEM8(0x1000ff20+i);
            if (v > (uint8_t)cap && v != 255) MEM8(0x1000ff20+i) = (uint8_t)cap;
        }
    }
    unsigned changed = 0;
    for (unsigned i = 0; i < 12; ++i) {
        if (MEM8(0x1000ffa0+2*i) == 1) {
            uint8_t v = MEM8(0x1000ffa1+2*i);
            if (v > (uint8_t)cap && v != 255) {
                MEM8(0x1000ffa1+2*i) = (uint8_t)cap;
                changed |= 1U << i;
            }
        }
    }
    if (changed) MEM16(0x1000ff90) |= changed;
}

int clamp_raw_groups_or_block(void) {
    if (STATE->page == ZOOM) return 1;
    clamp_raw_groups();
    return 0;
}

static void fill_opa(void *ctx, Area area, uint16_t color, unsigned radius, uint8_t opacity) {
    union { uint32_t align; uint16_t words[28]; uint8_t bytes[56]; } dsc;
    NATIVE(void (*)(void *, unsigned), 0x0804b618)(&dsc, sizeof dsc);
    dsc.words[0] = radius;
    dsc.bytes[3] = opacity;
    dsc.words[2] = color;
    void (*draw)(void *, void *, const Area *) =
        *(void (**)(void *, void *, const Area *))((uint8_t *)ctx + 0x10);
    if (draw) draw(ctx, &dsc, &area);
}

static void fill(void *ctx, Area area, uint16_t color, unsigned radius) {
    fill_opa(ctx, area, color, radius, 255);
}

static void draw_swipe_anim(void *ctx, void *root);

typedef union {
    uint32_t words[8];
    uint8_t bytes[32];
    uint16_t halves[16];
} LabelDrawDesc;

static void draw_label(void *ctx, LabelDrawDesc *dsc, const Area *area, const char *text) {
    NATIVE(void (*)(void *, void *, const Area *, const char *, void *),
           0x0804359c)(ctx, dsc, area, text, NULL);
}

static void label_font_align(void *ctx, Area area, const char *text, uint16_t color, uint32_t font, uint8_t align) {
    LabelDrawDesc dsc;
    NATIVE(void (*)(void *), 0x08043b64)(&dsc);
    dsc.words[0] = font;
    dsc.halves[6] = color;
    dsc.bytes[0x1c] = align;
    draw_label(ctx, &dsc, &area, text);
}

static void label_font(void *ctx, Area area, const char *text, uint16_t color, uint32_t font) {
    label_font_align(ctx, area, text, color, font, 2);
}

static void label(void *ctx, Area area, const char *text, uint16_t color) {
    label_font(ctx, area, text, color, 0x0806ffd0);
}

static Area step_back_bounds(void) { return (Area){252, 1, 316, 27}; }

static Area step_btn_bounds(int left, unsigned idx) {
    if (left) {
        int y = 3 + (int)idx * 42;
        return (Area){4, y, 155, idx == 3 ? 168 : y + 38};
    }
    int y = 34 + (int)idx * 70;
    return (Area){164, y, 315, y + 64};
}

static int in_area(Area a, int x, int y) {
    return x >= a.x1 && x <= a.x2 && y >= a.y1 && y <= a.y2;
}

static void button(void *ctx, Area area, const char *name, int selected) {
    fill(ctx, area, selected ? 0x39a4 : SHADE, 8);
    int h = area.y2 - area.y1 + 1;
    if (h > 22) area.y1 += (h - 22) / 2;
    label(ctx, area, name, selected ? YELLOW : WHITE);
}

static void draw_u_arrow(void *ctx, Area area, int pressed) {
    if (pressed) fill(ctx, area, 0x39a4, 8);
    Area icon = {area.x1, area.y1 + ((area.y2 - area.y1 - 20) >> 1), area.x2, area.y2};
    label_font(ctx, icon, "\xee\x9a\x92", pressed ? YELLOW : WHITE, 0x08087910);
}

static int nav_target(uint8_t scene, void **screen_out, Area *box_out) {
    void *scr = NULL;
    Area box = {272, 3, 316, 33};
    if (scene == 3) scr = PTR(0x20000c30);
    else if (scene == 4) scr = PTR(0x20000c5c);
    else if (scene == 6 && !MEM8(0x20000948)) scr = PTR(0x20000c38);
    else if (scene == 7) scr = PTR(0x20000c48);
    else if (scene == 11) scr = PTR(0x20000c3c);
    else if (scene == 12) scr = PTR(0x20000c68);
    if (!lv_obj_is_valid(scr)) return 0;
    if (screen_out) *screen_out = scr;
    if (box_out) *box_out = box;
    return 1;
}

static uint8_t drawer_card_offset(uint8_t scene) {
    if (scene == 3) return 0x34;
    if (scene == 5) return 0x14;
    if (scene == 11) return 0xd4;
    if (scene == 12) return 0xf4;
    return 0;
}

static void focus_drawer_card(uint8_t card_off) {
    MEM8(0x20000db2) = 1;
    NATIVE(void (*)(void), 0x0803e0c8)();
    NATIVE(void (*)(void), 0x08036828)();
    void *card = card_off ? PTR(0x20001854 + card_off) : NULL;
    if (lv_obj_is_valid(card)) {
        NATIVE(void (*)(void *, int), 0x0804f7b0)(card, 0);
        MEM8(0x20000db2) = 1;
        NATIVE(void (*)(void *), 0x0804842c)(card);
        lv_obj_add_state(card, 4);
    }
    MEM8(0x20000db2) = 0;
}

static void return_to_drawer(uint8_t from_scene) {
    if (MEM8(0x20000bdd)) return;
    uint8_t card_off = drawer_card_offset(from_scene);
    NATIVE(void (*)(unsigned), 0x0803cdfc)(0);
    if (MEM8(0x20000be3) > 2) return;
    void *outer = PTR(0x20001854);
    if (lv_obj_is_valid(outer)) {
        NATIVE(void (*)(void *, int, int), 0x0804f844)(outer, 0, 0);
        MEM8(0x20000db4) = 1;
        MEM8(0x20000db5) = 1;
        focus_drawer_card(card_off);
        STATE->nav_card = PTR(0x1000ffbc) ? card_off : 0;
    }
}

void configure_native_link_card(void);
static void change_page(unsigned page);
static int swipe_root_visible(void *root);
static void link_show_pane(int tune);
static int link_bounds(Area *a);

void drawer_fresh_open(void) {
    if (STATE->page == LINK) return; /* A delayed native scroll-end after early takeover. */
    if (STATE->page == POWER && LINK_RESET->resume_tune &&
        master() && LINK_RESET->mount == MEM8(0x200000c9)) {
        change_page(LINK);
        if (STATE->page == LINK) {
            link_show_pane(1);
            LINK_RESET->resume_tune = 0;
            return;
        }
    }
    LINK_RESET->resume_tune = 0;
    void *outer = PTR(0x20001854);
    if (lv_obj_is_valid(outer))
        NATIVE(void (*)(void *, int, int), 0x0804f844)(outer, 0, 0);
    void *card = PTR(0x20001854 + 0x34);
    if (lv_obj_is_valid(card)) {
        void *grid = *(void **)((uint8_t *)card + 4);
        if (lv_obj_is_valid(grid))
            NATIVE(void (*)(void *, int, int), 0x0804f844)(grid, 0, 0);
        NATIVE(void (*)(void *, int), 0x0804f7b0)(card, 0);
        NATIVE(void (*)(void *), 0x0804842c)(card);
        lv_obj_clear_state(card, 4);
    }
    configure_native_link_card();
}

void wireless_back_hook(void) {
    return_to_drawer(5);
}

void scene11_construct_hook(void) {
    NATIVE(void (*)(void), 0x0805d6ec)();
    void *model = PTR(0x20001eb0);
    if (model) {
        NATIVE(void (*)(void *, unsigned, int, int), 0x0804b8ca)(model, 1, 6, 60);
    }
    void *inter = PTR(0x20001ebc);
    if (inter) {
        NATIVE(void (*)(void *, unsigned, int, int), 0x0804b8ca)(inter, 3, -6, 60);
    }
    void *slider = PTR(0x20001ec8);
    if (slider) {
        NATIVE(void (*)(void *, unsigned, int, int), 0x0804b8ca)(slider, 9, 0, 57);
    }
}

void after_master_load(void *obj) {
    if (STATE->nav_card) {
        if (!MEM8(0x20000db4)) {
            STATE->nav_card = 0;
        } else if (!PTR(0x1000ffbc) && obj == PTR(0x20000c54)) {
            NATIVE(void (*)(void), 0x0809d4d4)();
            focus_drawer_card(STATE->nav_card);
            STATE->nav_card = 0;
        }
    }
    invalidate(obj);
}

static void scene3_info_cb(void *event) {
    (void)event;
    if (MEM8(0x20000be3) == 3 && !MEM8(0x20000bde))
        NATIVE(void (*)(unsigned, unsigned), 0x0802d59c)(12, 8);
}

void scene3_construct_hook(void) {
    NATIVE(void (*)(void), 0x0805d144)();
    if (MEM8(0x20000a23) != 1) return;
    void *list = PTR(0x20000cd4);
    unsigned count = lv_obj_get_child_cnt(list);
    if (count == 0) return;
    void *spacer = lv_obj_get_child(list, count - 1);
    NATIVE(void (*)(void *, unsigned, unsigned), 0x08057074)(list, 64, 64);
    void *caption = PTR(0x20000cd0);
    void *item = PTR(0x20000ccc);
    if (!caption || !item || !spacer) return;
    lv_obj_set_bg_color(item, 0x18c3, 0);
    lv_obj_set_text_font(caption, 0x0806ac48);
    zoom_label_set_text(caption, "Flash\nInfo");
    NATIVE(void (*)(void *, unsigned, int, int), 0x0804b8ca)(caption, 9, 0, 0);
    NATIVE(void (*)(void *, unsigned, int, int), 0x0804b8ca)(item, 7, 128 + (count - 1) * 118, 0);
    NATIVE(void (*)(void *, unsigned, int, int), 0x0804b8ca)(spacer, 7, 128 + count * 118, 0);
    NATIVE(void (*)(void *, void (*)(void *), unsigned, void *), 0x0804b6f0)(
        item, scene3_info_cb, 4, NULL);
    void *group = PTR(0x20001058);
    if (group) NATIVE(void (*)(void *, void *), 0x08048330)(group, item);
}

static void nav_back(uint8_t scene) {
    if (MEM8(0x20000bdd)) return;
    if (scene == 4 || scene == 7 || scene == 12 || (scene == 6 && !MEM8(0x20000948))) {
        NATIVE(void (*)(unsigned, unsigned), 0x0802d59c)(3, 7);
    } else if (scene == 3 || scene == 11) {
        return_to_drawer(scene);
    }
}

static int editing_power(void);

static int row_is_yellow(void *row) {
    void *group = PTR(0x20001058);
    return group && lv_group_get_editing(group) && lv_group_get_focused(group) == row;
}

/* Layout consumed by the stock LVGL text-face callbacks. */
typedef struct {
    uint32_t bitmap_index, advance;
    uint16_t width, height;
    int16_t x, y;
} ZoomLabelGlyph;

typedef struct {
    uint32_t start;
    uint16_t length, first;
    const uint16_t *codes;
    const void *offsets;
    uint16_t count;
    uint8_t kind;
} ZoomLabelCmap;

typedef struct {
    const uint8_t *bitmap;
    const ZoomLabelGlyph *glyphs;
    const ZoomLabelCmap *map;
    const void *kerning;
    uint16_t kerning_scale, flags;
    void *cache;
} ZoomLabelData;

typedef struct {
    uint32_t describe, bitmap;
    uint16_t height, baseline;
    uint32_t attrs;
    const ZoomLabelData *data;
    const void *fallback, *user;
} ZoomLabelFont;

_Static_assert(sizeof(ZoomLabelGlyph) == 16 && sizeof(ZoomLabelCmap) == 20 &&
               sizeof(ZoomLabelData) == 24 && sizeof(ZoomLabelFont) == 28, "Native LVGL font layout");

/* LVGL reserves glyph ID zero. Each face keeps its own cmap and bitmap base. */
enum {
    LINK_ZH_FIRST = 1,
    FOLLOW_ZH_FIRST = LINK_ZH_FIRST + 2,
    ZOOM_LABEL_FIRST = FOLLOW_ZH_FIRST + 3
};

static const ZoomLabelGlyph ui_glyphs[] = {
    [LINK_ZH_FIRST] = {0, 480, 30, 30, 0, -4},    /* 联 */
    {225, 480, 30, 29, 0, -4},                    /* 调 */
    [FOLLOW_ZH_FIRST] = {0, 352, 23, 21, 0, -2},  /* 整 */
    {121, 352, 23, 20, 0, -2},                    /* 跟 */
    {236, 352, 22, 21, 1, -2},                    /* 随 */
#include "zoom_label_glyphs.inc"
};

#include "zoom_label_font.h"
#include "follow_zh_font.h"
#define FONT_ZOOM_BOLD ((uint32_t)(uintptr_t)&zoom_label_font)
#define FONT_FOLLOW_STANDBY ((uint32_t)(uintptr_t)&follow_zh_font)

enum {
    FONT_ZOOM_UNIT = 0x08078024, /* local M placeholder */
    FONT_ZOOM_FOCAL = 0x0809cfa8, /* existing 25 px monospaced readout digit face */
    ZOOM_CENTER_X = 180,
    ZOOM_DIGIT_ADVANCE = 20,
    ZOOM_FOCAL_HEIGHT = 25,
    ZOOM_FOCAL_Y = 21,
    ZOOM_MM_HEIGHT = 30,
    ZOOM_MM_Y = 22,
    ZOOM_AUTO_Y = 19,
    ZOOM_PROGRESS_MAX = 9
};

static void lv_obj_set_pos_align(void *obj, int32_t x, int32_t y, uint32_t align) {
    if (obj) lv_obj_align(obj, align, (int16_t)x, (int16_t)y);
}

typedef struct {
    uint32_t font;
    const char *text;
    uint8_t x, y, width, height;
} ZoomReadout;

static unsigned zoom_display_choice(unsigned group_idx) {
    unsigned choice = zoom_choice(group_idx);
    return choice <= 9 ? choice : 0;
}

unsigned zoom_numeric_choice(const uint8_t *rec) {
    int group = ext_rec_to_zoom_group(rec);
    return group >= 6 ? zoom_display_choice((unsigned)group) : 0;
}

uint16_t zoom_bar_color(void *row) {
    return row_is_yellow(row) ? 0xfce1 : 0x2945;
}

/* Layout is shared by live letter-group widgets and the native numeric painter. */
static ZoomReadout zoom_readout(unsigned choice) {
    if (!choice) {
        return (ZoomReadout){FONT_ZOOM_BOLD, "AUTO", ZOOM_CENTER_X - ZOOM_AUTO_ADVANCE / 2, ZOOM_AUTO_Y,
                             ZOOM_AUTO_ADVANCE, ZOOM_MM_HEIGHT};
    }

    const char *label = focal_steps[choice].label;
    unsigned width = (label[2] ? 3U : 2U) * ZOOM_DIGIT_ADVANCE;
    unsigned x = ZOOM_CENTER_X - (width + ZOOM_MM_WIDTH) / 2;
    return (ZoomReadout){FONT_ZOOM_FOCAL, label, x, ZOOM_FOCAL_Y, width, ZOOM_FOCAL_HEIGHT};
}

static unsigned zoom_suffix_x(const ZoomReadout *view) {
    return view->x + view->width;
}

static void zoom_widget_label(void *widget, const char *text, uint32_t font, int x, int y) {
    if (*text) {
        lv_obj_set_text_font(widget, font);
        lv_obj_set_pos_align(widget, x - 4, y - 2, 1);
    }
    set_zoom_label(widget, text);
}

static void zoom_apply_widget_row(void *row, int group_idx, int full) {
    if (!row || lv_obj_get_child_cnt(row) < 14) return;
    int remote = group_idx >= 0 && group_idx < 16;
    void *slider = lv_obj_get_child(row, 2);
    void *bar = lv_obj_get_child(row, 3);
    void *main = lv_obj_get_child(row, 4);
    void *suffix = lv_obj_get_child(row, 7);

    if (full) {
        uint16_t bg = remote ? 0x39c7 : 0x2945;
        unsigned opacity = remote ? 0xff : 0x7f;
        set_zoom_label(lv_obj_get_child(row, 5), "");
        set_zoom_label(lv_obj_get_child(row, 6), "");
        lv_obj_set_bg_color(lv_obj_get_child(row, 0), bg, 0);
        lv_obj_set_bg_color(lv_obj_get_child(row, 10), bg, 0);
        lv_obj_set_local_prop(lv_obj_get_child(row, 11), 0x56, opacity, 0);
        lv_obj_set_local_prop(lv_obj_get_child(row, 12), 0x21, opacity, 0);
        lv_obj_set_local_prop(main, 0x55, remote ? WHITE : GRAY, 0);
        lv_obj_set_local_prop(suffix, 0x55, WHITE, 0);
    }

    unsigned choice = remote ? zoom_display_choice((unsigned)group_idx) : 0;
    set_row_adjust_buttons_hidden(row, !remote);
    lv_obj_set_hidden(bar, choice == 0);
    lv_obj_set_hidden(slider, choice == 0);

    if (!remote) {
        lv_obj_set_text_font(main, FONT_ZOOM_UNIT);
        lv_obj_set_pos_align(main, 0, 0, 9);
        set_zoom_label(main, "--");
        set_zoom_label(suffix, "");
        return;
    }

    ZoomReadout view = zoom_readout(choice);
    zoom_widget_label(main, view.text, view.font, view.x, view.y);
    zoom_widget_label(suffix, choice ? "mm" : "", FONT_ZOOM_BOLD, zoom_suffix_x(&view), ZOOM_MM_Y);
    set_bar_range_and_value(bar, ZOOM_PROGRESS_MAX, choice);
    set_bar_range_and_value(slider, ZOOM_PROGRESS_MAX, choice);
    set_bar_color(bar, zoom_bar_color(row));
}

static void zoom_refresh_native_row(unsigned row_idx, int full) {
    if (row_idx >= 4 || !PTR(0x200019e8)) return;
    void *row = ((void *volatile *)0x200019ec)[row_idx];
    if (!row) return;
    zoom_apply_widget_row(row, native_row_to_zoom_group(row_idx), full);
}

void zoom_refresh_native_rows(void) {
    if (!master() || !PTR(0x200019e8)) return;
    for (unsigned i = 0; i < 4; ++i) zoom_refresh_native_row(i, 1);
}

static void zoom_apply_ext_row(uint8_t *rec, int full) {
    if (!rec) return;
    void *row = *(void **)rec;
    if (!row) return;
    if (*(void **)(rec + 0x28)) {
        zoom_apply_widget_row(row, ext_rec_to_zoom_group(rec), full);
    } else {
        invalidate(row);
    }
}

void zoom_refresh_ext_rec(uint8_t *rec) {
    zoom_apply_ext_row(rec, 1);
}

static void zoom_refresh_row(void *row) {
    if (!row) return;
    int native_row = find_native_row(row);
    if (native_row >= 0) zoom_refresh_native_row((unsigned)native_row, 0);
    else zoom_apply_ext_row(find_ext_record(row), 0);
}

/* Targeted single-group refresh for live edits without refreshing all 17 rows. */
__attribute__((noinline, section(".reclaim.group")))
void zoom_refresh_group(unsigned group_idx) {
    if (!master() || !PTR(0x200019e8) || STATE->page != ZOOM || group_idx >= 16) return;
    unsigned row_idx = group_idx + local_row_count();
    if (row_idx < 4) {
        zoom_refresh_native_row(row_idx, 0);
    } else if (row_idx < 17) {
        uint8_t *rec = NATIVE(uint8_t *(*)(unsigned), 0x0809da5e)(row_idx);
        if (ext_rec_to_zoom_group(rec) == (int)group_idx) {
            zoom_apply_ext_row(rec, 0);
            return;
        }
        for (unsigned slot = 0; slot < 17; ++slot) {
            rec = NATIVE(uint8_t *(*)(unsigned), 0x0809da5e)(slot);
            if (ext_rec_to_zoom_group(rec) != (int)group_idx) continue;
            zoom_apply_ext_row(rec, 0);
            break;
        }
    }
}

/* The stock painter has already drawn the group and controls and initialized
 * this descriptor. Substitute its value label and reuse the same draw buffer. */
__attribute__((section(".reclaim.receiver")))
void draw_zoom_numeric_value(void *ctx, void *row, const uint8_t *rec, LabelDrawDesc *dsc) {
    unsigned choice = zoom_numeric_choice(rec);
    ZoomReadout view = zoom_readout(choice);
    int top = *(const int16_t *)((const uint8_t *)row + 0x16) + view.y;
    Area area = {view.x, top, view.x + view.width + 4, top + view.height - 1};
    dsc->words[0] = view.font;
    dsc->bytes[0x1c] = 1;
    draw_label(ctx, dsc, &area, view.text);
    if (choice) {
        area.x1 = (int16_t)zoom_suffix_x(&view);
        area.x2 = area.x1 + ZOOM_MM_WIDTH + 4;
        area.y1 += ZOOM_MM_Y - ZOOM_FOCAL_Y;
        area.y2 = area.y1 + ZOOM_MM_HEIGHT - 1;
        dsc->words[0] = FONT_ZOOM_BOLD;
        draw_label(ctx, dsc, &area, "mm");
    }
}

static int restore_widget_label_geometry(void *row, int is_ext) {
    if (!row || lv_obj_get_child_cnt(row) < 14) return 0;
    lv_obj_set_hidden(lv_obj_get_child(row, 2), 0);
    lv_obj_set_hidden(lv_obj_get_child(row, 3), 0);
    void *lbl_main = lv_obj_get_child(row, 4);
    void *lbl_suf = lv_obj_get_child(row, 7);
    lv_obj_set_pos_align(lbl_main, 17, 0, 9);
    lv_obj_set_pos_align(lbl_suf, is_ext ? 216 : 210, is_ext ? 31 : 30, 1);
    lv_obj_set_local_prop(lbl_main, 0x55, WHITE, 0);
    lv_obj_set_local_prop(lbl_suf, 0x55, WHITE, 0);
    return 1;
}

static void restore_native_row_power(unsigned row_idx) {
    void *row = ((void *volatile *)0x200019ec)[row_idx];
    if (!restore_widget_label_geometry(row, 0)) return;
    uint8_t *slot = (uint8_t *)0x200019e8 + 28 * row_idx;
    void **w = (void **)(slot + 0x54);
    void *slider = *(void **)(slot + 0x64);
    void *bar = *(void **)(slot + 0x68);
    uint8_t mode = MEM8(0x20000afa + row_idx);

    set_row_adjust_buttons_hidden(row, mode > 1);
    if (mode == 0) {
        /* TTL */
        lv_obj_set_local_prop(w[0], 0x55, 0x07e0, 0);
        lv_obj_set_local_prop(w[3], 0x55, 0x07e0, 0);
        format_native_power(row_idx, 0x080300f8, (void *)(0x20000b26 + row_idx));
        int fec_bar = NATIVE(int (*)(unsigned), 0x08017490)(MEM8(0x20000b26 + row_idx));
        set_bar_range_and_value(bar, 18, fec_bar);
        set_bar_range_and_value(slider, 18, MEM8(0x20000e20 + row_idx));
    } else if (mode == 1) {
        /* Manual */
        refresh_native_row_text(row_idx);
        sync_native_row_bar(row_idx);
    } else {
        /* OFF */
        uint8_t off_val = 0xff;
        format_native_power(row_idx, 0x08020010, &off_val);
        int cap = active_cap();
        set_bar_range_and_value(bar, cap, 0);
        set_bar_range_and_value(slider, cap, 0);
    }
    if (bar) set_bar_color(bar, zoom_bar_color(row));
}

void zoom_refresh_view(void) {
    void *root = PTR(0x200019e8);
    if (!master() || !root) return;
    int zoom = STATE->page == ZOOM;
    for (unsigned i = 0; i < 4; ++i) {
        if (zoom) zoom_refresh_native_row(i, 1);
        else restore_native_row_power(i);
    }
    for (unsigned i = 0; i < 17; ++i) {
        uint8_t *rec = NATIVE(uint8_t *(*)(unsigned), 0x0809da5e)(i);
        if (!rec || !*(void **)(rec + 0x28)) continue;
        if (zoom) zoom_apply_ext_row(rec, 1);
        else restore_widget_label_geometry(*(void **)rec, 1);
    }
    if (!zoom) {
        /* The stock Gr badge refresh reapplies OFF and local-M styles. */
        NATIVE(void (*)(void), 0x08024fd0)();
        NATIVE(void (*)(void), 0x0809dab4)();
    }
    invalidate(root);
}

static void draw_step(void *ctx) {
    fill(ctx, (Area){0, 0, WIDTH-1, HEIGHT-1}, 0, 0);
    button(ctx, step_back_bounds(), "Back", 0);
    unsigned step = step_index();
    unsigned increment = MEM8(0x20000115) != 0;
    for (unsigned i = 0; i < 4; ++i) {
        button(ctx, step_btn_bounds(1, i), min_power[i], i == step);
    }
    for (unsigned i = 0; i < 2; ++i) {
        button(ctx, step_btn_bounds(0, i), increments[i], i == increment);
    }
}

static int step_bounds(Area *a) {
    if (!master()) {
        uint8_t scene = MEM8(0x20000be3);
        uint8_t rf = MEM8(0x20000828);
        if (MEM8(0x20000db4) || MEM8(0x20000bdd) || MEM8(0x20000bde) ||
            PTR(0x1000ffbc) || !((scene == 0 && rf == 0) || (scene == 2 && rf == 4)))
            return 0;
        if (a) *a = (Area){224, 2, 272, 26};
        return 1;
    }
    void *drawer = PTR(0x20000c88);
    void *shoot = PTR(0x1000ff88);
    if (!MEM8(0x20000db4) || !shoot || !drawer ||
        !lv_obj_is_valid(shoot) ||
        *(void **)((uint8_t *)shoot+4) != drawer) return 0;
    if (a) {
        *a = *(const Area *)((const uint8_t *)shoot+0x14);
        a->x2 += 155;
        a->x1 += 155;
    }
    return 1;
}

static void set_drawer_step_focus(int selected) {
    int was_selected = (STATE->flags & ZF_DRAWER_STEP) != 0;
    if (was_selected == selected) return;
    void *shoot = PTR(0x1000ff88);
    void *group = PTR(0x20001058);
    if (selected) STATE->flags |= ZF_DRAWER_STEP;
    else STATE->flags &= (uint8_t)~ZF_DRAWER_STEP;
    if (lv_obj_is_valid(shoot) && lv_group_get_focused(group) == shoot) {
        if (selected) NATIVE(void (*)(void *, unsigned), 0x0804c138)(shoot, 6U);
        else lv_obj_add_state(shoot, 6U);
    }
    invalidate(PTR(0x20000c88));
}

static Area zoom_back_bounds(void) { return (Area){177, 1, 223, 28}; }

static void draw_step_card(void *ctx, Area area) {
    if (!master()) {
        button(ctx, area, "Step", STATE->lock == OPEN_STEP);
        return;
    }
    uint16_t color = STATE->lock == OPEN_STEP ? 0x4a63 : SHADE;
    fill(ctx, area, color, 8);
    if (STATE->flags & ZF_DRAWER_STEP) {
        fill(ctx, area, WHITE, 8);
        Area inner = {area.x1 + 2, area.y1 + 2, area.x2 - 2, area.y2 - 2};
        fill(ctx, inner, color, 6);
    }
    area.y1 += 17;
    label(ctx, area, "Step", WHITE);
}

static int link_bounds(Area *a) {
    void *drawer = PTR(0x20000c88);
    void *info = PTR(0x20001948);
    if (!master() || !MEM8(0x20000db4) || !info || !drawer ||
        !lv_obj_is_valid(info) ||
        *(void **)((uint8_t *)info + 4) != drawer) return 0;
    if (a) *a = *(const Area *)((const uint8_t *)info + 0x14);
    return 1;
}

#include "link_zh_font.h"

void configure_native_link_card(void) {
    void *card = PTR(0x20001948);
    void *lbl = PTR(0x20001950);
    if (!lv_obj_is_valid(card) || !lv_obj_is_valid(lbl)) return;
    lv_obj_clear_flag(card, 1U);
    lv_obj_clear_flag(lbl, 1U);
    lv_obj_set_bg_color(card, 0x0841U, 0x80U);
    lv_obj_set_local_prop(card, 0x21U, 255U, 0x80U);
    lv_obj_set_local_prop(lbl, 0x55U, 0x73aeU, 0x80U);
    lv_obj_set_local_prop(lbl, 0x56U, 255U, 0x80U);
    lv_obj_set_local_prop(lbl, 0x56U, 255U, 0U);
    if (master()) {
        lv_obj_clear_state(card, 0x80U);
        lv_obj_clear_state(lbl, 0x80U);
        lv_obj_add_flag(card, 2U);
    } else {
        lv_obj_clear_state(card, 0x26U);
        lv_obj_add_state(card, 0x80U);
        lv_obj_add_state(lbl, 0x80U);
        lv_obj_clear_flag(card, 2U);
    }
    int english = MEM8(0x2000152c + MEM8(0x200000d8)) != 0;
    if (english) {
        lv_obj_set_text_font(lbl, 0x08078024U);
        lv_label_set_text(lbl, "Link");
    } else {
        lv_obj_set_text_font(lbl, (uint32_t)(uintptr_t)&link_zh_font);
        lv_label_set_text(lbl, "\xe8\x81\x94\xe8\xb0\x83");
    }
    lv_obj_invalidate(card);
}

enum {
    LINK_F_PANE_TUNE = 1 << 0,
    LINK_F_SCOPE_SEL = 1 << 1,
    LINK_F_VDRAG     = 1 << 2,
    LINK_F_DRAG_REJ  = 1 << 3,
    LINK_F_ANIM      = 1 << 4,
    LINK_F_WAIT_SET  = 1 << 5,
    LINK_F_REVEAL_GR = 1 << 6,
    LINK_F_EXIT_GR   = 1 << 7
};

static uint16_t link_set_tick_get(void) {
    return (uint16_t)STATE->drag_carry & 0x7FFFU;
}

static void link_set_tick_set(uint16_t tick) {
    STATE->drag_carry = (int16_t)(tick & 0x7FFFU);
}

static int link_group_available(unsigned g) {
    if (g == 0) return MEM8(0x200000c9) != 0;
    return g <= 16;
}

static int link_group_can_ttl(unsigned g) {
    uint8_t mount = MEM8(0x200000c9);
    if (g == 0U) return mount != 0U;
    if (g <= 3U) return 1;
    if (g == 4U) return mount == 0U;
    return 0;
}

static int link_group_native_slot(unsigned g) {
    uint8_t mount = MEM8(0x200000c9);
    if (g == 0U) return mount ? 0 : -1;
    if (g <= 4U) return (int)((g - 1U) + mount);
    return -1;
}

static volatile uint8_t *link_group_mode_ptr(unsigned g) {
    if (g == 0) return (volatile uint8_t *)0x20000afa;
    if (g <= 4) return (volatile uint8_t *)(0x20000afa + (g - 1U) + MEM8(0x200000c9));
    return (volatile uint8_t *)(0x1000ffa0 + 2U * (g - 5U));
}

static volatile uint8_t *link_group_power_ptr(unsigned g) {
    if (g == 0) return (volatile uint8_t *)0x1000ff20;
    if (g <= 4) return (volatile uint8_t *)(0x1000ff20 + (g - 1U) + MEM8(0x200000c9));
    return (volatile uint8_t *)(0x1000ffa0 + 2U * (g - 5U) + 1U);
}

static volatile uint8_t *link_group_fec_ptr(unsigned g) {
    int slot = link_group_native_slot(g);
    return slot >= 0 ? (volatile uint8_t *)(0x20000b26 + (unsigned)slot) : NULL;
}

static int fec_raw_to_idx(uint8_t raw) {
    return NATIVE(int (*)(unsigned), 0x08017490)(raw);
}

static uint8_t fec_idx_to_raw(unsigned idx) {
    if (idx > 18U) idx = 9U;
    return MEM8(0x200000de + idx);
}

static int link_ttl_rem_get_from(uint16_t packed, unsigned g) {
    if (g > 4U) return 0;
    int v = (int)((packed >> (g * 3U)) & 7U) - 4;
    return (v < -2 || v > 1) ? 0 : v;
}

static void link_ttl_rem_set_to(uint16_t *packed, unsigned g, int rem) {
    if (g > 4U) return;
    unsigned shift = g * 3U;
    uint16_t clear_mask = (uint16_t)~(7U << shift);
    *packed = (uint16_t)((*packed & clear_mask) | (((uint16_t)(rem + 4) & 7U) << shift));
}

static int link_ttl_rem_get(unsigned g) {
    return link_ttl_rem_get_from(LINK_RESET->ttl_rem, g);
}

static void link_ttl_rem_set(unsigned g, int rem) {
    link_ttl_rem_set_to(&LINK_RESET->ttl_rem, g, rem);
}

static int link_group_selectable(unsigned g) {
    if (!link_group_available(g)) return 0;
    uint8_t mode = *link_group_mode_ptr(g);
    if (mode == 1U) return 1;
    return mode == 0U && link_group_can_ttl(g);
}

static void link_reset_history(int clear_selection) {
    LINK_RESET->changed = 0;
    LINK_RESET->ttl_mask = 0;
    LINK_RESET->ttl_rem = 0;
    LINK_RESET->all_ev_units = 0;
    LINK_RESET->select_ev_units = 0;
    LINK_RESET->select_thirds_only = 0;
    LINK_RESET->base_valid = 0;
    LINK_RESET->base_ttl_mask = 0;
    LINK_RESET->base_ttl_rem = 0;
    if (clear_selection) {
        LINK_RESET->selected_mask = 0;
        LINK_RESET->scope_all = 0;
        LINK_RESET->resume_tune = 0;
    }
}

static int link_group_active_manual(unsigned g);
static int link_group_active_ttl(unsigned g);

static uint32_t link_mask_sanitize(void) {
    uint8_t mount = MEM8(0x200000c9);
    uint32_t raw = LINK_RESET->mount == mount ? LINK_RESET->selected_mask : 0U;
    uint32_t clean = 0U;
    for (unsigned g = 0; g <= 16U; ++g) {
        uint32_t bit = 1U << g;
        if (!(raw & bit) || !link_group_selectable(g)) continue;
        if (LINK_RESET->base_valid & bit) {
            int is_man = link_group_active_manual(g);
            int is_ttl = !is_man && link_group_active_ttl(g);
            if (!is_man && !is_ttl) continue;
            if (is_ttl != ((LINK_RESET->base_ttl_mask & bit) != 0U)) continue;
            uint8_t cur = is_man ? *link_group_power_ptr(g) : *link_group_fec_ptr(g);
            uint8_t expected = (LINK_RESET->select_ev_units != 0) ? LINK_RESET->latest[g] : LINK_RESET->base_raw[g];
            if (cur != expected) continue;
        }
        clean |= bit;
    }
    if (clean != LINK_RESET->selected_mask) {
        uint32_t removed = LINK_RESET->selected_mask & ~clean;
        LINK_RESET->selected_mask = clean;
        LINK_RESET->base_valid &= ~removed;
        LINK_RESET->base_ttl_mask &= (uint8_t)~(removed & 0x1FU);
    }
    return clean;
}

static uint32_t link_mask_get(void) {
    return link_mask_sanitize();
}

static int link_group_active_manual(unsigned g) {
    if (!link_group_available(g)) return 0;
    if (*link_group_mode_ptr(g) != 1U) return 0;
    if (g == 0) return !native_hss_capped(0);
    if (g <= 4) return !native_hss_capped((g - 1U) + MEM8(0x200000c9));
    return 1;
}

static int link_group_active_ttl(unsigned g) {
    return link_group_available(g) && link_group_can_ttl(g) && *link_group_mode_ptr(g) == 0U;
}

static void change_page(unsigned page);
static int swipe_root_visible(void *root);
static void sync_master_bars(void);
static void preset_sync_radio(volatile uint8_t *base);

static void link_sync_radio(uint32_t ttl_mask) {
    for (unsigned g = 0; g <= 4U; ++g) {
        if (!(ttl_mask & (1U << g)) || !link_group_can_ttl(g)) continue;
        int slot = link_group_native_slot(g);
        if (slot < 0 || slot > 4) continue;
        uint8_t fec_raw = MEM8(0x20000b26 + (unsigned)slot);
        MEM8(0x1000ffc0 + 6U * (unsigned)slot + 2U) = fec_raw;
        MEM8(0x20000e20 + (unsigned)slot) = (uint8_t)fec_raw_to_idx(fec_raw);
    }
    if (ttl_mask) NATIVE(void (*)(void), 0x0802a1d4)();
    preset_sync_radio((volatile uint8_t *)0x1000fdc0);
}

static int link_ev_units(int selected) {
    return selected ? LINK_RESET->select_ev_units : LINK_RESET->all_ev_units;
}

static int link_reset_available(void) {
    return LINK_RESET->changed || LINK_RESET->all_ev_units || LINK_RESET->select_ev_units;
}

static int link_units_to_tenths(int units) {
    if (units >= 0) return (units + 1) / 3;
    return -((-units + 1) / 3);
}

static int link_step_manual(uint8_t base_raw, int offset_units, int use_thirds, int cap, int max_slot, uint8_t *out_raw) {
    if ((int)base_raw > cap) return 0;
    if (offset_units == 0) {
        *out_raw = base_raw;
        return 1;
    }
    int nxt;
    if (use_thirds && (offset_units % 10 == 0)) {
        int base_slot = ((cap - (int)base_raw) * 3 + 5) / 10;
        int target_slot = base_slot + (offset_units / 10);
        if (target_slot < 0 || target_slot > max_slot) return 0;
        nxt = cap - third_to_deci(target_slot);
    } else {
        nxt = (int)base_raw - link_units_to_tenths(offset_units);
    }
    if (nxt < 0 || nxt > cap) return 0;
    *out_raw = (uint8_t)nxt;
    return 1;
}

static int link_step_ttl(uint8_t base_raw, int base_rem, int offset_units, int use_thirds, uint8_t *out_raw, int *out_rem) {
    int base_idx = fec_raw_to_idx(base_raw);
    if (base_idx < 0 || base_idx > 18 || fec_idx_to_raw((unsigned)base_idx) != base_raw) return 0;
    if (offset_units == 0) {
        *out_raw = base_raw;
        *out_rem = base_rem;
        return 1;
    }
    int target_idx;
    int rem = 0;
    if (use_thirds && (offset_units % 10 == 0) && base_rem == 0) {
        target_idx = base_idx + (offset_units / 10);
        if (target_idx < 0 || target_idx > 18) return 0;
    } else {
        int nxt_tenths = third_to_deci(base_idx) + base_rem + link_units_to_tenths(offset_units);
        if (nxt_tenths < 0 || nxt_tenths > 60) return 0;
        target_idx = (nxt_tenths * 3 + 5) / 10;
        if (target_idx < 0 || target_idx > 18) return 0;
        rem = nxt_tenths - third_to_deci(target_idx);
    }
    *out_raw = fec_idx_to_raw((unsigned)target_idx);
    *out_rem = rem;
    return 1;
}

static void link_commit_group(unsigned g, int is_ttl, uint8_t cur, uint8_t nxt, int nxt_rem) {
    uint32_t bit = 1U << g;
    int tracked = (LINK_RESET->changed & bit) || (is_ttl && (LINK_RESET->ttl_mask & bit));
    int same_kind = is_ttl ? ((LINK_RESET->ttl_mask & bit) != 0U) : !(LINK_RESET->ttl_mask & bit);
    if (!tracked || !same_kind || cur != LINK_RESET->latest[g])
        LINK_RESET->original[g] = cur;
    if (is_ttl) {
        *link_group_fec_ptr(g) = nxt;
        LINK_RESET->ttl_mask |= (uint8_t)bit;
        link_ttl_rem_set(g, nxt_rem);
    } else {
        *link_group_power_ptr(g) = nxt;
        LINK_RESET->ttl_mask &= (uint8_t)~bit;
    }
    LINK_RESET->latest[g] = nxt;
    if (nxt == LINK_RESET->original[g] && (!is_ttl || nxt_rem == 0))
        LINK_RESET->changed &= ~bit;
    else
        LINK_RESET->changed |= bit;
}

static void link_apply_delta(int selected, int dir) {
    if (dir == 0) return;
    const uint32_t sanitized = link_mask_sanitize();
    const uint32_t picked = selected ? sanitized : 0x1FFFFU;
    uint8_t mount = MEM8(0x200000c9);
    int same_mount = mount == LINK_RESET->mount;
    int thirds = MEM8(0x20000115) != 0;
    int unit_step = thirds ? (dir * 10) : (dir * 3);
    int before = same_mount ? link_ev_units(selected) : 0;
    int after = before + unit_step;
    if (after < -4095 || after > 4095) return;
    int cap = active_cap();
    int max_slot = third_max(cap);
    int sel_units = same_mount ? LINK_RESET->select_ev_units : 0;
    int sel_thirds_only = (same_mount && after != 0)
                          ? (before == 0 ? (thirds != 0) : (LINK_RESET->select_thirds_only && thirds != 0))
                          : 0;
    int all_sel_thirds = same_mount ? (int)LINK_RESET->select_thirds_only : 0;
    uint32_t man_mask = 0;
    uint32_t ttl_mask = 0;
    uint32_t base_update_mask = 0;
    uint32_t base_clear_mask = 0;
    unsigned count = 0;
    uint8_t current[17];
    uint8_t next_val[17];
    int8_t next_rem[5] = {0, 0, 0, 0, 0};
    uint8_t next_base[17];
    int8_t next_base_rem[5] = {0, 0, 0, 0, 0};

    for (unsigned g = 0; g <= 16U; ++g) {
        uint32_t bit = 1U << g;
        if (!(picked & bit)) continue;
        int is_man = link_group_active_manual(g);
        int is_ttl = !is_man && link_group_active_ttl(g);
        if (!is_man && !is_ttl) continue;

        uint8_t cur = is_man ? *link_group_power_ptr(g) : *link_group_fec_ptr(g);
        uint8_t nxt = 0;
        int nxt_rem = 0;
        int has_base = same_mount && (sanitized & bit) && (LINK_RESET->base_valid & bit);
        int base_matches = has_base &&
                           (is_ttl == ((LINK_RESET->base_ttl_mask & bit) != 0U)) &&
                           (cur == (sel_units == 0 ? LINK_RESET->base_raw[g] : LINK_RESET->latest[g]));

        if (selected) {
            int cur_rem = (same_mount && is_ttl && (LINK_RESET->ttl_mask & bit) &&
                           cur == LINK_RESET->latest[g])
                          ? link_ttl_rem_get(g) : 0;
            uint8_t b_raw = base_matches ? LINK_RESET->base_raw[g] : cur;
            int b_rem = (base_matches && is_ttl) ? link_ttl_rem_get_from(LINK_RESET->base_ttl_rem, g) : cur_rem;
            if (!base_matches) {
                next_base[g] = cur;
                if (is_ttl) next_base_rem[g] = (int8_t)cur_rem;
                base_update_mask |= bit;
            }
            int ok = is_man ? link_step_manual(b_raw, after, sel_thirds_only, cap, max_slot, &nxt)
                            : link_step_ttl(b_raw, b_rem, after, sel_thirds_only, &nxt, &nxt_rem);
            if (!ok) return;
        } else {
            if (base_matches) {
                uint8_t b_raw = LINK_RESET->base_raw[g];
                int b_rem = is_ttl ? link_ttl_rem_get_from(LINK_RESET->base_ttl_rem, g) : 0;
                uint8_t nb = 0;
                int nb_rem = 0;
                int ok_base = is_man ? link_step_manual(b_raw, unit_step, thirds, cap, max_slot, &nb)
                                     : link_step_ttl(b_raw, b_rem, unit_step, thirds, &nb, &nb_rem);
                if (!ok_base) return;
                int ok_act = is_man ? link_step_manual(nb, sel_units, all_sel_thirds, cap, max_slot, &nxt)
                                    : link_step_ttl(nb, nb_rem, sel_units, all_sel_thirds, &nxt, &nxt_rem);
                if (!ok_act) return;
                next_base[g] = nb;
                if (is_ttl) next_base_rem[g] = (int8_t)nb_rem;
                base_update_mask |= bit;
            } else {
                if (has_base) base_clear_mask |= bit;
                int cur_rem = (same_mount && is_ttl && (LINK_RESET->ttl_mask & bit) &&
                               cur == LINK_RESET->latest[g])
                              ? link_ttl_rem_get(g) : 0;
                int ok = is_man ? link_step_manual(cur, unit_step, thirds, cap, max_slot, &nxt)
                                : link_step_ttl(cur, cur_rem, unit_step, thirds, &nxt, &nxt_rem);
                if (!ok) return;
            }
        }
        current[g] = cur;
        next_val[g] = nxt;
        if (is_ttl) {
            next_rem[g] = (int8_t)nxt_rem;
            ttl_mask |= bit;
        } else {
            man_mask |= bit;
        }
        ++count;
    }
    if (count < 1U) return;
    for (unsigned g = 0; g <= 16U; ++g) {
        uint32_t bit = 1U << g;
        if (man_mask & bit) {
            if (!link_group_active_manual(g) || *link_group_power_ptr(g) != current[g]) return;
        } else if (ttl_mask & bit) {
            if (!link_group_active_ttl(g) || *link_group_fec_ptr(g) != current[g]) return;
        }
    }
    if (!same_mount) {
        link_reset_history(1);
        LINK_RESET->mount = mount;
    }
    if (base_clear_mask) {
        LINK_RESET->base_valid &= ~base_clear_mask;
        LINK_RESET->base_ttl_mask &= (uint8_t)~(base_clear_mask & 0x1FU);
    }
    for (unsigned g = 0; g <= 16U; ++g) {
        uint32_t bit = 1U << g;
        if (!((man_mask | ttl_mask) & bit)) continue;
        int is_ttl = (ttl_mask & bit) != 0U;
        if (base_update_mask & bit) {
            LINK_RESET->base_raw[g] = next_base[g];
            LINK_RESET->base_valid |= bit;
            if (is_ttl) {
                LINK_RESET->base_ttl_mask |= (uint8_t)bit;
                link_ttl_rem_set_to(&LINK_RESET->base_ttl_rem, g, next_base_rem[g]);
            } else {
                LINK_RESET->base_ttl_mask &= (uint8_t)~bit;
            }
        }
        link_commit_group(g, is_ttl, current[g], next_val[g], is_ttl ? next_rem[g] : 0);
    }
    if (selected) {
        LINK_RESET->select_ev_units = (int16_t)after;
        LINK_RESET->select_thirds_only = (uint32_t)(sel_thirds_only != 0);
    } else {
        LINK_RESET->all_ev_units = after;
    }
    link_sync_radio(ttl_mask);
    invalidate(top_layer());
}

static void link_reset(void) {
    if (!link_reset_available()) return;
    uint32_t ttl_restored = 0;
    int man_restored = 0;
    int cap = active_cap();
    if (master() && LINK_RESET->mount == MEM8(0x200000c9)) {
        for (unsigned g = 0; g <= 16U; ++g) {
            uint32_t bit = 1U << g;
            if (!(LINK_RESET->changed & bit)) continue;
            if (g <= 4U && (LINK_RESET->ttl_mask & bit)) {
                if (!link_group_active_ttl(g)) continue;
                volatile uint8_t *fec = link_group_fec_ptr(g);
                uint8_t orig = LINK_RESET->original[g];
                if (*fec != LINK_RESET->latest[g]) continue;
                int orig_idx = fec_raw_to_idx(orig);
                if (orig_idx < 0 || orig_idx > 18 || fec_idx_to_raw((unsigned)orig_idx) != orig) continue;
                *fec = orig;
                ttl_restored |= bit;
            } else {
                if (!link_group_active_manual(g) || LINK_RESET->original[g] > cap) continue;
                volatile uint8_t *power = link_group_power_ptr(g);
                if (*power != LINK_RESET->latest[g]) continue;
                *power = LINK_RESET->original[g];
                man_restored = 1;
            }
        }
    }
    link_reset_history(0);
    if (ttl_restored || man_restored) link_sync_radio(ttl_restored);
    invalidate(top_layer());
}

static void link_apply_commit(void) {
    int sel_scope = (STATE->drag_flags & LINK_F_SCOPE_SEL) != 0;
    if (link_ev_units(sel_scope) == 0) return;
    uint8_t mount = MEM8(0x200000c9);
    int same_mount = (LINK_RESET->mount == mount);
    int cap = active_cap();
    int max_slot = (cap * 3 + 5) / 10;

    if (!sel_scope) {
        int has_sel = (LINK_RESET->select_ev_units != 0);
        (void)link_mask_get();
        LINK_RESET->all_ev_units = 0;
        if (same_mount) {
            for (unsigned g = 0; g <= 16U; ++g) {
                uint32_t bit = 1U << g;
                if (!(LINK_RESET->changed & bit)) continue;
                if (has_sel && (LINK_RESET->base_valid & bit)) {
                    int is_ttl = (g <= 4U && (LINK_RESET->base_ttl_mask & bit) != 0U);
                    if (is_ttl) {
                        uint8_t base_raw = LINK_RESET->base_raw[g];
                        int base_idx = fec_raw_to_idx(base_raw);
                        if (link_group_active_ttl(g) && *link_group_fec_ptr(g) == LINK_RESET->latest[g] &&
                            base_idx >= 0 && base_idx <= 18 && fec_idx_to_raw((unsigned)base_idx) == base_raw) {
                            LINK_RESET->original[g] = base_raw;
                            if (LINK_RESET->original[g] == LINK_RESET->latest[g] &&
                                (!(LINK_RESET->ttl_mask & bit) || link_ttl_rem_get(g) == link_ttl_rem_get_from(LINK_RESET->base_ttl_rem, g))) {
                                LINK_RESET->changed &= ~bit;
                            }
                        } else {
                            LINK_RESET->changed &= ~bit;
                        }
                    } else if (link_group_active_manual(g) && *link_group_power_ptr(g) == LINK_RESET->latest[g] && LINK_RESET->base_raw[g] <= cap) {
                        LINK_RESET->original[g] = LINK_RESET->base_raw[g];
                        if (LINK_RESET->original[g] == LINK_RESET->latest[g]) {
                            LINK_RESET->changed &= ~bit;
                        }
                    } else {
                        LINK_RESET->changed &= ~bit;
                    }
                } else {
                    LINK_RESET->changed &= ~bit;
                }
            }
        }
    } else {
        int old_sel_units = LINK_RESET->select_ev_units;
        int old_sel_thirds = (int)LINK_RESET->select_thirds_only;
        uint32_t sel_mask = link_mask_get();
        int has_all = (LINK_RESET->all_ev_units != 0);
        if (same_mount) {
            for (unsigned g = 0; g <= 16U; ++g) {
                uint32_t bit = 1U << g;
                if (!(sel_mask & bit)) continue;
                int is_man = link_group_active_manual(g);
                int is_ttl = !is_man && link_group_active_ttl(g);
                if (!is_man && !is_ttl) continue;
                uint8_t cur = is_man ? *link_group_power_ptr(g) : *link_group_fec_ptr(g);
                if ((LINK_RESET->base_valid & bit) && (is_ttl != ((LINK_RESET->base_ttl_mask & bit) != 0U) || cur != LINK_RESET->latest[g])) continue;
                if (is_man && cur > cap) continue;

                LINK_RESET->base_valid |= bit;
                LINK_RESET->base_raw[g] = cur;
                if (is_ttl) {
                    LINK_RESET->base_ttl_mask |= (uint8_t)bit;
                    int cur_rem = (LINK_RESET->ttl_mask & bit) ? link_ttl_rem_get(g) : 0;
                    link_ttl_rem_set_to(&LINK_RESET->base_ttl_rem, g, cur_rem);
                } else {
                    LINK_RESET->base_ttl_mask &= (uint8_t)~(bit & 0x1FU);
                    link_ttl_rem_set_to(&LINK_RESET->base_ttl_rem, g, 0);
                }

                if (!has_all) {
                    LINK_RESET->original[g] = cur;
                    LINK_RESET->changed &= ~bit;
                } else if (LINK_RESET->changed & bit) {
                    uint8_t new_orig = cur;
                    int ok = 0;
                    if (is_ttl && (LINK_RESET->ttl_mask & bit)) {
                        int orig_rem = 0;
                        ok = link_step_ttl(LINK_RESET->original[g], 0, old_sel_units, old_sel_thirds, &new_orig, &orig_rem);
                    } else if (is_man && !(LINK_RESET->ttl_mask & bit)) {
                        ok = link_step_manual(LINK_RESET->original[g], old_sel_units, old_sel_thirds, cap, max_slot, &new_orig);
                    }
                    if (ok) {
                        LINK_RESET->original[g] = new_orig;
                    } else {
                        LINK_RESET->original[g] = cur;
                        LINK_RESET->changed &= ~bit;
                    }
                }
            }
        }
        LINK_RESET->select_ev_units = 0;
        LINK_RESET->select_thirds_only = 0;
    }
    invalidate(top_layer());
}

static void link_ev_text(char *text, int selected) {
    unsigned pos = 0;
    int units = link_ev_units(selected);
    int tenths = (magnitude(units) + 1) / 3;
    if (units < 0) tenths = -tenths;
    text[pos++] = tenths < 0 ? '-' : '+';
    unsigned abs_value = (unsigned)magnitude(tenths);
    unsigned whole = abs_value / 10;
    unsigned place = 1;
    while (whole / place >= 10) place *= 10;
    for (; place; place /= 10) text[pos++] = (char)('0' + (whole / place) % 10);
    text[pos++] = '.';
    text[pos++] = (char)('0' + abs_value % 10);
    text[pos] = 0;
}

static const char group_names[][2] = {
    "M", "A", "B", "C", "D", "E", "F", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9"
};

static Area link_shift_area(Area a, int dy) {
    return (Area){a.x1, (int16_t)(a.y1 + dy), a.x2, (int16_t)(a.y2 + dy)};
}

static int link_area_visible(Area a) {
    return a.y2 >= 0 && a.y1 < HEIGHT;
}

static Area link_btn_bounds(unsigned id) {
    if (id < 18U) {
        unsigned r = id / 6U, c = id % 6U;
        int16_t cw = (int16_t)((WIDTH - 4) / 6);
        int16_t x1 = (int16_t)(2 + (int16_t)c * cw);
        int16_t y1 = (int16_t)(4 + (int16_t)r * 42);
        return (Area){x1, y1, (int16_t)(x1 + cw - 3), (int16_t)(y1 + 39)};
    }
    if (id == 18U) return (Area){8, 134, 224, 166};                     /* Tune down */
    if (id == 19U) return (Area){0, 36, 159, 75};                       /* Header All touch */
    if (id == 20U) return (Area){160, 36, 319, 75};                     /* Header Select touch */
    if (id == 21U) return (Area){0, 130, 159, 171};                     /* Scope - touch */
    if (id == 22U) return (Area){160, 130, 319, 171};                   /* Scope + touch */
    if (id == 23U) return (Area){64, 4, 255, 31};                       /* Groups touch */
    if (id == 24U) return (Area){232, 134, (int16_t)(WIDTH - 9), 166};  /* Groups Undo */
    if (id == 25U) return (Area){10, 4, 57, 31};                        /* Tune Undo touch */
    if (id == 26U) return (Area){262, 4, 309, 31};                      /* Tune Back touch */
    if (id == 27U) return (Area){222, 91, 317, 114};                    /* Tune Apply touch (96x24) */
    return (Area){166, 6, (int16_t)(WIDTH - 9), 38};
}

static Area link_visual_bounds(unsigned id) {
    if (id == 19U) return (Area){10, 42, 153, 73};                      /* Header All visual */
    if (id == 20U) return (Area){166, 42, 309, 73};                     /* Header Select visual */
    if (id == 21U) return (Area){10, 132, 153, 163};                    /* Scope - visual */
    if (id == 22U) return (Area){166, 132, 309, 163};                   /* Scope + visual */
    return link_btn_bounds(id);
}

static int link_is_step_btn(unsigned id) {
    return id == 21U || id == 22U;
}

static void draw_link_frame(void *ctx, Area box, uint16_t border, unsigned radius) {
    fill(ctx, box, border, radius);
    Area inner = {box.x1 + 1, box.y1 + 1, box.x2 - 1, box.y2 - 1};
    fill(ctx, inner, SHADE, radius - 1);
}

static void draw_link_focus_mark(void *ctx, Area box) {
    fill(ctx, (Area){box.x1 + 12, box.y2 - 3, box.x2 - 12, box.y2 - 2}, WHITE, 0);
}

static void draw_scope_header(void *ctx, unsigned id, int dy, const char *name, int selected) {
    Area box = link_shift_area(link_visual_bounds(id), dy);
    if (!link_area_visible(box)) return;
    draw_link_frame(ctx, box, selected ? YELLOW : 0x39e8U, 7);
    box.y1 += 2;
    label_font(ctx, box, name, selected ? YELLOW : 0xb597U, 0x08078024U);
}

static void draw_link_apply_button(void *ctx, Area box, int available) {
    int pressed = available && STATE->pressed && STATE->zoom_target == 27U;
    uint16_t border = pressed ? YELLOW : (available ? 0xb597U : 0x39e8U);
    uint16_t color = pressed ? YELLOW : (available ? WHITE : GRAY);
    draw_link_frame(ctx, box, border, 7);
    label_font(ctx, box, "Apply", color, 0x0806ac48U);
}

static void draw_link_reset_button(void *ctx, Area box, int available) {
    static const uint16_t arrow[16] = {0x0000, 0x0000, 0x07cc, 0x0fec, 0x183c, 0x301c, 0x600c, 0x60fc, 0x60fc, 0x6000, 0x6000, 0x3018, 0x1830, 0x0fe0, 0x07c0, 0x0000};
    const int x0 = box.x1 + (box.x2 - box.x1 - 15) / 2;
    const int y0 = box.y1 + (box.y2 - box.y1 - 15) / 2;
    const uint16_t color = available ? WHITE : GRAY;
    fill(ctx, box, SHADE, 8);
    for (unsigned y = 0; y < 16; ++y) {
        unsigned bits = arrow[y];
        while (bits) {
            unsigned from = (unsigned)__builtin_ctz(bits);
            unsigned to = (unsigned)__builtin_ctz(~(bits >> from)) + from;
            fill(ctx, (Area){x0 + (int)from, y0 + (int)y, x0 + (int)to - 1, y0 + (int)y}, color, 0);
            bits &= ~((1U << to) - 1U);
        }
    }
}

static void draw_link_pane_button(void *ctx, Area box, int down) {
    const int english = MEM8(0x2000152c + MEM8(0x200000d8)) == 1;
    const char *text = down ? (english ? "Power" : "\xe5\x8a\x9f\xe7\x8e\x87")
                            : (english ? "Groups" : "\xe9\x80\x89\xe7\xbb\x84");
    const uint32_t font = english ? 0x080651ac : (down ? 0x080651ac : 0x080679f0);
    const int cx = box.x1 + (box.x2 - box.x1) / 2;
    const int cy = box.y1 + (box.y2 - box.y1) / 2;
    const int tip_x = cx + (english ? 36 : 24);
    fill(ctx, box, SHADE, 8);
    label_font(ctx, (Area){box.x1, box.y1 + (down ? 8 : 6), box.x2 - 16, box.y2}, text, WHITE, font);
    for (int n = 0; n < 5; ++n) {
        int y = cy + (down ? n - 2 : 2 - n);
        fill(ctx, (Area){tip_x - 4 + n, y, tip_x - 3 + n, y}, WHITE, 0);
        fill(ctx, (Area){tip_x + 3 - n, y, tip_x + 4 - n, y}, WHITE, 0);
    }
}

/* Scroll the native outer container at explicit page boundaries. Its scroll-end
 * handler owns DB4/DB5 and restores the matching native input group. */
static void link_scroll_drawer(int y) {
    void *outer = PTR(0x20001854);
    if (lv_obj_is_valid(outer))
        NATIVE(void (*)(void *, int, int), 0x0804f844)(outer, y, 0);
}

/* The OEM encoder stores its sampled SET level at 0x20001044. A press
 * already owned by another page must finish before the new page can act. */
__attribute__((noinline))
static void wheel_page_boundary(void) {
    if (MEM8(0x20001044) || (STATE->flags & (ZF_STEP_SET | ZF_SET_DOWN | ZF_DRAWER_SET)))
        LINK_RESET->reserved_bits |= 2U;
    *(volatile int *)0x20000094 = 0;
    STATE->flags &= (uint8_t)~(ZF_STEP_SET | ZF_SET_DOWN | ZF_SET_LONG | ZF_DRAWER_SET);
}

static void link_show_pane(int tune) {
    STATE->drag_flags = (uint8_t)((STATE->drag_flags & ~(LINK_F_PANE_TUNE | LINK_F_ANIM)) |
                                  (tune ? LINK_F_PANE_TUNE : 0U));
    STATE->power_tap_focus = (uint8_t)(tune ? HEIGHT : 0);
    wheel_page_boundary();
    invalidate(top_layer());
}

#if SELECTIVE_RADIO_ENABLE
/* The cursor is independent of the tested set. One pass orders only live groups. */
static void focus_cursor_move(int delta) {
    uint8_t groups[17];
    int count = 0, position = 0;
    uint32_t available = 0;
    for (unsigned group = 0; group < 17U; ++group) {
        if (!link_group_selectable(group)) continue;
        available |= 1U << group;
        if (group == FOCUS_STATE->cursor) position = count;
        groups[count++] = (uint8_t)group;
    }
    if (count) {
        position = (position + delta % count + count) % count;
        FOCUS_STATE->cursor = groups[position];
    } else {
        FOCUS_STATE->cursor = ZOOM_NONE;
    }
    FOCUS_STATE->mask &= available;
    selective_radio_set_mask(FOCUS_STATE->mask);
}

static void focus_mask_sanitize(void) {
    uint8_t mount = MEM8(0x200000c9);
    if (FOCUS_STATE->mount != mount) {
        FOCUS_STATE->mount = mount;
        FOCUS_STATE->mask = 0;
        FOCUS_STATE->cursor = 0;
    }
    focus_cursor_move(0);
}

static void focus_toggle(unsigned group) {
    FOCUS_STATE->cursor = (uint8_t)group;
    FOCUS_STATE->mask ^= 1U << group;
    selective_radio_set_mask(FOCUS_STATE->mask);
    invalidate(top_layer());
}

static void draw_focus(void *ctx) {
    fill(ctx, (Area){0, 0, WIDTH - 1, HEIGHT - 1}, 0, 0);
    focus_mask_sanitize();
    for (unsigned i = 0; i < 18U; ++i) {
        Area b = link_btn_bounds(i);
        if (i == 17U) {
            fill(ctx, b, SHADE, 8);
            draw_u_arrow(ctx, b, 0);
        } else if (!link_group_selectable(i)) {
            fill(ctx, b, SHADE, 8);
            label(ctx, (Area){b.x1, (int16_t)(b.y1 + 9), b.x2, b.y2}, group_names[i], GRAY);
        } else {
            int sel = (int)((FOCUS_STATE->mask >> i) & 1U);
            Area inset = b;
            if (i == FOCUS_STATE->cursor) {
                fill(ctx, b, WHITE, 8);
                inset.x1 += 2; inset.y1 += 2; inset.x2 -= 2; inset.y2 -= 2;
            }
            fill(ctx, inset, sel ? 0x39a4 : SHADE, i == FOCUS_STATE->cursor ? 6 : 8);
            uint16_t color = sel ? YELLOW : WHITE;
            fill(ctx, (Area){(int16_t)(b.x2 - 8), (int16_t)(b.y1 + 4), (int16_t)(b.x2 - 4), (int16_t)(b.y1 + 8)}, color, 2);
            label(ctx, (Area){b.x1, (int16_t)(b.y1 + 9), b.x2, b.y2}, group_names[i], color);
        }
    }
    if (selective_radio_is_busy()) {
        fill(ctx, (Area){WIDTH - 14, 4, WIDTH - 6, 12}, YELLOW, 4);
    }
}
#endif

static void draw_link(void *ctx) {
    int y_off = (int)STATE->power_tap_focus;
    int visible_height = HEIGHT;
    if (STATE->drag_flags & LINK_F_REVEAL_GR) {
        visible_height -= y_off;
        y_off += HEIGHT;
    }
    if (visible_height > 0)
        fill(ctx, (Area){0, 0, WIDTH - 1, visible_height - 1}, 0, 0);

    /* Top pane: Groups (translated by -y_off) */
    int top_dy = -y_off;
    if (top_dy > -HEIGHT && top_dy < HEIGHT) {
        uint32_t mask = link_mask_get();
        unsigned focus = STATE->drag_vel;
        for (unsigned i = 0; i < 18U; ++i) {
            Area b = link_shift_area(link_btn_bounds(i), top_dy);
            if (!link_area_visible(b)) continue;
            if (i == 17U) {
                fill(ctx, b, SHADE, 8);
                draw_u_arrow(ctx, b, 0);
            } else if (!(link_group_active_manual(i) || link_group_active_ttl(i))) {
                fill(ctx, b, SHADE, 8);
                label(ctx, (Area){b.x1, (int16_t)(b.y1 + 9), b.x2, b.y2}, group_names[i], GRAY);
            } else {
                int sel = (mask & (1U << i)) != 0;
                if (sel) {
                    draw_link_frame(ctx, b, YELLOW, 8);
                } else {
                    fill(ctx, b, SHADE, 8);
                }
                label(ctx, (Area){b.x1, (int16_t)(b.y1 + 9), b.x2, b.y2}, group_names[i], sel ? YELLOW : WHITE);
                fill(ctx, (Area){(int16_t)(b.x2 - 8), (int16_t)(b.y1 + 5), (int16_t)(b.x2 - 4), (int16_t)(b.y1 + 9)}, sel ? YELLOW : 0xb597U, 2);
            }
            if (focus == i) {
                draw_link_focus_mark(ctx, b);
            }
        }
        Area tune_b = link_shift_area(link_btn_bounds(18U), top_dy);
        if (link_area_visible(tune_b)) {
            draw_link_pane_button(ctx, tune_b, 1);
            if (STATE->drag_vel == 18U) {
                draw_link_focus_mark(ctx, tune_b);
            }
        }
        Area undo_top_b = link_shift_area(link_btn_bounds(24U), top_dy);
        if (link_area_visible(undo_top_b)) {
            draw_link_reset_button(ctx, undo_top_b, link_mask_get() != 0);
            if (STATE->drag_vel == 19U) {
                draw_link_focus_mark(ctx, undo_top_b);
            }
        }
    }

    /* Bottom pane: Tune (translated by HEIGHT - y_off) */
    int bot_dy = HEIGHT - y_off;
    if (bot_dy > -HEIGHT && bot_dy < HEIGHT) {
        int sel_scope = (STATE->drag_flags & LINK_F_SCOPE_SEL) != 0;
        draw_scope_header(ctx, 19U, bot_dy, "All", !sel_scope);
        draw_scope_header(ctx, 20U, bot_dy, "Select", sel_scope);
        Area b_top = link_shift_area(link_visual_bounds(19U), bot_dy);
        Area b_bot = link_shift_area(link_visual_bounds(21U), bot_dy);
        int center_y = (b_top.y2 + b_bot.y1) / 2;
        int label_y1 = center_y - 17;
        Area ev_box = {0, (int16_t)label_y1, (int16_t)(WIDTH - 1), (int16_t)(label_y1 + 35)};
        if (link_area_visible(ev_box)) {
            char text[16];
            link_ev_text(text, sel_scope);
            int digits_w = 0;
            for (const char *p = text + 1; *p; ++p) {
                digits_w += (*p == '.') ? 13 : 27;
            }
            uint32_t ev_font = 0x0807bee4U;
            int ev_y1 = label_y1;
            if (digits_w > 94) {
                ev_font = 0x08078024U;
                ev_y1 = center_y - 15;
                digits_w = 0;
                for (const char *p = text + 1; *p; ++p) {
                    digits_w += (*p == '.') ? 7 : 16;
                }
            }
            const int sign_w = 17;
            const int sign_gap = 6;
            int total_w = sign_w + sign_gap + digits_w;
            int x0 = (WIDTH - total_w) / 2;
            fill(ctx, (Area){(int16_t)x0, (int16_t)(center_y - 2), (int16_t)(x0 + sign_w - 1), (int16_t)(center_y + 2)}, WHITE, 0);
            if (text[0] == '+') {
                int vx = x0 + (sign_w - 5) / 2;
                fill(ctx, (Area){(int16_t)vx, (int16_t)(center_y - 8), (int16_t)(vx + 4), (int16_t)(center_y + 8)}, WHITE, 0);
            }
            int digits_x = x0 + sign_w + sign_gap;
            label_font(ctx, (Area){(int16_t)(digits_x - 16), (int16_t)ev_y1, (int16_t)(digits_x + digits_w + 15), (int16_t)(ev_y1 + 35)}, text + 1, WHITE, ev_font);
        }
        static const uint8_t step_ids[2] = {21U, 22U};
        static const char *const step_lbls[2] = {"-", "+"};
        for (unsigned i = 0U; i < 2U; ++i) {
            Area sb = link_shift_area(link_visual_bounds(step_ids[i]), bot_dy);
            if (link_area_visible(sb)) {
                int pressed = STATE->pressed && STATE->zoom_target == step_ids[i];
                if (pressed) {
                    draw_link_frame(ctx, sb, YELLOW, 7);
                } else {
                    fill(ctx, sb, SHADE, 7);
                }
                label_font(ctx, (Area){sb.x1, (int16_t)(sb.y1 + 2), sb.x2, sb.y2}, step_lbls[i], pressed ? YELLOW : WHITE, 0x08078024U);
            }
        }
        Area grp_b = link_shift_area(link_visual_bounds(23U), bot_dy);
        if (link_area_visible(grp_b)) {
            draw_link_pane_button(ctx, grp_b, 0);
        }
        Area undo_bot_b = link_shift_area(link_visual_bounds(25U), bot_dy);
        if (link_area_visible(undo_bot_b)) {
            draw_link_reset_button(ctx, undo_bot_b, link_reset_available());
        }
        Area apply_bot_b = link_shift_area(link_visual_bounds(27U), bot_dy);
        if (link_area_visible(apply_bot_b)) {
            draw_link_apply_button(ctx, apply_bot_b, link_ev_units(sel_scope) != 0);
        }
        Area back_bot_b = link_shift_area(link_visual_bounds(26U), bot_dy);
        if (link_area_visible(back_bot_b)) {
            fill(ctx, back_bot_b, SHADE, 8);
            draw_u_arrow(ctx, back_bot_b, 0);
        }
    }
}

static void link_deselect_group(unsigned g, uint32_t *ttl_sync_mask, int *man_sync) {
    uint32_t bit = 1U << g;
    LINK_RESET->selected_mask &= ~bit;
    uint8_t mount = MEM8(0x200000c9);
    if (LINK_RESET->mount == mount && (LINK_RESET->base_valid & bit)) {
        int is_ttl = (LINK_RESET->base_ttl_mask & bit) != 0U;
        uint8_t base_raw = LINK_RESET->base_raw[g];
        int base_rem = is_ttl ? link_ttl_rem_get_from(LINK_RESET->base_ttl_rem, g) : 0;
        int sel_units = LINK_RESET->select_ev_units;
        if (is_ttl) {
            if (link_group_active_ttl(g)) {
                volatile uint8_t *fec = link_group_fec_ptr(g);
                uint8_t cur = *fec;
                int expected = cur == (sel_units == 0 ? base_raw : LINK_RESET->latest[g]);
                int idx = fec_raw_to_idx(base_raw);
                int cur_rem = (LINK_RESET->ttl_mask & bit) ? link_ttl_rem_get(g) : 0;
                int changes = (cur != base_raw) || (cur_rem != base_rem);
                if (expected && changes && idx >= 0 && idx <= 18 && fec_idx_to_raw((unsigned)idx) == base_raw) {
                    link_commit_group(g, 1, cur, base_raw, base_rem);
                    *ttl_sync_mask |= bit;
                }
            }
        } else {
            if (link_group_active_manual(g)) {
                volatile uint8_t *power = link_group_power_ptr(g);
                uint8_t cur = *power;
                int expected = cur == (sel_units == 0 ? base_raw : LINK_RESET->latest[g]);
                int cap = active_cap();
                if (expected && cur != base_raw && (int)base_raw <= cap) {
                    link_commit_group(g, 0, cur, base_raw, 0);
                    *man_sync = 1;
                }
            }
        }
    }
    LINK_RESET->base_valid &= ~bit;
    LINK_RESET->base_ttl_mask &= (uint8_t)~(bit & 0x1FU);
}

static void link_select_toggle(unsigned g) {
    if (!link_group_selectable(g)) return;
    uint32_t mask = link_mask_get();
    uint32_t bit = 1U << g;
    if (mask & bit) {
        uint32_t ttl_sync = 0U;
        int man_sync = 0;
        link_deselect_group(g, &ttl_sync, &man_sync);
        if (ttl_sync || man_sync) link_sync_radio(ttl_sync);
        invalidate(top_layer());
        return;
    }

    int is_man = link_group_active_manual(g);
    int is_ttl = !is_man && link_group_active_ttl(g);
    if (!is_man && !is_ttl) return;

    uint8_t mount = MEM8(0x200000c9);
    int same_mount = (mount == LINK_RESET->mount);
    int sel_units = same_mount ? LINK_RESET->select_ev_units : 0;
    int sel_thirds = same_mount ? (int)LINK_RESET->select_thirds_only : 0;
    int cap = active_cap();
    int max_slot = third_max(cap);
    uint8_t cur = is_man ? *link_group_power_ptr(g) : *link_group_fec_ptr(g);
    int cur_rem = (same_mount && is_ttl && (LINK_RESET->ttl_mask & bit) &&
                   cur == LINK_RESET->latest[g])
                  ? link_ttl_rem_get(g) : 0;
    uint8_t nxt = 0;
    int nxt_rem = 0;
    int ok = is_man ? link_step_manual(cur, sel_units, sel_thirds, cap, max_slot, &nxt)
                    : link_step_ttl(cur, cur_rem, sel_units, sel_thirds, &nxt, &nxt_rem);
    if (!ok) return;

    if (!same_mount) {
        link_reset_history(1);
        LINK_RESET->mount = mount;
    }
    LINK_RESET->base_raw[g] = cur;
    LINK_RESET->base_valid |= bit;
    if (is_ttl) {
        LINK_RESET->base_ttl_mask |= (uint8_t)bit;
        link_ttl_rem_set_to(&LINK_RESET->base_ttl_rem, g, cur_rem);
    } else {
        LINK_RESET->base_ttl_mask &= (uint8_t)~bit;
    }
    LINK_RESET->selected_mask |= bit;
    if (sel_units != 0) {
        link_commit_group(g, is_ttl, cur, nxt, nxt_rem);
        link_sync_radio(is_ttl ? bit : 0U);
    }
    invalidate(top_layer());
}

static void link_select_clear(void) {
    uint32_t mask = link_mask_get();
    if (!mask) return;
    uint32_t ttl_sync = 0U;
    int man_sync = 0;
    for (unsigned g = 0; g <= 16U; ++g) {
        if (mask & (1U << g)) link_deselect_group(g, &ttl_sync, &man_sync);
    }
    if (ttl_sync || man_sync) link_sync_radio(ttl_sync);
    invalidate(top_layer());
}

static void link_activate(unsigned idx) {
    if (idx < 17U) {
        link_select_toggle(idx);
    } else if (idx == 17U || idx == 26U) {
        change_page(POWER);
        link_scroll_drawer(0); /* Back returns to the quick menu. */
    } else if (idx == 18U) {
        link_show_pane(1);
    } else if (idx == 19U) {
        STATE->drag_flags &= (uint8_t)~LINK_F_SCOPE_SEL;
        LINK_RESET->scope_all = 1;
        invalidate(top_layer());
    } else if (idx == 20U) {
        STATE->drag_flags |= LINK_F_SCOPE_SEL;
        LINK_RESET->scope_all = 0;
        invalidate(top_layer());
    } else if (idx == 21U) {
        link_apply_delta((STATE->drag_flags & LINK_F_SCOPE_SEL) != 0, -1);
    } else if (idx == 22U) {
        link_apply_delta((STATE->drag_flags & LINK_F_SCOPE_SEL) != 0, 1);
    } else if (idx == 23U) {
        link_show_pane(0);
    } else if (idx == 24U) {
        link_select_clear();
    } else if (idx == 25U) {
        link_reset();
    } else if (idx == 27U) {
        link_apply_commit();
    }
}

static unsigned link_hit_test(int x, int y) {
    if (STATE->drag_flags & LINK_F_PANE_TUNE) {
        static const uint8_t controls[] = {19, 20, 21, 22, 23, 25, 26, 27};
        for (unsigned i = 0; i < sizeof controls; ++i) {
            if (in_area(link_btn_bounds(controls[i]), x, y)) return controls[i];
        }
    } else {
        for (unsigned i = 0U; i < 19U; ++i) {
            if (in_area(link_btn_bounds(i), x, y)) return i;
        }
        if (in_area(link_btn_bounds(24U), x, y)) return 24U;
    }
    return ZOOM_NONE;
}

static void draw_scene3_info_title(void *ctx) {
    if (MEM8(0x20000a23) != 1) return;
    void *item = lv_obj_get_child(PTR(0x20000cd4), -1);
    if (!lv_obj_is_valid(item)) return;
    const Area *card = (const Area *)((const uint8_t *)item + 0x14);
    if (magnitude(card->x1 + card->x2 - 319) > 44) return;
    Area title = {2, 123, 317, 159};
    fill(ctx, title, 0, 0);
    title.y1 = 129;
    const char *name = MEM8(0x2000152c + MEM8(0x200000d8)) == 1
        ? "Flash Trigger Info" : "引闪器信息";
    label_font(ctx, title, name, WHITE, 0x0806ac48);
}

int draw_post(void *object, unsigned event, void *ctx) {
    int result = NATIVE(int (*)(void *, unsigned, void *), 0x080478e0)(object, event, ctx);
    if (result != 1 || !ctx) return result;
    if (STATE->page == STEP && object == top_layer()) {
        draw_step(ctx);
        return result;
    }
    if (master()) {
        if (STATE->page == LINK && object == top_layer()) {
            draw_link(ctx);
#if SELECTIVE_RADIO_ENABLE
        } else if (STATE->page == FOCUS && object == top_layer()) {
            draw_focus(ctx);
#endif
        } else if (STATE->page == ZOOM && PTR(0x200019e8)) {
            if (object == STATE->screen) {
                draw_u_arrow(ctx, zoom_back_bounds(), 0);
            }
        } else if (!STATE->page && object == PTR(0x20000c88)) {
            Area a;
            if (step_bounds(&a)) draw_step_card(ctx, a);
        }
        if ((STATE->lock == SWIPE_ZOOM || STATE->lock == SWIPE_POWER) &&
            object == PTR(0x200019e8)) draw_swipe_anim(ctx, object);
    } else if (!STATE->page) {
        void *scr;
        Area box;
        uint8_t scene = MEM8(0x20000be3);
        if (nav_target(scene, &scr, &box) && object == scr) {
            draw_u_arrow(ctx, box, STATE->lock == NAV_BACK);
            if (scene == 3) draw_scene3_info_title(ctx);
        } else if (object == active_screen()) {
            Area a;
            if (step_bounds(&a)) draw_step_card(ctx, a);
        }
    }
    return result;
}

static void zoom_set_editing(void *g, void *row, int edit) {
    if (!g || !lv_obj_is_valid(row)) return;
    lv_group_focus_freeze(g, 0);
    if (lv_group_get_focused(g) != row) {
        lv_group_set_editing(g, 0);
        lv_group_focus_obj(row);
    }
    lv_obj_add_state(row, 6);
    lv_group_set_editing(g, edit ? 1 : 0);
}

static void *focus_visible_zoom_row(void *group, void *root, void *previous, int pick_last) {
    void *row = find_visible_remote_row(root, pick_last);
    if (row) {
        zoom_set_editing(group, row, 0);
        zoom_refresh_row(previous);
        zoom_refresh_row(row);
    }
    return row;
}

static void remember_zoom_focus(void) {
    void *group = PTR(0x20001058);
    int id = row_to_remote_group(lv_group_get_focused(group));
    if (id >= 0)
        STATE->zoom_focus = (uint8_t)((unsigned)id | (lv_group_get_editing(group) ? 0x80U : 0U));
}

static void show_zoom_focus(void *group, void *row, int editing) {
    if (row) zoom_set_editing(group, row, editing);
    remember_zoom_focus();
    zoom_refresh_view();
}

static void set_local_zoom_row_disabled(int disable) {
    if (MEM8(0x200000c9) == 0) return;
    void *row = PTR(0x200019ec);
    if (!lv_obj_is_valid(row)) return;

    if (disable) {
        uint16_t state = NATIVE(uint16_t (*)(void *), 0x0804d94c)(row);
        if (!(state & 0x80U)) {
            lv_obj_add_state(row, 0x80U);
            STATE->flags |= ZF_M_DISABLED;
        }
    } else if (STATE->flags & ZF_M_DISABLED) {
        lv_obj_clear_state(row, 0x80U);
        STATE->flags &= (uint8_t)~ZF_M_DISABLED;
    }
}

static void change_page(unsigned page) {
    unsigned was_page = STATE->page;
    if (was_page == STEP && page != STEP && LINK_RESET->step_dirty) flush_step();
    void *screen = active_screen();
    void *layer = top_layer();
    void *root = PTR(0x200019e8);
    void *g = PTR(0x20001058);

    if (page == LINK) {
        if (was_page != POWER || !screen || !layer) return;
        if (STATE->lock != RESUME_PULL || MEM8(0x20000db4)) {
            if (!link_bounds(NULL)) return;
            link_scroll_drawer(HEIGHT);
        }
        if (MEM8(0x20000db4)) return; /* Stock close did not complete. */
    }

#if SELECTIVE_RADIO_ENABLE
    if (was_page == FOCUS && page != FOCUS) selective_radio_close();
#endif
    STATE->zoom_target = ZOOM_NONE;
    STATE->lock = FREE;
    if (page != was_page) wheel_page_boundary();

    if (page == ZOOM) {
        if (!screen || !master() || !lv_obj_is_valid(root) || !g) {
            page = POWER;
        } else {
            if (was_page != ZOOM) {
                void *prev_foc = lv_group_get_focused(g);
                int prev_edit = lv_group_get_editing(g);
                int prev_id = row_to_canonical_id(prev_foc);
                if (prev_id >= 0)
                    STATE->saved_focus = (uint8_t)((unsigned)prev_id | (prev_edit ? 0x80U : 0U));
                else
                    STATE->saved_focus = ZOOM_NONE;

                set_local_zoom_row_disabled(1);

                void *target = (row_to_remote_group(prev_foc) >= 0 && row_is_visible(root, prev_foc))
                               ? prev_foc
                               : find_visible_remote_row(root, 0);
                STATE->page = ZOOM;
                STATE->screen = screen;
                STATE->zoom_focus = ZOOM_NONE;
                show_zoom_focus(g, target, 0);
                return;
            }
            STATE->page = ZOOM;
            STATE->screen = screen;
            zoom_refresh_view();
            return;
        }
    }

    if (page == LINK) {
        STATE->nav_card = 0;
        STATE->page = LINK;
        STATE->screen = screen;
        uint8_t mount = MEM8(0x200000c9);
        if (LINK_RESET->mount != mount) {
            link_reset_history(1);
            LINK_RESET->mount = mount;
        }
        link_mask_sanitize();
        STATE->drag_tick = STATE->set_tick = 0;
        STATE->drag_vel = 0;
        STATE->drag_flags = LINK_RESET->scope_all ? 0 : LINK_F_SCOPE_SEL;
        STATE->power_tap_focus = 0;
        STATE->zoom_target = ZOOM_NONE;
        invalidate(layer);
        return;
    }
#if SELECTIVE_RADIO_ENABLE
    if (page == FOCUS && screen && layer && swipe_root_visible(root) && selective_radio_can_enter()) {
        STATE->page = FOCUS;
        STATE->screen = screen;
        focus_mask_sanitize();
        selective_radio_begin();
        invalidate(layer);
        return;
    }
#endif
    if (page == STEP) {
        STATE->page = (screen && layer) ? STEP : POWER;
        STATE->screen = STATE->page ? screen : NULL;
        invalidate(screen);
        return;
    }

    /* Returning to POWER */
    STATE->page = POWER;
    STATE->screen = NULL;
    if (was_page == LINK) {
        sync_master_bars();
    }
    if (was_page == ZOOM) {
        set_local_zoom_row_disabled(0);
        STATE->flags &= (uint8_t)~(ZF_ZOOM_MENU | ZF_M_DISABLED);
        STATE->zoom_focus = ZOOM_NONE;
        if (master() && lv_obj_is_valid(root) && g && STATE->saved_focus != ZOOM_NONE) {
            unsigned id = STATE->saved_focus & 0x7FU;
            int restore_edit = (STATE->saved_focus & 0x80U) != 0;
            void *row = canonical_id_to_row(root, id);
            if (lv_obj_is_valid(row)) {
                zoom_set_editing(g, row, restore_edit);
            }
        }
        STATE->saved_focus = ZOOM_NONE;
        zoom_refresh_view();
        return;
    }
    invalidate(screen);
}

static int swipe_anim_active(void) {
    return STATE->lock == SWIPE_ZOOM || STATE->lock == SWIPE_POWER;
}

static int16_t swipe_sig(int16_t first, int16_t last) {
    return (int16_t)((uint16_t)first ^ (uint16_t)((uint16_t)last * 33U));
}

static int swipe_root_visible(void *root) {
    if (!master() || MEM8(0x20000db4) || MEM8(0x20000bdd) ||
        MEM8(0x20000bde) || PTR(0x1000ffbc) || !lv_obj_is_valid(root)) return 0;
    void *screen = active_screen();
    if (!screen || (STATE->page == ZOOM && STATE->screen != screen)) return 0;
    for (void *obj = root; obj; obj = *(void **)((uint8_t *)obj + 4)) {
        if (obj == screen) return 1;
    }
    return 0;
}

static const Area *swipe_anim_area(void *root) {
    if (!swipe_root_visible(root)) return NULL;
    const Area *area = (const Area *)((const uint8_t *)root + 0x14);
    if (STATE->drag_x != swipe_sig(area->x1, area->x2) ||
        STATE->drag_carry != swipe_sig(area->y1, area->y2)) return NULL;
    return area;
}

static void draw_swipe_anim(void *ctx, void *root) {
    static const uint8_t reveal_fraction[SWIPE_ANIM_STEPS] = {6, 11, 14};
    static const uint8_t opacity[SWIPE_ANIM_STEPS] = {106, 60, 29};
    const Area *area = swipe_anim_area(root);
    unsigned step = STATE->drag_vel;
    if (!area || step >= SWIPE_ANIM_STEPS) return;
    Area veil = {bound(area->x1, 0, WIDTH-1), bound(area->y1, 30, HEIGHT-1),
                 bound(area->x2, 0, WIDTH-1), bound(area->y2, 30, HEIGHT-1)};
    int width = veil.x2 - veil.x1 + 1;
    if (width < 2 || veil.y1 >= veil.y2) return;
    int revealed = width * reveal_fraction[step] / 16;
    if (STATE->lock == SWIPE_ZOOM) veil.x2 -= revealed;
    else veil.x1 += revealed;
    fill_opa(ctx, veil, 0, 0, opacity[step]);
}

static void tick_swipe_anim(int down) {
    if (!swipe_anim_active()) return;
    void *root = PTR(0x200019e8);
    unsigned elapsed = (uint16_t)((uint16_t)lv_tick_get() - STATE->drag_tick);
    if (down || elapsed >= SWIPE_ANIM_MS || !swipe_anim_area(root)) {
        STATE->lock = FREE;
        STATE->drag_vel = 0;
        if (swipe_root_visible(root)) invalidate(root);
        return;
    }
    unsigned step = elapsed / SWIPE_STEP_MS;
    if (step != STATE->drag_vel) {
        STATE->drag_vel = (uint8_t)step;
        invalidate(root);
    }
}

static void swipe_page(unsigned page) {
    unsigned was_page = STATE->page;
    change_page(page);
    void *root = PTR(0x200019e8);
    if (STATE->pressed || was_page == STATE->page || !swipe_root_visible(root)) return;
    const Area *area = (const Area *)((const uint8_t *)root + 0x14);
    STATE->lock = STATE->page == ZOOM ? SWIPE_ZOOM : SWIPE_POWER;
    STATE->drag_tick = (uint16_t)lv_tick_get();
    STATE->drag_vel = 0;
    STATE->drag_x = swipe_sig(area->x1, area->x2);
    STATE->drag_carry = swipe_sig(area->y1, area->y2);
    invalidate(root);
}

static void link_exit_to_power(int keep_resume_tune) {
    LINK_RESET->reserved_bits &= ~5U;
    LINK_RESET->resume_tune = 0;
    STATE->pressed = 0;
    STATE->zoom_target = ZOOM_NONE;
    STATE->drag_tick = STATE->set_tick = 0;
    STATE->drag_vel = 0;
    STATE->drag_flags &= (uint8_t)~(LINK_F_VDRAG | LINK_F_DRAG_REJ | LINK_F_ANIM |
                                    LINK_F_WAIT_SET | LINK_F_REVEAL_GR | LINK_F_EXIT_GR |
                                    LINK_F_PANE_TUNE);
    STATE->power_tap_focus = 0;
    int from_zoom = STATE->flags & ZF_ZOOM_MENU;
    STATE->flags &= (uint8_t)~ZF_ZOOM_MENU;
    change_page(POWER);
    if (master() && from_zoom) zoom_refresh_view();
    if (keep_resume_tune && STATE->page == POWER && master()) {
        LINK_RESET->resume_tune = 1;
    }
}

/* The stock drawer and detail scenes own input while open. Remember the
 * Zoom page separately and restore it only after the drawer is closed. */
static void sync_input_page(void) {
    if (STATE->page == LINK && (LINK_RESET->reserved_bits & 1U)) {
        link_exit_to_power(0);
        return;
    }
    if (STATE->page == STEP || STATE->page == LINK
#if SELECTIVE_RADIO_ENABLE
        || STATE->page == FOCUS
#endif
        ) {
        if (active_screen() != STATE->screen || (STATE->page == LINK && !master())
#if SELECTIVE_RADIO_ENABLE
            || (STATE->page == FOCUS && !selective_radio_layout_valid())
#endif
            ) {
            change_page(POWER);
        }
        return;
    }
    unsigned scene = MEM8(0x20000be3);
    int drawer = MEM8(0x20000db4);
    if (STATE->page == ZOOM) {
        int settings = (scene >= 3 && scene <= 7) || scene == 11 || scene == 12;
        if (drawer || settings) {
            set_local_zoom_row_disabled(0);
            wheel_page_boundary();
            STATE->flags |= ZF_ZOOM_MENU;
            STATE->page = POWER;
            STATE->lock = FREE;
            return;
        }
        if (!master() || active_screen() != STATE->screen) change_page(POWER);
        else remember_zoom_focus();
    } else if (STATE->page == POWER && (STATE->flags & ZF_ZOOM_MENU) && !drawer && scene <= 2) {
        if (!master()) {
            STATE->flags &= (uint8_t)~(ZF_ZOOM_MENU | ZF_M_DISABLED);
            STATE->zoom_focus = ZOOM_NONE;
            STATE->saved_focus = ZOOM_NONE;
            return;
        }

        void *root = PTR(0x200019e8);
        void *group = PTR(0x20001058);
        if (MEM8(0x20000bdd) || MEM8(0x20000bde) || PTR(0x1000ffbc) ||
            !lv_obj_is_valid(root) || !group) return;
        unsigned focus = STATE->zoom_focus;
        void *row = canonical_id_to_row(root, focus & 0x7fU);
        if (!lv_obj_is_valid(row)) row = find_visible_remote_row(root, 0);
        if (!row) return;

        wheel_page_boundary();
        STATE->flags &= (uint8_t)~ZF_ZOOM_MENU;
        STATE->page = ZOOM;
        STATE->screen = active_screen();
        set_local_zoom_row_disabled(1);
        show_zoom_focus(group, row, (focus & 0x80U) && focus != ZOOM_NONE);
    }
}

static void sync_standalone_rx_bars(void) {
    uint8_t scene = MEM8(0x20000be3);
    uint8_t rf = MEM8(0x20000828);
    if (!((scene == 0 && rf == 0) || (scene == 2 && rf == 4))) return;
    if ((MEM8(0x20000af9) & 3) != 1 || MEM8(0x2000010b)) return;
    uintptr_t tbl = scene == 2 ? 0x20001ba8U : 0x20001968U;
    void *slider = PTR(tbl + 0x14U);
    void *bar = PTR(tbl + 0x18U);
    if (!lv_obj_is_valid(slider) || !lv_obj_is_valid(bar)) return;
    uint8_t slot = scene == 2 ? MEM8(0x20000b18) : MEM8(0x20000b17);
    if (slot >= 17) return;
    uint8_t power = MEM8(0x1000ff20 + slot);
    if (power == 255) return;
    int cap = active_cap();
    int bright = set_manual_power_bar(bar, cap, power);
    int thirds = MEM8(0x20000115) != 0;
    int s_max = thirds ? third_max(cap) : cap;
    int s_val = thirds ? bound((bright * 3 + 5) / 10, 0, s_max) : bright;
    MEM8(scene == 2 ? 0x20000dbbU : 0x20000db9U) = (uint8_t)s_val;
    set_bar_range_and_value(slider, s_max, s_val);
    format_power_widgets((void **)(tbl + 4U), 0x08020010, (const void *)(0x1000ff20 + slot));
    invalidate(bar);
    invalidate(slider);
}

static void sync_master_bars(void) {
    if (!master()) {
        sync_standalone_rx_bars();
        return;
    }
    if (!PTR(0x200019e8)) return;
    if (STATE->page == ZOOM) {
        zoom_refresh_view();
        return;
    }
    for (unsigned i = 0; i < 4; ++i) {
        uint8_t mode = MEM8(0x20000afa + i);
        if (mode == 1 && !native_hss_capped(i)) {
            sync_native_row_bar(i);
            refresh_native_row_text(i);
        } else if (mode == 0) {
            restore_native_row_power(i);
        }
    }
    NATIVE(void (*)(void), 0x0809dab4)();
}

static void choose_step(int left, int selection, int immediate) {
    if (selection == (int)(left ? step_index() : MEM8(0x20000115))) return;
    LINK_RESET->step_tick = lv_tick_get() >> 4;
    LINK_RESET->step_dirty = 1;
    if (left) {
        STATE->cap = 70 + selection*10;
        clamp_raw_groups();
    } else {
        MEM8(0x20000115) = selection;
        NATIVE(void (*)(void), 0x0802a1d4)();
    }
    if (immediate) flush_step();
    sync_master_bars();
    invalidate(STATE->screen);
}

static int apply_zoom_drag(unsigned group, int x) {
    /* Centers are AUTO at x=86, 24 mm at x=103, and 200 mm at x=238. */
    const int left = 86, width = 152;
    int t = bound(x - left, 0, width);
    return set_zoom(group, (unsigned)((t * 9 + width / 2) / width));
}

static int edge_swipe_qualifies(int forward, int dy) {
    int ady = magnitude(dy);
    if (forward < EDGE_FAST_DX || forward < ady + EDGE_HORIZ_MARGIN ||
        forward * 2 < ady * 3) return 0;
    return forward >= EDGE_LONG_DX ||
           (uint16_t)((uint16_t)lv_tick_get() - STATE->drag_tick) <= EDGE_FAST_MS;
}

static int edge_swipe_should_abort(int forward, int dy) {
    int adx = magnitude(forward), ady = magnitude(dy);
    if (STATE->start_y < 30 && dy >= EDGE_DRAWER_DY && dy > adx) return 1;
    return (ady >= EDGE_VERT_ABORT && ady >= adx) || forward < -EDGE_OPPOSITE_ABORT;
}

static int edge_swipe_update(int forward, int dy) {
    int adx = magnitude(forward), ady = magnitude(dy);
    if (edge_swipe_qualifies(forward, dy)) {
        STATE->zoom_target = EDGE_ARMED;
    } else if (STATE->zoom_target == EDGE_ARMED) {
        if (forward < EDGE_CANCEL_DX || ady >= forward) STATE->zoom_target = EDGE_MOVED;
    } else if (STATE->zoom_target == ZOOM_NONE && (adx > EDGE_TAP_DX || ady > EDGE_TAP_DY)) {
        STATE->zoom_target = EDGE_MOVED;
    }
    return STATE->zoom_target == EDGE_ARMED;
}

static int edge_swipe_accept(int forward, int dy, int x, int y) {
    if (STATE->zoom_target == EDGE_ARMED) return 1;
    return STATE->zoom_target != EDGE_REJECTED && (x || y) && edge_swipe_qualifies(forward, dy);
}

static int finish_edge_swipe(int tracked, int forward, int dy, int x, int y) {
    int accepted = tracked && edge_swipe_accept(forward, dy, x, y);
    STATE->zoom_target = ZOOM_NONE;
    STATE->lock = FREE;
    return accepted;
}

static void replay_touch_origin(void *data, int x) {
    int16_t *point = data;
    point[0] = (int16_t)x;
    point[1] = STATE->start_y;
}

static void select_zoom_from_touch(void *group, void *row) {
    void *old = lv_group_get_focused(group);
    zoom_set_editing(group, row, 1);
    if (old != row) zoom_refresh_row(old);
    remember_zoom_focus();
}

static void handle_zoom_touch(void *data, int x, int y, int down, int release) {
    int16_t *point = data;
    uint8_t *level = (uint8_t *)data + 0x0e;
    void *root = PTR(0x200019e8);
    void *group = PTR(0x20001058);
    int dx = x - STATE->start_x;
    int dy = y - STATE->start_y;
    int adx = magnitude(dx), ady = magnitude(dy);
    int left_edge = STATE->start_x < ZOOM_LEFT_EDGE;

    if (STATE->lock == SCROLL || STATE->lock == MENU_SCROLL) {
        if (STATE->lock == SCROLL) point[0] = 1;
        if (release) STATE->lock = FREE;
        return;
    }

    *level = 0;
    if (STATE->lock == BACK) {
        if (down) {
            edge_swipe_update(dx, dy);
        } else if (release) {
            if (finish_edge_swipe(1, dx, dy, x, y)) swipe_page(POWER);
        }
        return;
    }
    if (STATE->lock == SLIDER) {
        if (down && STATE->zoom_target < 16U)
            apply_zoom_drag(STATE->zoom_target, x);
        if (release) {
            STATE->lock = FREE;
            STATE->zoom_target = ZOOM_NONE;
        }
        return;
    }

    if (down) {
        if (left_edge && STATE->zoom_target != EDGE_REJECTED) {
            if (edge_swipe_should_abort(dx, dy)) {
                STATE->zoom_target = EDGE_REJECTED;
            } else if (edge_swipe_update(dx, dy)) {
                STATE->lock = BACK;
                return;
            }
        }
        if (dy >= EDGE_DRAWER_DY && dy > adx && STATE->start_y < 30) {
            STATE->lock = MENU_SCROLL;
            STATE->zoom_target = ZOOM_NONE;
            replay_touch_origin(data, STATE->start_x);
            *level = 1;
        } else if ((!left_edge || STATE->zoom_target == EDGE_REJECTED) &&
                   ady >= 5 && ady > adx && STATE->start_y >= 30) {
            STATE->lock = SCROLL;
            STATE->zoom_target = ZOOM_NONE;
            replay_touch_origin(data, 1);
            *level = 1;
        } else if (adx >= 5 && adx >= ady + 3 && STATE->start_y >= 30 &&
                   !(dx > 0 && left_edge)) {
            void *row = lv_group_get_editing(group) ? lv_group_get_focused(group) :
                        find_row_at_y(root, STATE->start_y);
            int id = row_to_remote_group(row);
            if (id >= 0 && STATE->start_x >= 54) {
                STATE->lock = SLIDER;
                STATE->zoom_target = (uint8_t)id;
                select_zoom_from_touch(group, row);
                if (!apply_zoom_drag((unsigned)id, x)) zoom_refresh_group((unsigned)id);
            }
        }
        return;
    }

    if (!release) return;
    int edge_clean = !left_edge || STATE->zoom_target == ZOOM_NONE;
    if (finish_edge_swipe(left_edge, dx, dy, x, y)) {
        swipe_page(POWER);
        return;
    }
    if (!edge_clean || adx >= 7 || ady >= 7) return;
    if (in_area(zoom_back_bounds(), x, y) &&
        in_area(zoom_back_bounds(), STATE->start_x, STATE->start_y)) {
        change_page(POWER);
        return;
    }
    if (STATE->start_y < 30) return;

    void *row = find_row_at_y(root, STATE->start_y);
    int id = row_to_remote_group(row);
    if (id < 0) return;
    select_zoom_from_touch(group, row);
    int delta = x >= 268 ? 1 : (x >= 50 && x < 96) ? -1 : 0;
    if (!delta || !step_zoom((unsigned)id, delta)) zoom_refresh_group((unsigned)id);
}

static void close_drawer(void) {
    void *obj = PTR(0x20000c88);
    for (int i = 0; i < 3 && obj; ++i) obj = *(void **)((uint8_t *)obj + 4);
    if (lv_obj_is_valid(obj)) {
        NATIVE(void (*)(void *, int, int), 0x0804f844)(obj, HEIGHT, 0);
    }
}

static void update_step(int x, int y) {
    int dx = x - STATE->start_x;
    int dy = STATE->start_y - y;
    if (dy > 28 && dy > magnitude(dx)) {
        close_drawer();
        change_page(POWER);
        return;
    }
    if (in_area(step_back_bounds(), STATE->start_x, STATE->start_y) &&
        in_area(step_back_bounds(), x, y)) {
        change_page(POWER);
        return;
    }
    for (unsigned i = 0; i < 4; ++i) {
        Area a = step_btn_bounds(1, i);
        if (in_area(a, STATE->start_x, STATE->start_y) && in_area(a, x, y)) {
            choose_step(1, (int)i, 1);
            return;
        }
    }
    for (unsigned i = 0; i < 2; ++i) {
        Area a = step_btn_bounds(0, i);
        if (in_area(a, STATE->start_x, STATE->start_y) && in_area(a, x, y)) {
            choose_step(0, (int)i, 1);
            return;
        }
    }
}

extern void native_encoder(void *, void *);

static int editing_power(void) {
    return lv_group_get_editing(PTR(0x20001058));
}

static void commit_native_power(unsigned row, int power) {
    if (MEM8(0x1000ff20 + row) == (uint8_t)power) return;
    MEM8(0x1000ff20 + row) = (uint8_t)power;
    MEM8(0x20000aea) = (uint8_t)row;
    NATIVE(void (*)(void), 0x0802a1d4)();
    int cap = active_cap();
    void *bar = *(void **)((uint8_t *)0x200019e8 + 28 * row + 0x68);
    if (bar) {
        if (*(int32_t *)((uint8_t *)bar + 0x2c) != cap + 1)
            lv_bar_set_range(bar, 0, cap + 1);
        lv_bar_set_value(bar, (cap - power) + 1, 0);
        set_bar_color(bar, 0xfce1);
    }
    int thirds = MEM8(0x20000115) != 0;
    int s_max = thirds ? third_max(cap) : cap;
    int s_val = thirds ? bound(((cap - power) * 3 + 5) / 10, 0, s_max) : (cap - power);
    MEM8(0x20000e20 + row) = (uint8_t)s_val;
    void *slider = *(void **)((uint8_t *)0x200019e8 + 28 * row + 0x64);
    if (slider) {
        if (*(int32_t *)((uint8_t *)slider + 0x2c) != s_max)
            lv_bar_set_range(slider, 0, s_max);
        lv_bar_set_value(slider, s_val, 0);
    }
    refresh_native_row_text(row);
    void *target = ((void *volatile *)0x200019ec)[row];
    void *group = PTR(0x20001058);
    if (group && target && !editing_power() && stock_lv_group_get_focused(group) != target) {
        stock_lv_group_focus_obj(target);
    }
    MEM8(0x20000da4 + 0x1a) = 100;
    MEM8(0x20000da4 + 0x1b) = 100;
}

static void commit_extended_power(uint8_t *record, int power) {
    uint8_t *pow_p = *(uint8_t **)(record + 32);
    if (*pow_p == (uint8_t)power) return;
    *pow_p = (uint8_t)power;
    NATIVE(void (*)(void), 0x0802a1d4)();
    NATIVE(void (*)(void *, int, int), 0x0809e4e8)(record, 1, 1);
    void *row = *(void **)record;
    void *group = PTR(0x20001058);
    if (group && stock_lv_group_get_focused(group) != row) {
        stock_lv_group_focus_freeze(group, 0);
        MEM8(0x20000b1a) = 0;
        stock_lv_group_focus_obj(row);
    }
    NATIVE(void (*)(void *), 0x0809dbf2)(record);
    unsigned ord = record[36];
    if (ord >= 4 && ord <= 15) MEM16(0x1000ff90) |= (uint16_t)(1U << (ord - 4));
}

static int adaptive_drag_power(int x, int cap, int span) {
    int thirds = MEM8(0x20000115) != 0;
    int max = thirds ? third_max(cap) : cap;
    int anchor_x = (int)STATE->drag_x;
    int anchor_val = bound((int)STATE->drag_carry, 0, max);
    int dx = x - anchor_x;
    int half = span / 2;
    int delta = dx >= 0 ? (dx * max + half) / span
                        : -((-dx * max + half) / span);
    int raw_val = anchor_val + delta;
    int new_val = bound(raw_val, 0, max);
    if (raw_val < 0) {
        STATE->drag_x = (int16_t)x;
        STATE->drag_carry = 0;
    } else if (raw_val > max) {
        STATE->drag_x = (int16_t)x;
        STATE->drag_carry = (int16_t)max;
    }
    STATE->drag_tick = (uint16_t)lv_tick_get();
    return cap - (thirds ? third_to_deci(new_val) : new_val);
}

static void reset_power_drag(void) {
    STATE->drag_flags = 0;
    STATE->drag_carry = 0;
    STATE->drag_vel = 0;
}

static void slider_track_bounds(void *bar, int *left, int *right, int *span) {
    int l = 96, r = 268;
    if (lv_obj_is_valid(bar)) {
        int bx1 = *(const int16_t *)((const uint8_t *)bar + 0x14);
        int bx2 = *(const int16_t *)((const uint8_t *)bar + 0x18);
        if (bx2 - bx1 > 120) {
            l = bx1 + 50;
            r = bx2 - 47;
        }
    }
    int s = (r - l) - 20;
    if (s < 100) s = 100;
    *left = l;
    *right = r;
    *span = s;
}

static int standalone_rx_drag_pressing(void *act_obj, uint8_t *proc) {
    uint8_t scene = MEM8(0x20000be3);
    uint8_t rf = MEM8(0x20000828);
    if (!((scene == 0 && rf == 0) || (scene == 2 && rf == 4))) return 0;
    if ((MEM8(0x20000af9) & 3) != 1 || MEM8(0x2000010b)) return 0;
    uintptr_t tbl = scene == 2 ? 0x20001ba8U : 0x20001968U;
    void *slider = PTR(tbl + 0x14U);
    void *bar = PTR(tbl + 0x18U);
    if (!lv_obj_is_valid(slider) || !lv_obj_is_valid(bar)) return 0;

    int act_x = *(int16_t *)(proc + 4);
    int claimed = (STATE->drag_flags & DRAG_ACTIVE) != 0;
    int press_x = act_x;
    if (!claimed) {
        if (proc[0x41] & 0x80) return 0;
        int tot_dx = *(int16_t *)(proc + 0x18) + *(int16_t *)(proc + 0x14);
        int tot_dy = *(int16_t *)(proc + 0x1a) + *(int16_t *)(proc + 0x16);
        int adx = magnitude(tot_dx), ady = magnitude(tot_dy);
        if (adx < 6 || adx < ady + 4) return 0;
        void *parent = act_obj ? *(void **)((uint8_t *)act_obj + 4) : NULL;
        if (act_obj != slider && act_obj != bar && parent != slider && parent != bar) return 0;
        press_x = act_x - tot_dx;
    }

    int track_left, track_right, span;
    slider_track_bounds(bar, &track_left, &track_right, &span);
    if (!claimed && (press_x < track_left || press_x >= track_right)) return 0;

    uint8_t slot = scene == 2 ? MEM8(0x20000b18) : MEM8(0x20000b17);
    if (slot >= 17) return claimed;
    int cap = active_cap();
    int old_p = (int)MEM8(0x1000ff20 + slot);
    if (old_p == 255) return claimed;
    if (old_p > cap) old_p = cap;

    if (!claimed) {
        proc[0x41] |= 0x80;
        *(void **)(proc + 0x34) = bar;
        int thirds = MEM8(0x20000115) != 0;
        int max = thirds ? third_max(cap) : cap;
        int cur_val = cap - old_p;
        if (thirds) cur_val = bound((cur_val * 3 + 5) / 10, 0, max);
        STATE->drag_flags = (uint8_t)(DRAG_ACTIVE | DRAG_NATIVE);
        STATE->drag_x = (int16_t)press_x;
        STATE->drag_carry = (int16_t)cur_val;
        STATE->drag_vel = 0;
        STATE->drag_tick = (uint16_t)lv_tick_get();
    }

    int new_p = adaptive_drag_power(act_x, cap, span);
    if (new_p != old_p) {
        MEM8(0x1000ff20 + slot) = (uint8_t)new_p;
        NATIVE(void (*)(void), 0x0802a1d4)();
        int bright = set_manual_power_bar(bar, cap, new_p);
        set_bar_color(bar, 0xfce1);
        int thirds = MEM8(0x20000115) != 0;
        int s_max = thirds ? third_max(cap) : cap;
        int s_val = thirds ? bound((bright * 3 + 5) / 10, 0, s_max) : bright;
        MEM8(scene == 2 ? 0x20000dbbU : 0x20000db9U) = (uint8_t)s_val;
        set_bar_range_and_value(slider, s_max, s_val);
        format_power_widgets((void **)(tbl + 4U), 0x08020010, (const void *)(0x1000ff20 + slot));
        invalidate(bar);
        invalidate(slider);
    }
    return 1;
}

__attribute__((section(".reclaim.drag")))
int adaptive_drag_pressing(void *act_obj, void *proc_ptr) {
    uint8_t *proc = (uint8_t *)proc_ptr;
    if (STATE->page != POWER || MEM8(0x20000db4) || MEM8(0x20000bde))
        return 0;
    if (*(void **)(proc + 0x2c) != NULL) return 0;
    if (!master()) return standalone_rx_drag_pressing(act_obj, proc);
    void *root = PTR(0x200019e8);
    if (!root) return 0;

    int act_x = *(int16_t *)(proc + 4);
    int claimed = (STATE->drag_flags & DRAG_ACTIVE) != 0;
    void *target_row;
    int tot_dx = 0;
    int adx = 0;
    int press_x = act_x;

    if (!claimed) {
        if (proc[0x41] & 0x80) return 0;
        tot_dx = *(int16_t *)(proc + 0x18) + *(int16_t *)(proc + 0x14);
        int tot_dy = *(int16_t *)(proc + 0x1a) + *(int16_t *)(proc + 0x16);
        adx = magnitude(tot_dx);
        int ady = magnitude(tot_dy);
        if (adx < 6 || adx < ady + 4) return 0;

        /* Verify pressed object lies inside the Gr row list */
        void *walk = act_obj;
        void *hit_row = NULL;
        while (walk) {
            if (walk == root) { hit_row = root; break; }
            void *parent = *(void **)((uint8_t *)walk + 4);
            if (parent == root) { hit_row = walk; break; }
            walk = parent;
        }
        if (!hit_row) return 0;

        press_x = act_x - tot_dx;
        if (editing_power()) {
            target_row = lv_group_get_focused(PTR(0x20001058));
            if (!target_row || *(void **)((uint8_t *)target_row + 4) != root) return 0;
        } else {
            if (hit_row == root) return 0;
            target_row = hit_row;
        }
    } else {
        target_row = *(void **)(proc + 0x34);
        if (!target_row) return 1;
    }

    int native_drag = claimed && (STATE->drag_flags & DRAG_NATIVE);
    int native_idx = !claimed || native_drag ? find_native_row(target_row) : -1;
    uint8_t *ext_rec = NULL;
    void *bar = NULL;
    if (native_idx >= 0) {
        if (MEM8(0x20000afa + native_idx) != 1 ||
            (!claimed && native_hss_capped((unsigned)native_idx))) return claimed;
        bar = *(void **)((uint8_t *)0x200019e8 + 28 * native_idx + 0x68);
    } else {
        if (native_drag) return 1;
        ext_rec = find_ext_record(target_row);
        if (!ext_rec || **(uint8_t **)(ext_rec + 28) != 1) return claimed;
        bar = *(void **)(ext_rec + 16);
    }

    int track_left, track_right, span;
    slider_track_bounds(bar, &track_left, &track_right, &span);

    if (!claimed && (press_x < track_left || press_x >= track_right))
        return 0;

    int cap = active_cap();
    int old_p = native_idx >= 0 ? (int)MEM8(0x1000ff20 + native_idx)
                                : (int)(**(uint8_t **)(ext_rec + 32));
    if (old_p > cap) old_p = cap;

    if (!claimed) {
        proc[0x41] |= 0x80;
        *(void **)(proc + 0x34) = target_row;
        int thirds = MEM8(0x20000115) != 0;
        int max = thirds ? third_max(cap) : cap;
        int cur_val = cap - old_p;
        if (thirds) cur_val = bound((cur_val * 3 + 5) / 10, 0, max);
        uint8_t init_dir = tot_dx > 0 ? DRAG_DIR_POS : DRAG_DIR_NEG;
        STATE->drag_flags = (uint8_t)(DRAG_ACTIVE | (native_idx >= 0 ? DRAG_NATIVE : 0) | init_dir);
        STATE->drag_x = (int16_t)press_x;
        STATE->drag_carry = (int16_t)cur_val;
        STATE->drag_vel = 0;
        STATE->drag_tick = (uint16_t)lv_tick_get();
    }

    int new_p = adaptive_drag_power(act_x, cap, span);
    if (new_p != old_p) {
        if (native_idx >= 0) commit_native_power((unsigned)native_idx, new_p);
        else commit_extended_power(ext_rec, new_p);
    }
    return 1;
}

void adaptive_drag_release(void *proc_ptr) {
    if (!(STATE->drag_flags & DRAG_ACTIVE)) return;
    uint8_t *proc = (uint8_t *)proc_ptr;
    void *target_row = STATE->page == POWER ? *(void **)(proc + 0x34) : NULL;
    if (target_row) {
        if (!master()) {
            if (lv_obj_is_valid(target_row)) set_bar_color(target_row, 0x2945);
        } else if (STATE->drag_flags & DRAG_NATIVE) {
            int idx = find_native_row(target_row);
            if (idx >= 0 && !editing_power()) {
                void *bar = *(void **)((uint8_t *)0x200019e8 + 28 * idx + 0x68);
                set_bar_color(bar, 0x2945);
            }
        } else {
            uint8_t *rec = find_ext_record(target_row);
            if (rec) NATIVE(void (*)(void *, int, int), 0x0809e4e8)(rec, 1, 0);
        }
    }
    reset_power_drag();
}

/* Called after the stock LVGL pointer rotation converts the raw sample. */
void logical_touch(void *data) {
    int x = ((int16_t *)data)[0], y = ((int16_t *)data)[1];
    uint8_t *level = (uint8_t *)data+0x0e;
    int down = *level != 0;
    sync_input_page();
#if SELECTIVE_RADIO_ENABLE
    if (STATE->page == FOCUS) {
        int release = !down && STATE->pressed;
        if (down && !STATE->pressed) {
            STATE->drag_tick = (uint16_t)lv_tick_get();
            STATE->start_x = (int16_t)x;
            STATE->start_y = (int16_t)y;
            STATE->zoom_target = ZOOM_NONE;
        }
        int dx = STATE->start_x - x, dy = y - STATE->start_y;
        int adx = magnitude(dx), ady = magnitude(dy);
        if (STATE->start_x >= ZOOM_RIGHT_EDGE) {
            if (down) {
                edge_swipe_update(dx, dy);
            } else if (release && finish_edge_swipe(1, dx, dy, x, y)) {
                swipe_page(POWER);
                STATE->pressed = (uint8_t)down;
                *level = 0;
                return;
            }
        }
        if (release && adx <= EDGE_TAP_DX && ady <= EDGE_TAP_DY) {
            for (unsigned i = 0; i < 18U; ++i) {
                if (in_area(link_btn_bounds(i), x, y)) {
                    if (i == 17U) {
                        swipe_page(POWER);
                    } else if (link_group_selectable(i)) {
                        focus_toggle(i);
                    }
                    break;
                }
            }
        }
        STATE->pressed = (uint8_t)down;
        *level = 0;
        return;
    }
#endif
    if (STATE->page == LINK) {
        int release = !down && STATE->pressed;
        if (STATE->drag_flags & LINK_F_ANIM) {
            STATE->pressed = (uint8_t)down;
            STATE->zoom_target = ZOOM_NONE;
            if (down) STATE->drag_flags |= LINK_F_DRAG_REJ;
            else STATE->drag_flags &= (uint8_t)~LINK_F_DRAG_REJ;
            *level = 0;
            return;
        }
        if (down && !STATE->pressed) {
            STATE->pressed = 1;
            STATE->start_x = (int16_t)x;
            STATE->start_y = (int16_t)y;
            STATE->drag_flags &= (uint8_t)~(LINK_F_VDRAG | LINK_F_DRAG_REJ | LINK_F_ANIM);
            STATE->power_tap_focus = (STATE->drag_flags & LINK_F_PANE_TUNE) ? HEIGHT : 0;
            STATE->zoom_target = (uint8_t)link_hit_test(x, y);
            if (link_is_step_btn(STATE->zoom_target)) invalidate(top_layer());
        } else if (down) {
            int dx = x - STATE->start_x, dy = y - STATE->start_y;
            int adx = magnitude(dx), ady = magnitude(dy);
            if (!(STATE->drag_flags & (LINK_F_VDRAG | LINK_F_DRAG_REJ)) &&
                (adx >= 10 || ady >= 10)) {
                STATE->drag_flags |= (ady * 4 >= adx * 5) ? LINK_F_VDRAG : LINK_F_DRAG_REJ;
                if (link_is_step_btn(STATE->zoom_target)) invalidate(top_layer());
                STATE->zoom_target = ZOOM_NONE;
            }
            if (STATE->drag_flags & LINK_F_VDRAG) {
                int tune = !!(STATE->drag_flags & LINK_F_PANE_TUNE);
                int reveal = tune && dy < 0;
                int was_revealing = !!(STATE->drag_flags & LINK_F_REVEAL_GR);
                int y_off = reveal ? bound(-dy, 0, HEIGHT) : bound((tune ? HEIGHT : 0) - dy, 0, HEIGHT);
                if (reveal) STATE->drag_flags |= LINK_F_REVEAL_GR;
                else STATE->drag_flags &= (uint8_t)~LINK_F_REVEAL_GR;
                if (reveal != was_revealing || y_off != (int)STATE->power_tap_focus) {
                    STATE->power_tap_focus = (uint8_t)y_off;
                    invalidate(top_layer());
                }
            }
        } else if (release) {
            STATE->pressed = 0;
            if (STATE->drag_flags & LINK_F_VDRAG) {
                int offset = STATE->power_tap_focus;
                if (STATE->drag_flags & LINK_F_REVEAL_GR) {
                    if (offset >= 36) STATE->drag_flags |= LINK_F_EXIT_GR;
                } else if (!(STATE->drag_flags & LINK_F_PANE_TUNE) && offset >= 36) {
                    STATE->drag_flags |= LINK_F_PANE_TUNE;
                } else if ((STATE->drag_flags & LINK_F_PANE_TUNE) && HEIGHT - offset >= 36) {
                    STATE->drag_flags &= (uint8_t)~LINK_F_PANE_TUNE;
                }
                STATE->drag_flags = (uint8_t)((STATE->drag_flags & ~LINK_F_VDRAG) | LINK_F_ANIM);
                invalidate(top_layer());
            } else if (!(STATE->drag_flags & LINK_F_DRAG_REJ)) {
                unsigned hit = STATE->zoom_target;
                STATE->zoom_target = ZOOM_NONE;
                if (link_is_step_btn(hit)) invalidate(top_layer());
                if (hit != ZOOM_NONE && link_hit_test(x, y) == hit &&
                    magnitude(x - STATE->start_x) < 10 && magnitude(y - STATE->start_y) < 10) {
                    if (hit < 19U) STATE->drag_vel = (uint8_t)hit;
                    else if (hit == 24U) STATE->drag_vel = 19U;
                    link_activate(hit);
                }
            } else {
                STATE->drag_flags &= (uint8_t)~LINK_F_DRAG_REJ;
                STATE->zoom_target = ZOOM_NONE;
            }
        }
        *level = 0;
        return;
    }
    /* Own the top-edge return before LVGL receives the press. On rejection,
     * replay its origin to the normal input path. Never start an OEM scroll. */
    if (STATE->page == POWER && LINK_RESET->resume_tune && master() &&
        LINK_RESET->mount == MEM8(0x200000c9) && !MEM8(0x20000db4) &&
        !MEM8(0x20000bdd) && !PTR(0x1000ffbc)) {
        if (down && !STATE->pressed && (unsigned)y < 24U) {
            STATE->start_x = x;
            STATE->start_y = y;
            STATE->pressed = 1;
            STATE->lock = RESUME_PULL;
        }
        if (STATE->lock == RESUME_PULL) {
            int dy = y - STATE->start_y, dx = magnitude(x - STATE->start_x);
            if (down && dy >= 10 && dy * 4 >= dx * 5) {
                change_page(LINK);
                if (STATE->page == LINK) {
                    LINK_RESET->resume_tune = 0;
                    link_show_pane(1);
                    STATE->drag_flags |= LINK_F_DRAG_REJ;
                    *level = 0;
                    return;
                }
            } else if (down && dx < 10 && dy > -10) {
                *level = 0;
                return;
            }
            replay_touch_origin(data, STATE->start_x);
            STATE->lock = FREE;
            /* Ordinary top-bar tap: deliver its press before the next idle sample. */
            *level = 1;
            down = 1;
            x = STATE->start_x;
            y = STATE->start_y;
            STATE->pressed = 0;
        }
    }
    tick_swipe_anim(down);
    if (down && !STATE->pressed) {
        if (STATE->page == POWER && MEM8(0x20000db4))
            set_drawer_step_focus(0);
        STATE->start_x = (int16_t)x;
        STATE->start_y = (int16_t)y;
        STATE->lock = FREE;
        STATE->zoom_target = ZOOM_NONE;
        reset_power_drag();
        STATE->drag_x = (int16_t)x;
        STATE->drag_tick = (uint16_t)lv_tick_get();
        STATE->power_tap_focus = 0;
        if (STATE->page == POWER && master() && !MEM8(0x20000db4)) {
            void *group = PTR(0x20001058);
            /* Native badge press may clear edit before its short-click callback. */
            if (lv_group_get_editing(group))
                STATE->power_tap_focus = (uint8_t)(row_to_canonical_id(lv_group_get_focused(group)) + 1);
        }
        if (!STATE->page && master()) {
            Area a;
            if (step_bounds(&a) && x >= a.x1 && x <= a.x2 && y >= a.y1 && y <= a.y2) {
                STATE->lock = OPEN_STEP;
                invalidate(PTR(0x20000c88));
            } else if (link_bounds(&a) && x >= a.x1 && x <= a.x2 && y >= a.y1 && y <= a.y2) {
                STATE->lock = OPEN_LINK;
                invalidate(PTR(0x20000c88));
            } else if (!MEM8(0x20000db4) && PTR(0x200019e8) &&
                       y >= 0 && y < HEIGHT && x < WIDTH) {
                if (x >= ZOOM_RIGHT_EDGE ||
                    (y >= 30 && x >= 96 && x < 268 && !editing_power()))
                    STATE->lock = OPEN_ZOOM;
#if SELECTIVE_RADIO_ENABLE
                else if (x < ZOOM_LEFT_EDGE && selective_radio_can_enter())
                    STATE->lock = OPEN_FOCUS;
#endif
            }
        } else if (!STATE->page) {
            Area a;
            void *scr;
            Area box;
            if (step_bounds(&a) && x >= a.x1 && x <= a.x2 && y >= a.y1 && y <= a.y2) {
                STATE->lock = OPEN_STEP;
                invalidate(active_screen());
            } else if (!MEM8(0x20000bdd) &&
                nav_target(MEM8(0x20000be3), &scr, &box) && active_screen() == scr &&
                x >= box.x1 && x <= box.x2 && y >= box.y1 && y <= box.y2) {
                STATE->lock = NAV_BACK;
                invalidate(scr);
            }
        }
    } else if (down && !(STATE->drag_flags & DRAG_ACTIVE) && magnitude(x - STATE->start_x) <= 1) {
        STATE->drag_x = (int16_t)x;
        STATE->drag_tick = (uint16_t)lv_tick_get();
    }
    int release = !down && STATE->pressed;
    STATE->pressed = (uint8_t)down;
    if (STATE->page == ZOOM) {
        if (!swipe_anim_active()) handle_zoom_touch(data, x, y, down, release);
        return;
    }
    if (STATE->page == STEP) {
        if (release) update_step(x, y);
        *level = 0;
    } else if (STATE->lock == OPEN_ZOOM || STATE->lock == OPEN_STEP || STATE->lock == OPEN_LINK
#if SELECTIVE_RADIO_ENABLE
               || STATE->lock == OPEN_FOCUS
#endif
               ) {
        int is_zoom = STATE->lock == OPEN_ZOOM;
#if SELECTIVE_RADIO_ENABLE
        int is_focus = STATE->lock == OPEN_FOCUS;
#else
        enum { is_focus = 0 };
#endif
        int dx = STATE->start_x - x, dy = y - STATE->start_y;
        int inward_dx = is_focus ? -dx : dx;
        int adx = magnitude(dx), ady = magnitude(dy);
        int can_turn_page = (is_zoom && STATE->start_x >= ZOOM_RIGHT_EDGE) || is_focus;
        if (down) {
            if (can_turn_page) {
                int armed = STATE->zoom_target == EDGE_ARMED;
                if (!armed && edge_swipe_should_abort(inward_dx, dy)) {
                    replay_touch_origin(data, STATE->start_x);
                    STATE->lock = FREE;
                    STATE->zoom_target = ZOOM_NONE;
                    return;
                }
                edge_swipe_update(inward_dx, dy);
            } else if ((ady >= 3 && ady > adx) || dx < -7 || (is_zoom && dx > 7)) {
                replay_touch_origin(data, STATE->start_x);
                STATE->lock = FREE;
                if (!is_zoom) invalidate(master() ? PTR(0x20000c88) : active_screen());
                return;
            }
        }
        if (release) {
            if (is_zoom || is_focus) {
                int max_tap_dy = can_turn_page ? EDGE_TAP_DY : 6;
                int tap_ok = STATE->zoom_target == ZOOM_NONE &&
                             adx <= EDGE_TAP_DX && ady <= max_tap_dy;
                if (finish_edge_swipe(can_turn_page, inward_dx, dy, x, y) && master() && !MEM8(0x20000db4)) {
                    swipe_page(is_focus ? FOCUS : ZOOM);
                } else if (tap_ok) {
                    replay_touch_origin(data, STATE->start_x);
                    *level = 1;
                    return;
                }
            } else {
                unsigned prev_lock = STATE->lock;
                STATE->lock = FREE;
                if (adx < 25 && ady < 20)
                    change_page(prev_lock == OPEN_LINK ? LINK : STEP);
                else invalidate(master() ? PTR(0x20000c88) : active_screen());
            }
        }
        *level = 0;
    } else if (STATE->lock == NAV_BACK) {
        uint8_t scene = MEM8(0x20000be3);
        void *scr;
        Area box;
        if (!nav_target(scene, &scr, &box) || active_screen() != scr) {
            STATE->lock = FREE;
            return;
        }
        if (down && (magnitude(x - STATE->start_x) > 12 || magnitude(y - STATE->start_y) > 12)) {
            replay_touch_origin(data, STATE->start_x);
            STATE->lock = FREE;
            invalidate(scr);
            return;
        }
        if (release) {
            STATE->lock = FREE;
            invalidate(scr);
            if (x >= box.x1 - 8 && x <= box.x2 + 8 && y >= box.y1 - 8 && y <= box.y2 + 8)
                nav_back(scene);
        }
        *level = 0;
    }
}

/* Zoom Step shares the native Shoot slot in the LVGL group. Insert a
 * distinct, drawn focus stop between Shoot and its next native item. */
__attribute__((noinline))
static void power_encoder_read(void *driver, void *data) {
    void *group = PTR(0x20001058);
    void *shoot = PTR(0x1000ff88);
    void *focused = lv_group_get_focused(group);
    volatile int *delta = (volatile int *)0x20000094;
    if (MEM8(0x20000be3) == 3 && MEM8(0x20000a23) == 1 && !*delta) {
        void *list = PTR(0x20000cd4);
        if (focused && focused == lv_obj_get_child(list, -1)) {
            native_encoder(driver, data);
            uint8_t *level = (uint8_t *)data + 0x0e;
            if (*level) STATE->flags |= ZF_STEP_SET;
            else if (STATE->flags & ZF_STEP_SET) {
                STATE->flags &= (uint8_t)~ZF_STEP_SET;
                scene3_info_cb(NULL);
            }
            *level = 0;
            return;
        }
    }
    /* Only leave the preset strip at its first control. Its internal
     * five-control wheel navigation remains entirely native. */
    int reverse_from_preset = focused && focused == PTR(0x1000fdd0) &&
                              MEM8(0x1000fddc) <= 1 && *delta < 0;
    int selected = 0;
    if (!shoot || (focused != shoot && !reverse_from_preset) || !step_bounds(NULL)) {
        set_drawer_step_focus(0);
        STATE->flags &= (uint8_t)~ZF_DRAWER_SET;
    } else if (reverse_from_preset) {
        lv_group_focus_obj(shoot);
        set_drawer_step_focus(1);
        selected = 1;
        *delta = 0;
    } else {
        selected = (STATE->flags & ZF_DRAWER_STEP) != 0;
        if (*delta && (selected || *delta > 0)) {
            int hold = !selected || *delta < 0;
            selected = !selected;
            set_drawer_step_focus(selected);
            if (hold) *delta = 0;
        }
    }

    native_encoder(driver, data);
    uint8_t *pressed = (uint8_t *)data + 0x0e;
    if (!selected && link_bounds(NULL) && focused == PTR(0x20001948) && !*delta) {
        if (*pressed) STATE->flags |= ZF_STEP_SET;
        else if (STATE->flags & ZF_STEP_SET) {
            STATE->flags &= (uint8_t)~ZF_STEP_SET;
            change_page(LINK);
        }
        *pressed = 0;
        return;
    }
    STATE->flags &= (uint8_t)~ZF_STEP_SET;
    if (!selected && !(STATE->flags & ZF_DRAWER_SET)) return;

    if (*pressed && selected) {
        STATE->flags |= ZF_DRAWER_SET;
    } else if (!*pressed && (STATE->flags & ZF_DRAWER_SET)) {
        STATE->flags &= (uint8_t)~ZF_DRAWER_SET;
        if (selected) change_page(STEP);
    }
    *pressed = 0;
    if (selected) ((int16_t *)data)[6] = 0;
}

static void read_encoder_sample(void *driver, void *data, int local_delta) {
    if (local_delta) *(volatile int *)0x20000094 = 0;
    native_encoder(driver, data);
    if (local_delta) ((int16_t *)data)[6] = 0;
}

static void link_anim_step(void) {
    if (!(STATE->drag_flags & LINK_F_ANIM)) return;
    int revealing = STATE->drag_flags & LINK_F_REVEAL_GR;
    int leaving = STATE->drag_flags & LINK_F_EXIT_GR;
    int target = (revealing ? leaving : (STATE->drag_flags & LINK_F_PANE_TUNE)) ? HEIGHT : 0;
    int cur = (int)STATE->power_tap_focus;
    int diff = target - cur;
    int step = (magnitude(diff) + 1) / 2;
    if (step < 24) step = 24;
    if (magnitude(diff) <= step) {
        STATE->power_tap_focus = (uint8_t)target;
        STATE->drag_flags &= (uint8_t)~LINK_F_ANIM;
        if (revealing) {
            STATE->drag_flags &= (uint8_t)~LINK_F_REVEAL_GR;
            STATE->power_tap_focus = HEIGHT;
            if (leaving) {
                link_exit_to_power(1);
                return;
            } else {
                STATE->drag_flags |= LINK_F_PANE_TUNE;
            }
        }
    } else {
        STATE->power_tap_focus = (uint8_t)(cur + (diff > 0 ? step : -step));
    }
    invalidate(top_layer());
}

__attribute__((noinline))
static void link_encoder_read(void *driver, void *data) {
    int settling = STATE->drag_flags & LINK_F_ANIM;
    link_anim_step();
    int delta = *(volatile int *)0x20000094;
    read_encoder_sample(driver, data, 1);
    uint8_t *level = (uint8_t *)data + 0x0e;
    if (settling || (STATE->drag_flags & (LINK_F_VDRAG | LINK_F_WAIT_SET))) {
        STATE->flags &= (uint8_t)~ZF_STEP_SET;
        if (*level) STATE->drag_flags |= LINK_F_WAIT_SET;
        else STATE->drag_flags &= (uint8_t)~LINK_F_WAIT_SET;
        *level = 0;
        return;
    }
    if (!(*level || (STATE->flags & ZF_STEP_SET)) && delta) {
        if (STATE->drag_flags & LINK_F_PANE_TUNE) {
            link_apply_delta((STATE->drag_flags & LINK_F_SCOPE_SEL) != 0, delta > 0 ? 1 : -1);
        } else {
            int f = (int)STATE->drag_vel + delta;
            while (f < 0) f += 20;
            while (f >= 20) f -= 20;
            STATE->drag_vel = (uint8_t)f;
            invalidate(top_layer());
        }
    }
    if (*level && !(STATE->flags & ZF_STEP_SET)) {
        STATE->flags |= ZF_STEP_SET;
        link_set_tick_set((uint16_t)(lv_tick_get() & 0x7FFFU));
    } else if (!*level && (STATE->flags & ZF_STEP_SET)) {
        STATE->flags &= (uint8_t)~ZF_STEP_SET;
        uint16_t elapsed = ((uint16_t)(lv_tick_get() & 0x7FFFU) - link_set_tick_get()) & 0x7FFFU;
        if (elapsed >= 430U) {
            link_show_pane(!(STATE->drag_flags & LINK_F_PANE_TUNE));
        } else if (STATE->drag_flags & LINK_F_PANE_TUNE) {
            STATE->drag_flags ^= LINK_F_SCOPE_SEL;
            LINK_RESET->scope_all = (STATE->drag_flags & LINK_F_SCOPE_SEL) == 0;
            invalidate(top_layer());
        } else {
            link_activate(STATE->drag_vel == 19U ? 24U : STATE->drag_vel);
        }
    }
    *level = 0;
}

#if SELECTIVE_RADIO_ENABLE
__attribute__((noinline))
static void focus_encoder_read(void *driver, void *data) {
    int delta = *(volatile int *)0x20000094;
    read_encoder_sample(driver, data, 1);
    uint8_t *level = (uint8_t *)data + 0x0e;
    if (delta) {
        focus_cursor_move(delta);
        invalidate(top_layer());
    }
    if (*level && !(STATE->flags & ZF_STEP_SET)) {
        STATE->flags |= ZF_STEP_SET;
        unsigned group = FOCUS_STATE->cursor;
        if (group < 17U && link_group_selectable(group)) focus_toggle(group);
    } else if (!*level) {
        STATE->flags &= (uint8_t)~ZF_STEP_SET;
    }
    *level = 0;
}
#endif

__attribute__((noinline))
static void step_encoder_read(void *driver, void *data) {
    int delta = *(volatile int *)0x20000094;
    read_encoder_sample(driver, data, 1);
    uint8_t *level = (uint8_t *)data + 0x0e;
    if (delta) {
        choose_step(1, bound((int)step_index() + delta, 0, 3), 0);
    }
    if (*level && !(STATE->flags & ZF_STEP_SET)) STATE->flags |= ZF_STEP_SET;
    else if (!*level && (STATE->flags & ZF_STEP_SET)) {
        STATE->flags &= (uint8_t)~ZF_STEP_SET;
        change_page(POWER);
    }
    *level = 0;
}

__attribute__((section(".reclaim.receiver")))
void encoder_read(void *driver, void *data) {
    sync_input_page();
    if (LINK_RESET->reserved_bits & 2U) {
        read_encoder_sample(driver, data, 1);
        uint8_t *level = (uint8_t *)data + 0x0e;
        if (!*level) LINK_RESET->reserved_bits &= ~2U;
        *level = 0;
        return;
    }
    if (STATE->page == POWER) {
        power_encoder_read(driver, data);
        return;
    }
#if SELECTIVE_RADIO_ENABLE
    if (STATE->page == FOCUS) {
        focus_encoder_read(driver, data);
        return;
    }
#endif
    if (STATE->page == LINK) {
        link_encoder_read(driver, data);
        return;
    }
    if (STATE->page == STEP) {
        step_encoder_read(driver, data);
        return;
    }

    if (STATE->page != ZOOM) {
        read_encoder_sample(driver, data, 1);
        ((uint8_t *)data)[0x0e] = 0;
        return;
    }

    /* STATE->page == ZOOM: native wheel ring when white, local Zoom adjust when yellow,
     * local SET toggles yellow edit and never exits Zoom or touches Power. */
    void *g = PTR(0x20001058);
    void *root = PTR(0x200019e8);
    void *foc = lv_group_get_focused(g);
    if (g && lv_obj_is_valid(root) && row_to_remote_group(foc) < 0) {
        void *fix = focus_visible_zoom_row(g, root, NULL, 0);
        if (fix) foc = fix;
    }

    int editing = lv_group_get_editing(g);
    int raw_delta = *(volatile int *)0x20000094;

    /* Mirror wheel-wrap off-screen edit handoff: if yellow row scrolled off-screen, exit edit first */
    if (editing && raw_delta && lv_obj_is_valid(root) && foc && !row_is_visible(root, foc)) {
        const Area *ra = (const Area *)((const uint8_t *)root + 0x14);
        const Area *ca = (const Area *)((const uint8_t *)foc + 0x14);
        int pick_last = ca->y1 > ra->y2;
        void *fix = focus_visible_zoom_row(g, root, foc, pick_last);
        if (fix) {
            foc = fix;
            editing = 0;
        }
    }

    /* Native ring always consumes the sample. Local editing owns its delta. */
    read_encoder_sample(driver, data, editing);
    if (editing && raw_delta) {
        int grp = row_to_remote_group(foc);
        if (grp >= 0) step_zoom((unsigned)grp, bound(-raw_delta, -3, 3));
    }

    uint8_t *level = (uint8_t *)data + 0x0e;
    if (*level) {
        if (!(STATE->flags & ZF_SET_DOWN)) {
            STATE->flags |= ZF_SET_DOWN;
            STATE->flags &= (uint8_t)~ZF_SET_LONG;
            STATE->set_tick = (uint16_t)lv_tick_get();
        } else if (!(STATE->flags & ZF_SET_LONG)) {
            uint16_t now = (uint16_t)lv_tick_get();
            if ((uint16_t)(now - STATE->set_tick) >= ZOOM_SET_LONG_MS) {
                STATE->flags |= ZF_SET_LONG;
            }
        }
    } else if (STATE->flags & ZF_SET_DOWN) {
        int was_long = (STATE->flags & ZF_SET_LONG) != 0;
        STATE->flags &= (uint8_t)~(ZF_SET_DOWN | ZF_SET_LONG);
        if (!was_long && g && foc && row_to_remote_group(foc) >= 0) {
            zoom_set_editing(g, foc, !lv_group_get_editing(g));
            zoom_refresh_row(foc);
        }
    }
    *level = 0;
}

/* =========================================================================
 * Preset storage (0x0800B000..0x0800B5FF) & preset handler with 16-group zoom
 * ========================================================================= */

#define PRESET_BASE_ADDR      0x1000FDC0U
#define PRESET_OFF_SLOT       0x00U
#define PRESET_OFF_CONFIRM    0x01U
#define PRESET_OFF_RADIO_PEND 0x02U
#define PRESET_OFF_STATE      0x03U
#define PRESET_OFF_CURSOR     0x04U
#define PRESET_OFF_ERROR      0x05U
#define PRESET_OFF_V2_MASK    0x06U
#define PRESET_OFF_RECORDS    0x20U

#define PRESET_SLOTS          8U
#define PRESET_REC_SIZE       40U
#define PRESET_VALID_MAGIC    0xA5U

#define JOURNAL_BASE          0x0800B000U
#define JOURNAL_SIZE          0x600U
#define JOURNAL_MAGIC         0x49545031U /* "ITP1" */
#define JOURNAL_REC_V1        0x53540100U
#define JOURNAL_REC_V2        0x53540200U
#define JOURNAL_REC_SR        0x53540210U
#define JOURNAL_REC_STEP      0x53540220U /* low 3 bits: cap index + increment */
#define JOURNAL_REC_DEL_BIT   0x08U
#define JOURNAL_ENTRY_SIZE    48U
#define JOURNAL_CAP           31U

#define NATIVE_JOURNAL_ADDR   0x0800B800U
#define NATIVE_IDX_ADDR       0x2000081EU
#define NATIVE_SHADOW_ADDR    0x200011A8U

#define RAM_MODE_BASE         0x20000AFAU
#define RAM_POWER_BASE        0x1000FF20U
#define RAM_FEC_BASE          0x20000B26U
#define RAM_MOUNT_IDX         0x200000C9U
#define RAM_EXTRA_BASE        0x1000FFA0U
#define RAM_MODE_MIRROR       0x1000FFC0U
#define MIRROR_STRIDE         6U

#define MODE_TTL              0U
#define MODE_M                1U
#define MODE_OFF              2U
#define MODE_SENTINEL         0xFFU
#define MAX_POWER_VAL         130U
#define MAX_MANUAL_POWER      100U

#define ZOOM_UNCONFIGURED     0x0FU

enum {
    ACT_CYCLE = 0,
    ACT_APPLY = 1,
    ACT_SAVE = 2,
    ACT_STATUS = 3,
    ACT_CANCEL = 4,
    ACT_RETRY = 5,
    ACT_DELETE = 6,
    ACT_CLEAR_GROUPS = 7
};

__attribute__((noinline))
static uint32_t journal_fnv(const uint8_t *buf, unsigned length) {
    uint32_t h = 0x811c9dc5U;
    for (unsigned i = 0; i < length; ++i) {
        h ^= buf[i];
        h *= 0x01000193U;
    }
    return h;
}

static uint32_t fnv1a_44(const uint8_t *buf) {
    uint32_t h = journal_fnv(buf, 44U);
    return h == 0xFFFFFFFFU ? 0xFFFFFFFEU : h;
}

static void apply_step(unsigned code) {
    LINK_RESET->saved_step = code;
    STATE->cap = 70 + (code & 3U) * 10;
    MEM8(0x20000115) = code >> 2;
}

static unsigned read_step(void) {
    unsigned code = 7; /* 1/1024, 0.3 */
    if (*(const volatile uint32_t *)JOURNAL_BASE == JOURNAL_MAGIC) {
        for (unsigned i = JOURNAL_CAP; i; --i) {
            const uint32_t *rec = (const uint32_t *)(JOURNAL_BASE + 16 + (i-1)*JOURNAL_ENTRY_SIZE);
            if ((rec[0] & ~7U) == JOURNAL_REC_STEP && fnv1a_44((const uint8_t *)rec) == rec[11]) {
                code = rec[0] & 7U;
                break;
            }
        }
    }
    return code;
}

static int is_erased_range(uint32_t addr, unsigned len) {
    const volatile uint32_t *p = (const volatile uint32_t *)addr;
    for (unsigned i = 0; i < len / 4U; ++i) {
        if (p[i] != 0xFFFFFFFFU) return 0;
    }
    return 1;
}

static int is_zero_range(const uint8_t *buf, unsigned len) {
    for (unsigned i = 0; i < len; ++i) {
        if (buf[i] != 0) return 0;
    }
    return 1;
}

__attribute__((noinline))
static void zero_bytes(uint8_t *dst, unsigned len) {
    for (unsigned i = 0; i < len; ++i) dst[i] = 0;
}

__attribute__((noinline))
static void copy_bytes(uint8_t *dst, const uint8_t *src, unsigned len) {
    for (unsigned i = 0; i < len; ++i) dst[i] = src[i];
}

static int flash_prog_word(uint32_t dest, uint32_t word) {
    *(volatile uint32_t *)0x40023c0cU = 0xf3U;
    if (NATIVE(int (*)(uint32_t, uint32_t, uint32_t, uint32_t), 0x08019dbc)(2U, dest, word, 0U) != 0) {
        return 1;
    }
    return *(const volatile uint32_t *)dest != word;
}

static uint8_t *preset_slot_ptr(unsigned slot) {
    return (uint8_t *)(PRESET_BASE_ADDR + PRESET_OFF_RECORDS + slot * PRESET_REC_SIZE);
}

void journal_load(void) {
    volatile uint8_t *base = (volatile uint8_t *)PRESET_BASE_ADDR;
    if (base[PRESET_OFF_STATE] != 0) return;

    uint32_t hdr = *(const volatile uint32_t *)JOURNAL_BASE;
    if (hdr == 0xFFFFFFFFU) {
        if (!is_erased_range(JOURNAL_BASE, JOURNAL_SIZE)) {
            base[PRESET_OFF_STATE] = 2U;
            return;
        }
        base[PRESET_OFF_STATE] = 1U;
        base[PRESET_OFF_CURSOR] = 0U;
        base[PRESET_OFF_V2_MASK] = 0U;
        return;
    }

    if (hdr != JOURNAL_MAGIC ||
        !is_erased_range(JOURNAL_BASE + 4U, 12U) ||
        !is_erased_range(JOURNAL_BASE + 0x5E0U, 32U)) {
        base[PRESET_OFF_STATE] = 2U;
        return;
    }

    zero_bytes((uint8_t *)(PRESET_BASE_ADDR + PRESET_OFF_RECORDS), PRESET_SLOTS * PRESET_REC_SIZE);
    base[PRESET_OFF_V2_MASK] = 0U;

    unsigned cursor = 0U;
    for (unsigned idx = 0; idx < JOURNAL_CAP; ++idx) {
        uint32_t entry_addr = JOURNAL_BASE + 0x10U + idx * JOURNAL_ENTRY_SIZE;
        if (is_erased_range(entry_addr, JOURNAL_ENTRY_SIZE)) continue;

        cursor = idx + 1U;
        const uint8_t *entry = (const uint8_t *)entry_addr;
        uint32_t word0 = *(const uint32_t *)entry;
        int is_v1 = (word0 & ~0xFU) == JOURNAL_REC_V1;
        int is_v2 = (word0 & ~0x7U) == JOURNAL_REC_V2;
        if (!is_v1 && !is_v2) {
            if ((word0 & JOURNAL_REC_V1) == JOURNAL_REC_V1 ||
                (word0 & JOURNAL_REC_V2) == JOURNAL_REC_V2) {
                continue; /* SR, step settings or partially programmed entry */
            }
            base[PRESET_OFF_STATE] = 2U;
            return;
        }

        uint32_t expected_fnv = fnv1a_44(entry);
        uint32_t stored_fnv = *(const uint32_t *)(entry + 44U);
        if (expected_fnv != stored_fnv) continue;

        unsigned slot = word0 & 7U;
        uint8_t *dst = preset_slot_ptr(slot);
        uint8_t bit = (uint8_t)(1U << slot);

        if (word0 & JOURNAL_REC_DEL_BIT) {
            if (is_zero_range(entry + 4U, PRESET_REC_SIZE)) {
                zero_bytes(dst, PRESET_REC_SIZE);
                base[PRESET_OFF_V2_MASK] &= (uint8_t)~bit;
            }
            continue;
        }

        if (entry[43U] != PRESET_VALID_MAGIC) continue;
        copy_bytes(dst, entry + 4U, PRESET_REC_SIZE);
        if (is_v2) base[PRESET_OFF_V2_MASK] |= bit;
        else base[PRESET_OFF_V2_MASK] &= (uint8_t)~bit;
    }

    base[PRESET_OFF_STATE] = 1U;
    base[PRESET_OFF_CURSOR] = (uint8_t)cursor;
}

/* Program only the immutable words. SR reserves its last word for monotonic
 * status updates. The cursor consumes an attempted slot even on torn writes. */
__attribute__((noinline, section(".reclaim.journal")))
static int journal_program(const uint32_t *buf, unsigned words, uint32_t *addr_out) {
    volatile uint8_t *base = (volatile uint8_t *)PRESET_BASE_ADDR;
    if (base[PRESET_OFF_STATE] == 0U) journal_load();
    if (base[PRESET_OFF_STATE] != 1U) return 1;

    unsigned cursor = base[PRESET_OFF_CURSOR];
    if (cursor >= JOURNAL_CAP) return 2;

    uint32_t entry_addr = JOURNAL_BASE + 0x10U + cursor * JOURNAL_ENTRY_SIZE;
    if (!is_erased_range(entry_addr, JOURNAL_ENTRY_SIZE)) return 1;

    uint32_t primask;
    __asm__ volatile("mrs %0, primask\n\tcpsid i" : "=r"(primask) :: "memory");
    int err = 0;
    if (NATIVE(int (*)(void), 0x08019e80)() != 0) {
        __asm__ volatile("msr primask, %0" :: "r"(primask) : "memory");
        return 1;
    }

    uint32_t hdr = *(const volatile uint32_t *)JOURNAL_BASE;
    if (hdr != JOURNAL_MAGIC) {
        if (hdr != 0xFFFFFFFFU || flash_prog_word(JOURNAL_BASE, JOURNAL_MAGIC) != 0) {
            err = 1;
        }
    }
    if (!err) {
        for (unsigned w = 0U; w < words; ++w) {
            if (flash_prog_word(entry_addr + w * 4U, buf[w]) != 0) {
                base[PRESET_OFF_CURSOR] = (uint8_t)(cursor + 1U);
                err = 1;
                break;
            }
        }
    }

    NATIVE(void (*)(void), 0x08019da8)();
    __asm__ volatile("msr primask, %0" :: "r"(primask) : "memory");
    if (err) return 1;

    base[PRESET_OFF_CURSOR] = (uint8_t)(cursor + 1U);
    if (addr_out) *addr_out = entry_addr;
    return 0;
}

__attribute__((noinline, section(".reclaim.journal")))
static int journal_append(unsigned slot, const uint8_t *rec, int is_v2) {
    if (slot >= 2U * PRESET_SLOTS) return 1;
    uint32_t buf[12];
    uint8_t *bbuf = (uint8_t *)buf;
    if (!rec) {
        buf[0] = slot < PRESET_SLOTS ? (JOURNAL_REC_V1 | JOURNAL_REC_DEL_BIT | slot)
                                     : (JOURNAL_REC_STEP | (slot & 7U));
        zero_bytes(bbuf + 4U, PRESET_REC_SIZE);
    } else {
        if (rec[39U] != PRESET_VALID_MAGIC) return 1;
        buf[0] = (is_v2 ? JOURNAL_REC_V2 : JOURNAL_REC_V1) | slot;
        copy_bytes(bbuf + 4U, rec, PRESET_REC_SIZE);
    }
    buf[11] = fnv1a_44(bbuf);

    int rc = journal_program(buf, 12U, NULL);
    if (rc) return rc;
    volatile uint8_t *base = (volatile uint8_t *)PRESET_BASE_ADDR;
    if (slot >= PRESET_SLOTS) return 0;
    uint8_t *dst = preset_slot_ptr(slot);
    uint8_t bit = (uint8_t)(1U << slot);
    if (!rec) {
        zero_bytes(dst, PRESET_REC_SIZE);
        base[PRESET_OFF_V2_MASK] &= (uint8_t)~bit;
    } else {
        copy_bytes(dst, bbuf + 4U, PRESET_REC_SIZE);
        if (is_v2) base[PRESET_OFF_V2_MASK] |= bit;
        else base[PRESET_OFF_V2_MASK] &= (uint8_t)~bit;
    }
    return 0;
}

static int journal_rewrite_after_erase(unsigned saved_step) {
    volatile uint8_t *base = (volatile uint8_t *)PRESET_BASE_ADDR;
    if (base[PRESET_OFF_STATE] == 2U) return 1;
    if (!is_erased_range(JOURNAL_BASE, JOURNAL_SIZE)) return 1;

    base[PRESET_OFF_STATE] = 1U;
    base[PRESET_OFF_CURSOR] = 0U;
    uint8_t v2_mask = base[PRESET_OFF_V2_MASK];

    for (unsigned slot = 0U; slot < PRESET_SLOTS; ++slot) {
        const uint8_t *src = preset_slot_ptr(slot);
        if (src[39U] != PRESET_VALID_MAGIC) continue;
        if (journal_append(slot, src, (v2_mask >> slot) & 1U) != 0) return 1;
    }
    return saved_step == 7 ? 0 : journal_append(8U + saved_step, NULL, 0);
}

static void journal_clear_cache_after_factory(void) {
    volatile uint8_t *base = (volatile uint8_t *)PRESET_BASE_ADDR;
    zero_bytes((uint8_t *)(PRESET_BASE_ADDR + PRESET_OFF_RECORDS), PRESET_SLOTS * PRESET_REC_SIZE);
    base[PRESET_OFF_STATE] = 0U;
    base[PRESET_OFF_CURSOR] = 0U;
    base[PRESET_OFF_ERROR] = 0U;
    base[PRESET_OFF_CONFIRM] = 0U;
    base[PRESET_OFF_V2_MASK] = 0U;
}

#if SELECTIVE_RADIO_ENABLE
uint8_t sr_fec_raw_to_idx(uint8_t fec_raw) {
    return (uint8_t)fec_raw_to_idx(fec_raw);
}

/* Return the last valid SR record, even when it has already retired.
 * Payload and checksum are immutable. Only status can be programmed later. */
__attribute__((noinline, section(".reclaim.receiver")))
const uint32_t *sr_latest_record(void) {
    if (*(const volatile uint32_t *)JOURNAL_BASE != JOURNAL_MAGIC) return NULL;
    for (unsigned i = JOURNAL_CAP; i > 0; --i) {
        const uint32_t *rec = (const uint32_t *)(JOURNAL_BASE + 0x10U + (i-1U)*JOURNAL_ENTRY_SIZE);
        if (rec[0] == JOURNAL_REC_SR && journal_fnv((const uint8_t *)rec, 40U) == rec[10]) return rec;
    }
    return NULL;
}

int sr_journal_write_snapshot(const uint8_t *payload36, uint32_t *entry_addr_out) {
    if (!payload36) return 1;
    uint32_t buf[12];
    buf[0] = JOURNAL_REC_SR;
    copy_bytes((uint8_t *)&buf[1], payload36, 36U);
    buf[10] = journal_fnv((const uint8_t *)buf, 40U);
    return journal_program(buf, 11U, entry_addr_out);
}

int sr_journal_clear_status_bit(uint32_t entry_addr, uint32_t bit_mask) {
    if (entry_addr < JOURNAL_BASE + 0x10U || entry_addr >= JOURNAL_BASE + 0x5E0U) return 1;
    if (*(const volatile uint32_t *)entry_addr != JOURNAL_REC_SR) return 1;
    uint32_t word_addr = entry_addr + 44U;
    uint32_t cur = *(const volatile uint32_t *)word_addr;
    uint32_t next = cur & ~bit_mask;
    if (next == cur) return 0;

    uint32_t primask;
    __asm__ volatile("mrs %0, primask\n\tcpsid i" : "=r"(primask) :: "memory");
    int err = 0;
    if (NATIVE(int (*)(void), 0x08019e80)() != 0) {
        __asm__ volatile("msr primask, %0" :: "r"(primask) : "memory");
        return 1;
    }
    if (*(const volatile uint32_t *)entry_addr != JOURNAL_REC_SR ||
        flash_prog_word(word_addr, next) != 0) {
        err = 1;
    }
    NATIVE(void (*)(void), 0x08019da8)();
    __asm__ volatile("msr primask, %0" :: "r"(primask) : "memory");
    if (err) return 1;

    return ((*(const volatile uint32_t *)word_addr) & bit_mask) ? 1 : 0;
}

__attribute__((noinline, section(".reclaim.receiver")))
int sr_journal_has_pending(void) {
    const uint32_t *rec = sr_latest_record();
    /* A failed first status write still leaves the live radio session holding this slot. */
    return rec && (rec[11] & 0x10000U) &&
           ((uint16_t)rec[11] != 0xffffU || selective_radio_owns_snapshot((uint32_t)rec));
}
#endif

__attribute__((noinline, section(".reclaim.journal")))
static int storage_commit(unsigned slot, const uint8_t *rec, int is_v2) {
    volatile uint8_t *base = (volatile uint8_t *)PRESET_BASE_ADDR;
    if (rec) {
        int cached_v2 = (base[PRESET_OFF_V2_MASK] >> slot) & 1U;
        if (cached_v2 == is_v2) {
            const uint8_t *cached = preset_slot_ptr(slot);
            int same = 1;
            for (unsigned i = 0; i < PRESET_REC_SIZE; ++i) {
                if (cached[i] != rec[i]) {
                    same = 0;
                    break;
                }
            }
            if (same) return 0;
        }
    }

    int rc = journal_append(slot, rec, is_v2);
    if (rc != 2) return rc;

#if SELECTIVE_RADIO_ENABLE
    if (sr_journal_has_pending()) return 1;
#endif
    NATIVE(int (*)(void), 0x08017d68)(); /* OEM_ERASE */
    if (*(const volatile uint32_t *)JOURNAL_BASE != 0xFFFFFFFFU ||
        *(const volatile uint32_t *)NATIVE_JOURNAL_ADDR != 0xFFFFFFFFU) {
        return 1;
    }

    MEM8(NATIVE_IDX_ADDR) = 0U;
    NATIVE(void (*)(uint32_t), 0x0802a204)(0U); /* OEM_WRITE(idx=0) */
    const volatile uint32_t *nj = (const volatile uint32_t *)NATIVE_JOURNAL_ADDR;
    const volatile uint32_t *ns = (const volatile uint32_t *)NATIVE_SHADOW_ADDR;
    unsigned words = 0;
    while (words < 20U && nj[words] == ns[words]) ++words;

    if (journal_rewrite_after_erase(LINK_RESET->saved_step) != 0 || words != 20U) return 1;
    return journal_append(slot, rec, is_v2);
}

static void flush_step(void) {
    unsigned code = step_index() | (MEM8(0x20000115) ? 4U : 0U);
    if (code == LINK_RESET->saved_step || storage_commit(8U + code, NULL, 0) == 0) {
        LINK_RESET->saved_step = code;
        LINK_RESET->step_dirty = 0;
    } else {
        /* Rate-limit retry, including a full journal awaiting RF recovery. */
        LINK_RESET->step_tick = lv_tick_get() >> 4;
    }
}

int storage_preserve_sector(void) {
    unsigned saved_step = read_step(); /* Boot repair may precede UI initialization. */
    journal_load();
    int rc = NATIVE(int (*)(void), 0x08017d68)(); /* OEM_ERASE */
    return rc ? rc : journal_rewrite_after_erase(saved_step);
}

int storage_factory_erase(void) {
    int rc = NATIVE(int (*)(void), 0x08017d68)(); /* OEM_ERASE */
    if (rc == 0) {
        journal_clear_cache_after_factory();
        apply_step(7);
        LINK_RESET->step_dirty = 0;
    }
    return rc;
}

static uint8_t clamp_save_power(uint8_t p) {
    if (p > MAX_POWER_VAL) p = 70U;
    if (p > MAX_MANUAL_POWER) p = MAX_MANUAL_POWER;
    return p;
}

static uint8_t clamp_apply_power(uint8_t p) {
    uint8_t cap = (uint8_t)active_cap();
    return p > cap ? cap : p;
}

static void preset_sync_radio(volatile uint8_t *base) {
    int ok = NATIVE(int (*)(void), 0x0809f5fc)();
    base[PRESET_OFF_RADIO_PEND] = ok ? 0U : 1U;
}

/* Clear local live Zoom state without a synchronous RF B2 burst. */
static void preset_clear_zoom(void) {
    for (unsigned i = 0; i < 16U; ++i) {
        STATE->zoom[i] = 0U;
        STATE->sent[i] = 0U;
    }
    STATE->managed = 0U;
    if (STATE->page == ZOOM) zoom_refresh_view();
    else if (STATE->screen) invalidate(STATE->screen);
}

static void preset_do_clear_groups(volatile uint8_t *base) {
    base[PRESET_OFF_CONFIRM] = 0U;
    preset_clear_zoom();

    unsigned mount = MEM8(RAM_MOUNT_IDX);
    unsigned native_count = mount ? 5U : 4U;
    for (unsigned i = 0; i < native_count; ++i) {
        MEM8(RAM_MODE_BASE + i) = MODE_OFF;
        MEM8(RAM_MODE_MIRROR + i * MIRROR_STRIDE) = MODE_OFF;
        MEM8(RAM_POWER_BASE + i) = 70U;
        MEM8(RAM_FEC_BASE + i) = 0x12U;
    }
    for (unsigned i = 0; i < 12U; ++i) {
        MEM8(RAM_EXTRA_BASE + i * 2U) = MODE_OFF;
        MEM8(RAM_EXTRA_BASE + i * 2U + 1U) = 70U;
    }
    preset_sync_radio(base);
}

static void preset_do_save(volatile uint8_t *base, unsigned slot, const uint8_t *rec) {
    base[PRESET_OFF_ERROR] = 0U;
    if (base[PRESET_OFF_STATE] != 1U) return;
    if (rec[39U] == PRESET_VALID_MAGIC && base[PRESET_OFF_CONFIRM] == 0U) {
        base[PRESET_OFF_CONFIRM] = 1U;
        return;
    }
    base[PRESET_OFF_CONFIRM] = 0U;

    uint8_t buf[PRESET_REC_SIZE];
    zero_bytes(buf, PRESET_REC_SIZE);

    unsigned mount = MEM8(RAM_MOUNT_IDX);
    uint32_t mode_bits = 0U;
    for (unsigned i = 0; i < 4U; ++i) {
        unsigned idx = i + mount;
        uint8_t m = MEM8(RAM_MODE_BASE + idx);
        if (m > MODE_OFF) m = MODE_OFF;
        mode_bits |= (uint32_t)m << (i * 2U);
        buf[i] = clamp_save_power(MEM8(RAM_POWER_BASE + idx));
        buf[5U + i] = MEM8(RAM_FEC_BASE + idx);
    }
    if (mount == 0U) {
        mode_bits |= 3U << 8U; /* Canon M sentinel */
        buf[4] = 0U;
        buf[9] = 0U;
    } else {
        uint8_t m = MEM8(RAM_MODE_BASE);
        if (m > MODE_OFF) m = MODE_OFF;
        mode_bits |= (uint32_t)m << 8U;
        buf[4] = clamp_save_power(MEM8(RAM_POWER_BASE));
        buf[9] = MEM8(RAM_FEC_BASE);
    }
    for (unsigned i = 0; i < 12U; ++i) {
        uint8_t m = MEM8(RAM_EXTRA_BASE + i * 2U);
        if (m != MODE_M) mode_bits |= 1U << (10U + i); /* 0 = M, 1 = OFF */
        buf[10U + i] = clamp_save_power(MEM8(RAM_EXTRA_BASE + i * 2U + 1U));
    }
    buf[22U] = (uint8_t)(mode_bits & 0xFFU);
    buf[23U] = (uint8_t)((mode_bits >> 8U) & 0xFFU);
    buf[24U] = (uint8_t)((mode_bits >> 16U) & 0xFFU);

    for (unsigned i = 0; i < 16U; ++i) {
        uint8_t nib = ZOOM_UNCONFIGURED;
        if ((STATE->managed & (1U << i)) && zoom_choice(i) <= 9U) {
            nib = zoom_choice(i);
        }
        if (i & 1U) buf[25U + (i >> 1U)] |= (uint8_t)(nib << 4U);
        else buf[25U + (i >> 1U)] = nib;
    }
    buf[39U] = PRESET_VALID_MAGIC;

    base[PRESET_OFF_ERROR] = (uint8_t)storage_commit(slot, buf, 1);
}

static void preset_do_apply(volatile uint8_t *base, unsigned slot, const uint8_t *rec) {
    base[PRESET_OFF_CONFIRM] = 0U;
    if (rec[39U] != PRESET_VALID_MAGIC) return;

    int is_v2 = (base[PRESET_OFF_V2_MASK] >> slot) & 1U;
    unsigned mount = MEM8(RAM_MOUNT_IDX);

    uint32_t mode_bits = 0;
    if (!is_v2) {
        /* Legacy v1 validation */
        for (unsigned i = 0; i < 4U; ++i) {
            if (rec[i * 3U] > MODE_OFF) return;
            if (rec[i * 3U + 1U] > MAX_POWER_VAL) return;
        }
        uint8_t m_mode = rec[12U];
        if (m_mode != MODE_SENTINEL && m_mode > MODE_OFF) return;
        if (rec[13U] > MAX_POWER_VAL) return;
        for (unsigned i = 0; i < 12U; ++i) {
            uint8_t em = rec[15U + i * 2U];
            uint8_t ep = rec[15U + i * 2U + 1U];
            if (em < MODE_M || em > MODE_OFF || ep > MAX_POWER_VAL) return;
        }
    } else {
        /* v2 validation */
        for (unsigned i = 0; i < 5U; ++i) {
            if (rec[i] > MAX_POWER_VAL) return;
        }
        for (unsigned i = 0; i < 12U; ++i) {
            if (rec[10U + i] > MAX_POWER_VAL) return;
        }
        mode_bits = (uint32_t)rec[22U] | ((uint32_t)rec[23U] << 8U) | ((uint32_t)rec[24U] << 16U);
        if (mode_bits >> 22U) return;
        for (unsigned i = 0; i < 4U; ++i) {
            if (((mode_bits >> (i * 2U)) & 3U) > MODE_OFF) return;
        }
        for (unsigned i = 33U; i < 39U; ++i) {
            if (rec[i] != 0U) return;
        }
        for (unsigned i = 0; i < 16U; ++i) {
            uint8_t nib = (rec[25U + (i >> 1U)] >> ((i & 1U) * 4U)) & 0x0FU;
            if (nib > 9U && nib != ZOOM_UNCONFIGURED) return;
        }

    }

    /* Both record formats restore the same live power and mode fields. */
    for (unsigned i = 0; i < 5U; ++i) {
        int local = i == 4U;
        if (local && mount == 0U) break;
        unsigned idx = local ? 0U : i + mount;
        unsigned legacy = i * 3U;
        uint8_t m = is_v2 ? (uint8_t)((mode_bits >> (i * 2U)) & 3U) : rec[legacy];
        if ((local && m > MODE_OFF) || (i == 3U && mount != 0U && m == MODE_TTL))
            m = MODE_OFF;
        MEM8(RAM_MODE_BASE + idx) = m;
        MEM8(RAM_MODE_MIRROR + idx * MIRROR_STRIDE) = m;
        MEM8(RAM_POWER_BASE + idx) = clamp_apply_power(is_v2 ? rec[i] : rec[legacy + 1U]);
        MEM8(RAM_FEC_BASE + idx) = is_v2 ? rec[5U + i] : rec[legacy + 2U];
    }
    for (unsigned i = 0; i < 12U; ++i) {
        unsigned legacy = 15U + i * 2U;
        uint8_t mode = is_v2 ? (((mode_bits >> (10U + i)) & 1U) ? MODE_OFF : MODE_M)
                             : rec[legacy];
        MEM8(RAM_EXTRA_BASE + i * 2U) = mode;
        MEM8(RAM_EXTRA_BASE + i * 2U + 1U) = clamp_apply_power(is_v2 ? rec[10U + i] : rec[legacy + 1U]);
    }

    if (!is_v2) {
        preset_sync_radio(base);
        return;
    }

    /* Restore all 16 zoom selections; service_zoom() handles eligible B2 sync */
    for (unsigned i = 0; i < 16U; ++i) {
        uint8_t nib = (rec[25U + (i >> 1U)] >> ((i & 1U) * 4U)) & 0x0FU;
        if (nib == ZOOM_UNCONFIGURED) {
            STATE->managed &= (uint16_t)~(1U << i);
            STATE->zoom[i] = 0U;
            STATE->sent[i] = 0U;
        } else {
            STATE->managed |= (uint16_t)(1U << i);
            STATE->zoom[i] = nib;
            STATE->sent[i] = 0U;
        }
    }
    if (STATE->page == ZOOM) zoom_refresh_view();
    else if (STATE->screen) invalidate(STATE->screen);
    preset_sync_radio(base);
}

uint32_t preset_handler(uint32_t action) {
    volatile uint8_t *base = (volatile uint8_t *)PRESET_BASE_ADDR;
    journal_load();
    unsigned slot = base[PRESET_OFF_SLOT] & 7U;
    uint8_t *rec = preset_slot_ptr(slot);

    if (action == ACT_CYCLE) {
        base[PRESET_OFF_CONFIRM] = 0U;
        slot = (slot + 1U) & 7U;
        base[PRESET_OFF_SLOT] = (uint8_t)slot;
        rec = preset_slot_ptr(slot);
    } else if (action == ACT_APPLY) {
        preset_do_apply(base, slot, rec);
    } else if (action == ACT_SAVE) {
        preset_do_save(base, slot, rec);
    } else if (action == ACT_CANCEL) {
        base[PRESET_OFF_CONFIRM] = 0U;
    } else if (action == ACT_RETRY) {
        if (base[PRESET_OFF_RADIO_PEND]) preset_sync_radio(base);
    } else if (action == ACT_DELETE) {
        base[PRESET_OFF_CONFIRM] = 0U;
        base[PRESET_OFF_ERROR] = 0U;
        if (rec[39U] == PRESET_VALID_MAGIC) {
            base[PRESET_OFF_ERROR] = (uint8_t)storage_commit(slot, NULL, 0);
        }
    } else if (action == ACT_CLEAR_GROUPS) {
        preset_do_clear_groups(base);
    }

    uint32_t status = slot;
    if (rec[39U] == PRESET_VALID_MAGIC) status |= 8U;
    if (base[PRESET_OFF_CONFIRM]) status |= 16U;
    if (base[PRESET_OFF_ERROR] || base[PRESET_OFF_STATE] == 2U) status |= 32U;
    return status;
}

/* Feature A: Screen Standby "Follow Standby" option (choice 4) & native sleep alignment. */
enum {
    SCREEN_STANDBY_FOLLOW = 4U,
    SCREEN_STANDBY_SAFE_FALLBACK = 1U,
    SCREEN_STANDBY_ROW_W = 104,
    SCREEN_STANDBY_ROW_X0 = 108,
    SCREEN_STANDBY_ROW_STEP = 107
};

static unsigned screen_standby_idx_raw(void) {
    return MEM8(0x2000152CU + MEM8(0x200000D6U));
}

static void screen_standby_write_idx(unsigned idx) {
    MEM8(0x2000152CU + MEM8(0x200000D6U)) = (uint8_t)idx;
}

static unsigned screen_standby_idx_clamped(void) {
    unsigned idx = screen_standby_idx_raw();
    if (idx > SCREEN_STANDBY_FOLLOW) {
        idx = SCREEN_STANDBY_SAFE_FALLBACK;
        screen_standby_write_idx(idx);
    }
    return idx;
}

static int standby_is_chinese(void) {
    return MEM8(0x2000152CU + MEM8(0x200000D8U)) == 0U;
}

static const char *follow_standby_label_text(void) {
    return standby_is_chinese() ? "\xE8\xB7\x9F\xE9\x9A\x8F\n\xE6\x95\xB4\xE6\x9C\xBA\xE5\xBE\x85\xE6\x9C\xBA" : "Follow\nStandby";
}

static void *screen_standby_follow_btn(void) {
    void *list = PTR(0x20001D84U + 0xB4U);
    if (!lv_obj_is_valid(list)) return NULL;
    if (stock_lv_obj_get_child_cnt(list) < 6U) return NULL;
    void *btn = stock_lv_obj_get_child(list, 4);
    if (!btn || btn == PTR(0x20001D84U + 0xC8U)) return NULL;
    return btn;
}

/* Native MCU STOP eligibility matches 0x0802F30E..0x0802F3F0 gates. */
static int follow_stop_eligible(void) {
    uint8_t standby = MEM8(0x2000152CU + MEM8(0x200000D4U));
    if (standby != 0U) return 0;
    if (MEM8(0x20000112U) != 0U) return 0;
    if (MEM8(0x20000AE3U) != 0U) return 0;
    uint8_t rf_mode = MEM8(0x20000828U);
    if (rf_mode == 2U || rf_mode == 4U) return 0;
    if (MEM8(0x20000B83U) != 0U && (MEM8(0x20000AF9U) & 3U) == 1U && rf_mode == 0U) return 0;
    return 1;
}

/* Returns multiplier for 0x0802F2A5 (1=30s..6=180s, 120=confirm/hold) or 0 to suppress screen timeout. */
uint32_t screen_standby_multiplier(void) {
    if (MEM8(0x20000112U) == 1U) return 120U;
    unsigned idx = screen_standby_idx_clamped();
    if (idx == SCREEN_STANDBY_FOLLOW) {
        return follow_stop_eligible() ? 0U : 1U;
    }
    return idx == 0U ? 1U : (idx << 1U);
}

void screen_standby_sync_unit_label(void) {
    void *unit_lbl = PTR(0x20001D84U + 0xB0U);
    unsigned idx = screen_standby_idx_clamped();
    if (lv_obj_is_valid(unit_lbl)) {
        const char *text;
        if (idx == SCREEN_STANDBY_FOLLOW) {
            text = "";
        } else if (idx == 0U) {
            text = standby_is_chinese() ? "\xE7\xA7\x92\xE9\x92\x9F" : "sec";
        } else {
            text = standby_is_chinese() ? "\xE5\x88\x86\xE9\x92\x9F" : "min";
        }
        zoom_label_set_text(unit_lbl, text);
    }
    void *follow_btn = screen_standby_follow_btn();
    if (follow_btn) {
        void *btn_lbl = stock_lv_obj_get_child(follow_btn, 0);
        if (lv_obj_is_valid(btn_lbl)) {
            zoom_label_set_text(btn_lbl, follow_standby_label_text());
        }
    }
}

void screen_standby_add_follow_option(void) {
    void *list = PTR(0x20001D84U + 0xB4U);
    if (!lv_obj_is_valid(list)) return;
    typedef void *(*BtnCreate)(void *parent, unsigned align, int x, int y, int w, int h, int style);
    typedef void *(*LblCreate)(void *parent, unsigned align, int x, int y, uint32_t font, uint32_t color, const char *text);
    typedef void (*AddEvent)(void *obj, uint32_t cb, unsigned code, void *user_data);
    typedef uint32_t (*ColorWhite)(void);

    void *btn = NATIVE(BtnCreate, 0x0805712CU)(
        list, 9U, 0, 0, SCREEN_STANDBY_ROW_W, SCREEN_STANDBY_ROW_W, 4);
    if (!btn) return;
    NATIVE(AddEvent, 0x0804B6F0U)(btn, 0x0802B15DU, 0U, NULL);
    lv_obj_clear_flag(btn, 4U);

    uint16_t white = (uint16_t)NATIVE(ColorWhite, 0x08042B7AU)();
    void *lbl = NATIVE(LblCreate, 0x0805745CU)(
        btn, 9U, 0, 0, FONT_FOLLOW_STANDBY, white, follow_standby_label_text());
    if (lbl) {
        /* Center-align the 2-line caption (LV_STYLE_TEXT_ALIGN = 0x5B, LV_TEXT_ALIGN_CENTER = 2). */
        lv_obj_set_local_prop(lbl, 0x5BU, 2U, 0U);
    }
}

void screen_standby_align_follow(void) {
    void *btn = screen_standby_follow_btn();
    if (btn) {
        lv_obj_align(btn, 7U, SCREEN_STANDBY_ROW_X0 + 4 * SCREEN_STANDBY_ROW_STEP, 0);
    }
    void *spacer = PTR(0x20001D84U + 0xC8U);
    if (lv_obj_is_valid(spacer)) {
        lv_obj_align(spacer, 7U, SCREEN_STANDBY_ROW_X0 + 5 * SCREEN_STANDBY_ROW_STEP, 0);
    }
}

void screen_standby_focus_and_scroll(void) {
    unsigned idx = screen_standby_idx_clamped();
    void *target = (idx == SCREEN_STANDBY_FOLLOW)
                       ? screen_standby_follow_btn()
                       : PTR(0x20001D84U + 0xB8U + 4U * idx);
    if (!lv_obj_is_valid(target)) {
        target = PTR(0x20001D84U + 0xBCU);
    }
    if (lv_obj_is_valid(target)) {
        stock_lv_group_focus_obj(target);
        NATIVE(void (*)(void *, int), 0x0804F7B0U)(target, 0);
    }
}

uint32_t screen_standby_handle_tail_click(void *target) {
    if (target == PTR(0x20001D84U + 0xC4U)) {
        screen_standby_write_idx(3U);
        return 1U;
    }
    void *follow_btn = screen_standby_follow_btn();
    if (follow_btn && target == follow_btn) {
        screen_standby_write_idx(SCREEN_STANDBY_FOLLOW);
        return 1U;
    }
    return 0U;
}

void screen_standby_set_choice(unsigned idx) {
    if (idx > SCREEN_STANDBY_FOLLOW) {
        idx = SCREEN_STANDBY_FOLLOW;
    }
    screen_standby_write_idx(idx);
    screen_standby_sync_unit_label();
}

void handle_native_link_card_click(void) {
    if (master()) change_page(LINK);
}

uint32_t handle_physical_menu_key(void) {
#if SELECTIVE_RADIO_ENABLE
    if (STATE->page == FOCUS) {
        change_page(POWER);
        return 1U;
    }
#endif
    if (STATE->page == LINK) {
        LINK_RESET->reserved_bits |= 1U;
        return 1U;
    }
    LINK_RESET->reserved_bits &= ~4U;
    LINK_RESET->resume_tune = 0;
    return 0U;
}
