#include "cfg.h"
#include "vfont.h"
#include <stddef.h>
#include <stdint.h>
#define U(a) (*(volatile uint8_t *)(uintptr_t)(a))
#define WORD(a) (*(volatile uint32_t *)(uintptr_t)(a))
#define LEGACY 0x1000fe38u
#define S ((Panel *)0x1000fbc0u)
#define SCRATCH_END ((uint8_t *)0x1000fe14u)
#define LINK 3
#define PAIR 1

typedef struct {
    uint8_t p, n, h, z;
} Pulse;
typedef struct {
    Pulse row[16];
    uint16_t saved_test, live, dirty, channel;
    uint8_t sel, top, field, page, saved_m, started, active, lock, offset, drag, key, head, down,
        mode, rev, owner;
    int16_t x, y;
    unsigned tick;
    uint16_t *lcd;
    union {
        uint8_t flags;
        struct {
            uint8_t menu : 1, clip : 1, zoom_owned : 1, shortcut : 1, gr_shortcut : 1,
                lamp_touch : 1, gr_zoom : 1, return_sync : 1;
        };
    };
    unsigned selected;
} Panel;
_Static_assert(offsetof(Panel, down) == 84 && offsetof(Panel, flags) == 100 &&
                   offsetof(Panel, selected) == 104 && 0xfc38 + 420 <= 0xfe14,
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
static __attribute__((noinline)) int clamp(int x, int a, int b) { return x < a ? a : x > b ? b : x; }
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
int menu_tile_ok(int idx) { return (U(CTRL) & 3) != 2 || (idx != 5 && idx != 11); }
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
static const uint8_t focal[] = {0, 24, 28, 35, 50, 70, 80, 105, 135, 200};
static unsigned max_count(unsigned p, unsigned hz) {
    static const uint8_t limits[] = {1, 2, 3, 4, 5, 7, 9, 10, 11, 14, 19, 59, 100};
    unsigned i = 0;
    while (i < 12 && hz > limits[i])
        i++;
    return U(LIMIT + 13 * (clamp(p / 10, 2, 7) - 2) + i);
}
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
static __attribute__((noinline)) char *num(char *, unsigned);
#define decimal num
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
    S->dirty |= 1u << i;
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
// Main sliders and the link editor are mutually exclusive. open_link resets the snapshot.
typedef struct {
    int16_t fine, native_x, last_sy, clip_top;
    uint8_t ring_init;
} Travel;
#define TRAVEL ((Travel *)((uint8_t *)S + sizeof(Panel)))
_Static_assert(sizeof(Panel) + sizeof(Travel) <= 0x78 && 0xfbc0 + 0xbc <= 0xfc7cu, "scratch split");
#define PICK_ROW(k) ((k) ? (k) - 1 : LOCAL)
static __attribute__((noinline)) int shoot_all(void) { return WORD(0x1000ffe4u) == 0x41534f4eu; }
static void route_test(void) {
    if (!shoot_all())
        S->dirty = 65535;
    else
        S->dirty |= S->selected & 65535u;
    S->rev++;
    U(LOCAL_TEST) = S->selected && !(S->selected & (1u << LOCAL)) ? 1 : S->saved_test;
}
#include "picker.h"
static __attribute__((noinline)) void open_link(void) {
    S->saved_test = U(LOCAL_TEST);
    zero_edits();
    S->page = LINK;
    S->field = 1;
    S->selected = 0;
    for (int i = 0; i < LINK_ROWS; i++)
        E->base[i] = read_row(i);
}
static const char *link_field_label(int f) {
    static const char *const names[] = {"Power", "Count", "Hz", "Zoom"};
    return names[clamp(f - 1, 0, 3)];
}
static void link_input(int x, int y) {
    if (E->pane == PICK) {
        if (y >= 251) {
            if (x < 322)
                E->pane = VALUE;
            else if (S->selected) {
                S->selected = 0;
                route_test();
            }
        } else {
            int k = clamp((y - 16) / 73, 0, 2) * 6 + clamp((x - 17) / 75, 0, 5);
            if (k == 17)
                back();
            else
                pick_light(k);
        }
    } else if (E->pane == PARAM) {
        S->field = 1 + (x >= 240) + 2 * (y >= 180);
        E->pane = VALUE;
    } else if (y < 80) {
        if (x < 100)
            E->pane = PICK;
        else if (x >= 325)
            undo_edits();
        else
            E->pane = PARAM;
    } else if (y < 155) {
        E->scope = x >= 242;
    } else if (y < 252) {
        if (x >= 330)
            commit_scope();
        else
            E->pane = PARAM;
    } else
        offset_edit(x < 242 ? -1 : 1);
}
unsigned local_step(unsigned dimmer, unsigned raw) {
    if (raw == 255)
        return dimmer ? 255 : 100;
    return clamp((int)raw + (dimmer ? 1 : -1), 20, 100);
}
void zero_pulses(void) {
    U(0x1000fe14u) = 0;
    for (unsigned i = 0; i < sizeof(Panel) + sizeof(Travel); i++)
        U(0x1000fbc0 + i) = 0;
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
    if (!S->active && !S->page && !S->field && !S->menu && !S->down && !S->key && !TRAVEL->ring_init)
        return;
    restore_row();
    back();
    S->page = S->field = S->down = S->key = S->active = S->menu = 0;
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
    if (!S->active || S->channel != ident() || U(LEGACY + 6) != 1)
        arm();
    int head = clamp(U(HEAD) & 15, 1, 9);
    if (S->head != head) {
        S->head = head;
        if (!shoot_all())
            for (int i = 0; i < 16; i++)
                if (!S->row[i].z)
                    S->dirty |= S->live & 1u << i;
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
        unsigned char val[] = {live ? q.p : 255, q.n, q.h, focal[q.z ? q.z : head]};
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
    int span = (16 + SHIFT) * 86;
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
    int n = 16 + SHIFT, span = n * 86;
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
        int off = pos + i * 86;
        if (wrap) {
            off = (off + 85) % span;
            off += (off < 0 ? span : 0) - 85;
        }
        int target_y1 = 42 + off;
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
static __attribute__((noinline)) void sync_ring(int recenter) {
    unsigned l = WORD(GR_LIST);
    if (!l || WORD(l + 4) != WORD(SCREEN + 0x68) || !WORD(l + 8))
        return;
    if (S->page == LINK || WORD(WORD(l + 8) + 4) != 16 + SHIFT)
        return;
    int n = 16 + SHIFT, span = n * 86, mid = -((n - 3) / 2) * 86;
    volatile int16_t *sy_p = (volatile int16_t *)(WORD(l + 8) + 18);
    // Rebase both the hidden native rows and any throw by whole turns.
    if (TRAVEL->ring_init != 1 || abs1(*sy_p) > 4 * span)
        gr_place_rows(l, 0);
    int sy = *sy_p;
    if (TRAVEL->ring_init != 1) {
        scroll_by(l, 0, mid - sy, 0);
        TRAVEL->last_sy = *sy_p;
        TRAVEL->ring_init = 1;
        return;
    }
    int delta = TRAVEL->last_sy - sy;
    if (delta) {
        int pos = ((int)S->top * 86 + S->offset + delta) % span;
        if (pos < 0)
            pos += span;
        S->top = pos / 86;
        S->offset = pos % 86;
        TRAVEL->last_sy = sy;
    }
    // Only recenter near the actual outer edge (within 0.5 row) so LVGL scroll-throw
    // keeps full silky momentum across the ring instead of snapping mid-flick.
    if (recenter && (sy > -43 || sy < -(n - 4) * 86 + 43)) {
        scroll_by(l, 0, mid - sy, 0);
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
    S->dirty |= 1u << S->sel;
    S->live ^= 1u << S->sel;
    set_mask(S->live);
    S->rev++;
}
static __attribute__((noinline)) void change(int d) {
    if (S->page == LINK) {
        offset_edit(d);
        return;
    }
    if (!S->field) {
        choose(ordinal(S->sel) + d);
        return;
    }
    int i = S->sel;
    if (enabled(i)) {
        Pulse next = get_row(i), *r = &next;
        if (S->field == 1) {
            if (THIRD) {
                int k = clamp((r->p * 3 + 5) / 10 - d, 6, 30);
                r->p = (k * 10 + 1) / 3;
            } else
                r->p = clamp(r->p - d, 20, 100);
        } else if (S->field == 2)
            r->n = clamp(r->n + d, 1, 100);
        else if (S->field == 3)
            r->h = clamp(r->h + d, 1, 100);
        else
            r->z = clamp(r->z + d, 0, 9);
        r->n = clamp(r->n, 1, max_count(r->p, r->h));
        write_row(i, r->p, r->n, r->h, r->z);
    }
}
static void back(void) {
    if (S->page == LINK) {
        undo_edits();
        S->page = 0; // Release E->base before touching the travel overlay.
        S->selected = 0;
        route_test();
        if (TRAVEL->ring_init)
            TRAVEL->ring_init = 2;
        TRAVEL->clip_top = 0;
    }
    S->page = S->field = 0;
}
static __attribute__((noinline)) void confirm(void) {
    if (S->page == LINK && E->pane != VALUE)
        E->pane = VALUE;
    else if (S->page || S->field)
        back();
    else
        toggle();
}
static __attribute__((noinline)) void long_key(void) {
    if (S->page == PAIR)
        S->field = 5 - S->field;
    else if (S->page == LINK)
        S->field = S->field % 4 + 1;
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
// LVGL owns row positions, scroll physics and the native badges. Limit only
// the list's paint pass, without changing its size, visibility or input flags.
static void paint_multi(uint16_t *p, int dy);
static int full_frame(const int16_t *a) { return !a[0] && !a[1] && a[2] == 479 && a[3] == 359; }
extern void native_child_draw(void *, unsigned);
void multi_child_draw(void *ctx, unsigned obj) {
    unsigned root = WORD(SCREEN + 0x68);
    // The lock is a translucent top-layer child. Compose beneath its labels.
    if (obj && obj == WORD(SCREEN + 0x84) && U(LOCKED) && multi() && master() && !in_zoom() &&
        drawer_y() < 0 && full_frame(((const int16_t **)ctx)[1]))
        paint_multi(*(uint16_t **)ctx, drawer_y());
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
                    int dy = clamp(sy, -(13 + SHIFT) * 86, 0) - sy;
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
        if (multi() && !in_zoom() && master() && drawer_y() < 0 &&
            (obj == WORD(GR_LIST) || obj == child(root, 14) || obj == child(root, 17)))
            return;
    }
    native_child_draw(ctx, obj);
}
int zoom_read(unsigned group) {
    if (!multi() || !S->started || group >= 16)
        return gr_get(group);
    return S->row[group].z;
}
int zoom_write(unsigned group, unsigned z) {
    if (!multi())
        return gr_set(group, z);
    if (group >= 16 || (z > 9 && z != 255))
        return -1;
    init();
    if (z == 255)
        z = 0;
    if (S->row[group].z == z)
        return 0;
    S->row[group].z = z;
    S->dirty |= 1u << group;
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
extern int zoom_hook2(unsigned, int, unsigned);
extern int lv_event_orig(unsigned, int, unsigned);
int zoom_event_gate(unsigned obj, int code, unsigned param) {
    if (master() && in_zoom() && !closed()) {
        unsigned before = U(CTRL) & 3;
        int res = lv_event_orig(obj, code, param);
        if (code == 4 && (U(CTRL) & 3) != before) {
            unsigned root = WORD(SCREEN + 0x68), list = WORD(GR_LIST);
            if (root && list && WORD(list + 4) == root) {
                unsigned first = child(list, 0);
                if (first)
                    focus_row(first);
                switch_zoom(root, 0);
                show_zoom(root, list, 1);
                S->zoom_owned = 0;
                invalid(root);
            }
        }
        return res;
    }
    return zoom_hook2(obj, code, param);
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
    gr_place_rows(list, 0);
    switch_zoom(root, 1);
    TRAVEL->ring_init = 0;
    int ztop = clamp(selected > 2 ? selected - 2 : 0, 0, 13 + SHIFT);
    scroll_by(list, 0, -86 * ztop - *(volatile int16_t *)(spec + 18), 0);
    unsigned row = child(list, selected);
    if (row)
        focus_row(row);
    scroll_by(list, 0, -86 * ztop - *(volatile int16_t *)(spec + 18), 0);
    invalid(root);
}
static __attribute__((noinline)) int hit_row(int y) {
    int n = 16 + SHIFT;
    int raw = ((int)S->top * 86 + S->offset + clamp(y - 42, 0, 253)) / 86;
    return row_id(raw % n);
}
static void tap(int x, int y) {
    if (S->page == LINK) {
        link_input(x, y);
        return;
    }
    if (S->page == PAIR && y >= 302) {
        back();
        return;
    }
    if (y < 42) {
        if (!S->page && x >= 267 && x < 392)
            open_link();
        else if (!S->page && x >= 58 && x < 178)
            THIRD ^= 1;
        return;
    }
    if (y >= 302) {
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
    int i = hit_row(y);
    choose(ordinal(i));
    S->field = 0;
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
    // Re-price the fine part once on acceleration. Reversal clears the debt.
    int debt = TRAVEL->fine;
    if ((dx < 0) != (debt < 0))
        debt = 0;
    int v = dx * gain + rem;
    if (gain > 1) {
        v += debt * (gain - 1);
        debt = 0;
    } else
        debt = clamp(debt + dx, -64, 64);
    TRAVEL->fine = debt;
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
        S->drag = 0;
        S->x = x;
        S->y = y;
        S->tick = (uint16_t)now();
        if (!S->page)
            TRAVEL->fine = 0;
        return;
    }
    int dx = x - S->x, dy = S->y - y;
    if (!S->drag && (S->page || (S->y >= 42 && S->y < 302))) {
        if (S->page == LINK) {
            if (E->pane == VALUE && S->y >= 155 && S->y < 252 && S->x >= 32 &&
                S->x < 330 && abs1(dx) >= 18 && abs1(dx) > abs1(dy))
                S->drag = 2;
            else if (abs1(dy) > 32 || abs1(dx) > 32)
                S->drag = 4;
        } else if (S->page == PAIR) {
            if (S->x < 32 || S->x >= 448) {
                if (abs1(dx) > 32)
                    S->drag = 4;
            } else if (S->y >= 42 && S->y < 302 && abs1(dy) >= 12) {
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
        if (S->page && S->drag == 4) {
            if (abs1(dx) > 2 * abs1(dy)) {
                if (S->x >= 448 && dx < -48)
                    back();
                else if (S->x < 32 && dx > 48) {
                    if (S->page == PAIR || E->pane == PICK)
                        back();
                    else
                        E->pane = PICK;
                }
            } else if (S->page == LINK && abs1(dy) > 48 && abs1(dy) > abs1(dx)) {
                if (E->pane == PICK && dy > 0)
                    E->pane = VALUE;
                else if (E->pane == VALUE && dy < 0)
                    E->pane = PICK;
            }
        }
        if (!S->drag && abs1(dx) < 18 && abs1(dy) < 20)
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
    if (multi() || U(SCREEN + 7) != 1) S->gr_zoom = 0;
    if (S->page != LINK && multi() && (U(SCREEN + 7) != 1 || U(SCREEN + 2)))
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
unsigned read_input(unsigned device, Data *d) {
    unsigned result = old_read(device, d);
    check_list();
    if (U(LOCKED)) {
        restore_row();
        S->owner = S->down = S->key = 0;
        return result; // Preserve the native SET long press.
    }
    if ((d->down || d->diff) && lamp_open())
        S->lamp_touch = 1;
    if (!multi() && !S->page && device == WORD(GROUP - 12) && !U(SCREEN + 2)) {
        // Keep the native slider as the writer. Accumulate motion from the
        // first sample, including slow travel when a swipe accelerates.
        int local = (U(CTRL) & 3) == 2 && (U(SCREEN + 7) == 0 || U(SCREEN + 7) == 2);
        int gr = master() && !in_zoom() && closed();
        if (S->owner == 8 && (gr || local)) {
            int dx = d->x - S->x, dy = d->y - S->y, dt = now() - S->tick;
            if (!d->down) {
                d->x = TRAVEL->native_x;
                S->owner = 0;
            } else if (abs1(dy) > abs1(dx) && abs1(dy) >= 6)
                S->owner = 2;
            else if (dx) {
                int gain = dt > 0 && abs1(dx) * 2 >= dt ? 2 : 1;
                int debt = TRAVEL->fine;
                if ((dx < 0) != (debt < 0))
                    debt = 0;
                TRAVEL->fine = gain == 1 ? clamp(debt + dx, -60, 60) : 0;
                S->tick = now();
                S->x = d->x;
                S->y = d->y;
                int target = TRAVEL->native_x + gain * dx + (gain - 1) * debt;
                // Limit virtual travel to the bar so reversing never has to cross a dead zone.
                S->drag = gain > 1 ? (target <= 113 ? 1 : target >= 405 ? 2 : 0) : 0;
                TRAVEL->native_x = clamp(target, 112, 406);
                d->x = TRAVEL->native_x;
            } else
                d->x = TRAVEL->native_x;
            return result;
        }
        if (!S->owner && d->down && d->x >= 120 && d->x < 402 && d->y >= 42 &&
            (local && d->y < 125)) {
            S->owner = 8;
            S->drag = 0;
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
        U(ROLE) == 3 && !multi() && !grid()) {
        unsigned root = WORD(SCREEN + 0x64), g = root ? child(root, -1) : 0;
        unsigned n = link_children(g);
        if (!S->owner && d->down) {
            // A menu entry has no shortcut flag. Identify the native LINK
            // layout before taking a gesture from any other menu page.
            unsigned tile = (n == 8 || n == 20) && d->x >= 448 ? child(g, 0) : 0;
            S->owner = tile && WORD(tile + 20) == (20u | 20u << 16) &&
                               WORD(tile + 24) == (89u | (n == 8 ? 73u : 85u) << 16) ? 9 : 2;
            S->x = d->x;
            S->y = d->y;
        }
        if (S->owner == 9) {
            if (!d->down) {
                S->owner = 0;
                int dx = S->x - d->x, dy = abs1(S->y - d->y);
                if (dx > 48 && dx > 2 * dy) {
                    if (n == 8) {
                        event_send(child(g, 0), 4, 0);
                        g = child(root, -1);
                    }
                    if (link_children(g) == 20) {
                        S->gr_shortcut = 1;
                        event_send(child(g, 17), 4, 0);
                    }
                } else if ((n == 8 || n == 20) && abs1(dx) < 18 && dy < 18 && S->x < 465) {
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
        if (grid()) {
            event_send(child(WORD(SCREEN + 0x8c), 11), 4, 0);
            S->gr_shortcut = 1;
        }
    }
    if (!multi() && !U(SCREEN + 2) && grid()) {
        if (S->gr_shortcut) {
            S->gr_shortcut = 0;
            navigate(1, 0);
            return result;
        }
    } else if (U(SCREEN + 7) != 5 || multi())
        S->gr_shortcut = 0;
    if (master() && !multi() && !in_zoom() && closed() && !U(SCREEN + 2) &&
        device == WORD(GROUP - 12)) {
        if (d->down && !S->owner) {
            if (d->y >= 14 && d->y < 42 && d->x >= 58 && d->x < 392 &&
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
        if (S->owner == 2 && S->x >= 450 && S->y >= 42 && S->y < 296) {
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
                if (!d->down && d->y < 42 &&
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
            int pressed = d->down;
            if (!S->owner && d->down) {
                S->owner = d->y < 10 ? 2 : d->y >= 302 ? 4 : (d->x < 40 || (d->x < 120 && d->y < 200)) ? 3 : 2;
                S->x = d->x;
                S->y = d->y;
            }
            if (S->owner >= 3) {
                int dx = d->x - S->x, dy = abs1(d->y - S->y);
                if (!d->down &&
                    (S->owner == 4 ? (abs1(dx) < 18 && dy < 18) : (dx > 28 && dx * 2 > dy * 3))) {
                    unsigned root = WORD(SCREEN + 0x68);
                    // Return the native group to the same default used by switch_zoom.
                    focus_row(child(WORD(GR_LIST), 0));
                    switch_zoom(root, 0);
                    show_zoom(root, WORD(GR_LIST), 1);
                    S->zoom_owned = 0;
                    invalid(root);
                }
                d->down = 0;
            }
            if (!pressed)
                S->owner = 0;
        }
        return result;
    }
    if (S->zoom_owned) {
        if (visible() && WORD(GR_LIST))
            show_zoom(WORD(SCREEN + 0x68), WORD(GR_LIST), 1);
        S->zoom_owned = S->owner = 0;
    }
    int g = multi() && grid();
    if (!g && S->menu) {
        restore_row();
        S->menu = 0;
        back();
        S->down = S->key = S->owner = 0;
    }
    if (g && !S->menu) {
        if (S->page || S->field) {
            restore_row();
            back();
            S->down = S->key = 0;
        }
        if (device == WORD(GROUP - 12)) {
            if (!S->owner && d->down) {
                S->x = d->x;
                S->y = d->y;
                S->owner = d->x >= 169 && d->x <= 310 && d->y >= 128 && d->y <= 231 ? 3 : 2;
            }
            if (S->owner >= 3) {
                if (abs1(d->x - S->x) > 15 || abs1(d->y - S->y) > 15)
                    S->owner = 4;
                if (!d->down) {
                    if (S->owner == 3) {
                        init();
                        S->down = S->key = 0;
                        S->menu = 1;
                        open_link();
                        invalid(WORD(SCREEN + 0x8c));
                    }
                    S->owner = 0;
                }
                d->down = 0;
            } else if (!d->down)
                S->owner = 0;
        }
        return result;
    }
    if (!g && (!visible() || U(SCREEN + 2))) {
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
        dirty = d->diff || d->down != !!S->key;
        if (d->diff)
            change(clamp(d->diff, -100, 100));
        if (d->down) {
            if (!S->key) {
                S->key = 1;
                S->tick = now();
            } else if (S->key == 1 && now() - S->tick >= 500) {
                long_key();
                S->key = 2;
                dirty = 1;
            }
        } else {
            if (S->key == 1) {
                if (now() - S->tick >= 500)
                    long_key();
                else
                    confirm();
            }
            S->key = 0;
        }
        d->diff = d->down = 0;
    } else if (device == WORD(GROUP - 12)) {
        if (!S->owner && d->down)
            S->owner = !g && S->page != LINK &&
                       ((d->y < 10 && (!S->page || (d->x >= 32 && d->x < 448))) ||
                        (!S->page && d->x < 13 && d->y < 302)) ? 2 : 1;
        if (S->owner == 1) {
            int x = clamp(d->x, 0, 479), y = clamp(d->y, 0, 359);
            // Restore the row immediately after LVGL chose the scroll parent.
            restore_row();
            int first = !S->down;
            int body = !S->page && (S->drag == 1 && !first ||
                                    ((first ? y : S->y) >= 42 && (first ? y : S->y) < 296));
            if (!S->page)
                sync_ring(body && d->down && first);

            int prev_drag = S->drag, prev_field = S->field, prev_page = S->page, prev_sel = S->sel;
            int prev_pane = S->page == LINK ? E->pane : 0;
            int prev_scope = S->page == LINK ? E->scope : 0;
            int prev_d = S->page == LINK && S->field ? E->delta[E->scope][S->field - 1] : 0;
            unsigned prev_chosen = S->selected;
            Pulse before = get_row(S->sel);
            touch(x, y, d->down);
            Pulse after = get_row(S->sel);
            dirty = !d->down || (S->drag == 4 && !prev_drag) || prev_page != S->page || prev_field != S->field ||
                    prev_sel != S->sel || (first && (y < 42 || y >= 302 || S->page == LINK)) ||
                    before.p != after.p || before.n != after.n || before.h != after.h ||
                    before.z != after.z || prev_chosen != S->selected ||
                    (S->page == LINK &&
                     (prev_pane != E->pane || prev_scope != E->scope ||
                      (S->field && prev_d != E->delta[E->scope][S->field - 1])));
            if (body && d->down && (first || !S->drag || S->drag == 1)) {
                unsigned list = WORD(GR_LIST);
                // x=34 is inside the badge column (<46) and >=32 so it never arms
                // the parent left-edge swipe-to-menu detector at 0x808458a.
                d->x = 34;
                if (first) {
                    U(list + 28) &= ~32u;
                    int sy = WORD(list + 8) ? *(volatile int16_t *)(WORD(list + 8) + 18) : 0;
                    int phys = clamp((-sy + y - 42) / 86, 0, 15 + SHIFT);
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
    if (g && S->page != LINK) {
        restore_row();
        int from_menu = S->menu;
        S->menu = S->owner = S->key = S->down = 0;
        if (from_menu) {
            navigate(1, 0);
            return result;
        }
        dirty = 1;
    }
    if (dirty)
        invalid(WORD(SCREEN + (g ? 0x8c : 0x68)));
    return result;
}
/* The original 32 px face still uses its own Unicode lookup and metrics.
 * Outside Multi Link, LinkEdits is idle so unpack can use 484 B (>= 420 B max 32 px glyph). */
static __attribute__((noinline)) const uint8_t *unpack(const uint8_t *p) {
    if (!p)
        return 0;
    uint8_t *base = (S->page == LINK && (!grid() || S->menu)) ? (uint8_t *)0x1000fc7cu : (uint8_t *)0x1000fc38u;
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
#define LINK_DIM 0x94b2
#define BORDER 0x39e8
static __attribute__((noinline)) void rect(int x, int y, int w, int h, unsigned c) {
    int ct = S->page == LINK ? 0 : TRAVEL->clip_top;
    if (S->clip || ct) {
        int lo = S->clip ? (ct > 42 ? ct : 42) : ct, hi = S->clip ? 296 : 360;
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
static void caption(int x, int y, int index, int w, int h, int col) {
    x -= w / 2;
    y -= h / 2;
    if (x < 0 || x + w > 480 || y < 0 || y + h > 360)
        return;
    for (int half = 0; half < 2; half++) {
        const uint8_t *p = unpack(sc_data + sc_idx[index * 2 - 26 + half]);
        if (!p)
            return;
        for (int j = 0; j < h / 2; j++)
            for (int i = 0; i < w; i++) {
                int a = j * w + i, v = (p[a / 4] >> (6 - 2 * (a % 4))) & 3;
                if (!v)
                    continue;
                uint16_t *d = S->lcd + (y + half * h / 2 + j) * 480 + x + i;
                int k = v == 3 ? 16 : 5 * v;
                *d = ((((col & 0xf81f) * k + (*d & 0xf81f) * (16 - k)) >> 4) & 0xf81f) |
                     ((((col & 2016) * k + (*d & 2016) * (16 - k)) >> 4) & 2016);
            }
    }
}
static __attribute__((noinline)) uint16_t blend565(unsigned bg, unsigned fg, unsigned a) {
    unsigned rb = (((fg & 0xf81f) * a + (bg & 0xf81f) * (16 - a)) >> 4) & 0xf81f;
    return rb | ((((fg & 2016) * a + (bg & 2016) * (16 - a)) >> 4) & 2016);
}
static __attribute__((noinline)) void cn(int x, int y, int start, int len, int w, int c) {
    int src_w = start >= 30 ? 36 : 30;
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
        for (int j = 0; j < w; j++, d += 480) {
            if (y + j < ct)
                continue;
            int sy = w == src_w ? j : (j * src_w + w / 2) / w;
            for (int i = 0; i < w; i++) {
                int sx = w == src_w ? i : (i * src_w + w / 2) / w;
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
    int scale = sz == 4 ? 56 : sz == 2 && (ch == 'O' || ch == 'F') ? 65 : 60;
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
            int lo = S->clip ? (ct > 42 ? ct : 42) : ct, hi = S->clip ? 296 : 360;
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
                        d[k] = blend565(d[k], c, v);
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
static char *num(char *t, unsigned n) {
    if (n >= 10)
        t = num(t, n / 10);
    *t++ = '0' + n % 10;
    *t = 0;
    return t;
}
static __attribute__((noinline)) void number(int x, int y, int n, int s, int c) {
    char t[6];
    num(t, n);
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
        char *end = num(digits, 1 << stop);
        body = digits;
        first = digits[0] - '0' + 3;
        last = end[-1] - '0' + 3;
    }
    int size = local ? (stop == 10 && trim ? 2 : 4) : 2;
    int scale = size == 4 ? 56 : off ? 65 : 60;
    const Glyph *font = (const Glyph *)(size == 4 ? BIG : LARGE);
    int w = text(0, 0, body, size, -1);
    int start = (font[first].x * scale + 30) / 60;
    int end = w - glyph(0, 0, off ? 'F' : '0' + last - 3, size, -1) +
              (font[last].x * scale + 30) / 60 + (font[last].w * scale + 30) / 60;
    int left = cx - (start + end) / 2 - (!local && trim && stop >= 9 ? 10 : 0);
    text(left, y + off, body, size, c);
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
    if (!z)
        center(x, y, "AUTO", 0, col);
    else {
        char t[10];
        char *p = num(t, focal[z]);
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
static __attribute__((noinline)) void gr_badge(int cx, int y_mid, int i, int c) {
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
    int lo = S->clip ? (ct > 42 ? ct : 42) : ct, hi = S->clip ? 296 : 360;
    int start = clamp(lo - y, 0, h), end = clamp(hi - y, 0, h);
    if (start >= end || x < 0 || x + w > 480)
        return;
    uint16_t *dst = S->lcd + (y + start) * 480 + x;
    int bpp = d.bpp;
    for (int j = start; j < end; j++, dst += 480) {
        for (int k = 0; k < w; k++) {
            int bit = (j * w + k) * bpp;
            int v = (p[bit >> 3] >> (8 - bpp - (bit & 7))) & ((1 << bpp) - 1);
            if (bpp == 2)
                v *= 5;
            else if (bpp == 1)
                v *= 15;
            if (v == 15)
                dst[k] = c;
            else if (v)
                dst[k] = blend565(dst[k], c, v);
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
    int hi = multi() && !S->page && S->down && !S->drag && S->y < 42;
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
        redge(290, 5, 84, 30, 4, lh ? ORANGE : FILL, FILL);
        cn(332, 20, 2, 2, 22, lh ? ORANGE : WHITE);
    }
}
// A touch on either edge can turn into a back swipe. Keep taps on release.
static int page_pressed(void) {
    return S->down && !S->drag && S->x >= 32 && S->x < 448;
}
static __attribute__((noinline)) void return_button(void) {
    int hi = page_pressed() && S->y >= 302;
    rect(0, 302, 480, 58, 0);
    redge(6, 306, 468, 50, 4, hi ? ORANGE : FILL, FILL);
    cn(240, 331, 4, 2, 26, hi ? ORANGE : WHITE);
}
static void footer(void) {
    const int top = 304, h = 55, cy = top + h / 2;
    int hx = S->down && !S->drag && S->y >= 302 ? S->x : -1;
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
    int hi = S->field == 4 ? r.z >= 9 : S->field ? (!on || r.p <= 20) : 0;
    rect(185, cy - 2, 26, 4, lo ? DIM : (unsigned)(hx - 160) < 106 ? ORANGE : WHITE);
    rect(311, cy - 10, 20, 20, (unsigned)(hx - 266) < 108 ? ORANGE : WHITE);
    unsigned pc = hi ? DIM : hx >= 374 ? ORANGE : WHITE;
    rect(430, cy - 2, 26, 4, pc);
    rect(441, cy - 13, 4, 26, pc);
}
static void pair_value(int y, Pulse r, int sel) {
    char a[5], b[5];
    num(a, r.n);
    num(b, r.h);
    int size = 1;
    if (text(0, 0, a, 1, -1) + text(0, 0, b, 1, -1) > 88)
        size = 0;
    int w = text(0, 0, a, size, -1), v = text(0, 0, b, size, -1), x = 426 - (w + v + 14) / 2;
    // Thicken both strokes around the existing center without changing digit advances.
    for (int k = -1; k <= 1; k++) {
        int baseline = y + (k == 0);
        text(x + k, baseline, a, size, sel && S->field == 2 ? ORANGE : WHITE);
        text(x + w + 14 + k, baseline, b, size, sel && S->field == 3 ? ORANGE : WHITE);
    }
    rect(x + w + 2, y - 2, 10, 5, WHITE);
    center(426, y + 26, "Hz", 0, GREY);
}
// Preserve the native glyph mask and colored underline. Gr uses a muted
// foreground even for active rows. Lift just the grey text ramp to white.
static __attribute__((noinline)) void bright_badge(int y) {
    // Disabled Gr badges use a darker native grey ramp (8..13).
    int mid = clamp(y + 32, 42, 295);
    int low = (S->lcd[480 * mid + 4] >> 11) == 8 ? 8 : 10;
    int span = low == 8 ? 4 : 15;
    int top = TRAVEL->clip_top > 42 ? TRAVEL->clip_top : 42;
    for (int j = clamp(y + 10, top, 296); j < clamp(y + 59, top, 296); j++) {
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
        int y = 42 + j * 86 - offset, i = row_id(((int)S->top + j) % n), on = enabled(i),
            sel = i == S->sel;
        Pulse r = get_row(i);
        if (y >= 296 || y + 86 <= 42)
            continue;
        rect(368, y + 2, 2, 78, 0);
        rect(478, y + 2, 2, 78, 0);
        rect(0, y, 480, 2, 0);
        rect(0, y + 80, 480, 6, 0);
        rect(0, y, 2, 82, 0);
        rect(2, y + 2, 44, 78, on ? TILE : 0x4208);
        rect(46, y + 2, 322, 78, FILL);
        rect(370, y + 2, 108, 78, FILL);
        gr_badge(24, y + 36, i, WHITE);
        rect(18, y + 62, 14, 4, bcol[i]);
        if (on) {
            rect(65, y + 38, 26, 6, WHITE);
            rect(323, y + 38, 26, 6, WHITE);
            rect(333, y + 28, 6, 26, WHITE);
        }
        power_body(46 + 322 / 2, y + 39, on ? (int)r.p : -1, 0, WHITE);
        if (on) {
            pair_value(y + 29, r, sel);
            int hot = sel && S->field == 1;
            rect(46, y + 72, clamp((100 - r.p) * 322 / 80, hot ? 6 : 0, 322), 8,
                 (hot || sel) ? ORANGE : 0x39c7);
        }
        if (sel)
            edge(0, y, 480, 82, WHITE);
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
            cn(x + 54, 155, 0, 1, 22, GREY);
            cn(x + 76, 155, 7, 1, 22, GREY);
        } else
            cn(x + 60, 171, 8, 2, 24, GREY);
        for (int j = -1; j < 2; j++)
            if (v + j >= 1 && v + j <= max) {
                int c = j ? DIM : S->field == f ? ORANGE : WHITE, y = 171 + j * 83;
                number(x - 24, y, v + j, j ? 1 : 2, c);
                if (f == 3)
                    center(x + 65, j ? y + 4 : 187, "Hz", 0, c);
            }
    }
}
static __attribute__((noinline)) void field_name(int x, int y, int f, int c) { cn(x, y, 30 + 2 * f, 2, 28, c); }
static __attribute__((noinline)) void back_icon(int cx, int cy, int col) {
    rect(cx - 11, cy - 8, 18, 3, col);
    rect(cx - 11, cy + 7, 18, 3, col);
    rect(cx + 7, cy - 6, 3, 14, col);
    for (int i = 0; i < 8; i++) {
        rect(cx - 15 + i, cy - 7 - i, 3, 3, col);
        rect(cx - 15 + i, cy - 7 + i, 3, 3, col);
    }
}
static void link_grid(void) {
    char buf[12];
    int pressed = page_pressed();
    unsigned el = ELIGIBLE, selm = S->selected & el;
    int solo = selm && selm != el;
    rect(0, 0, 480, 360, 0);
    if (E->pane == PICK) {
        int b17 = pressed && S->y >= 166 && S->y < 232 && S->x >= 395 && S->x < 465;
        for (int j = 0; j < 18; j++) {
            int x = 20 + j % 6 * 75, y = 20 + j / 6 * 73;
            if (j == 17) {
                redge(x, y, 70, 66, 5, b17 ? ORANGE : BORDER, CARD);
                back_icon(x + 35, y + 33, b17 ? ORANGE : WHITE);
            } else {
                unsigned bits = pick_bits(j, el);
                int live = !!(bits & el), on = live && (S->selected & bits) == bits;
                int color = !live ? LINK_DIM : on ? ORANGE : WHITE;
                redge(x, y, 70, 66, 5, on ? ORANGE : BORDER, CARD);
                badge(x + 35, y + 33, PICK_ROW(j), color);
                if (live)
                    rrect(x + 48, y + 11, 9, 9, 3, on ? ORANGE : WHITE);
            }
        }
        int phi = pressed && S->y >= 262;
        int pf = phi && S->x < 322, pb = phi && S->x >= 322 && selm;
        redge(20, 262, 298, 66, 5, pf ? ORANGE : BORDER, CARD);
        if (solo)
            rrect(36, 290, 10, 10, 3, ORANGE);
        center(169, 295, link_field_label(S->field), 0, pf ? ORANGE : WHITE);
        redge(327, 262, 138, 66, 5, pb ? ORANGE : BORDER, CARD);
        center(396, 295, "Clear", 0, !selm ? LINK_DIM : pb ? ORANGE : WHITE);
    } else if (E->pane == PARAM) {
        for (int i = 0; i < 4; i++) {
            int x = 20 + i % 2 * 228, y = 20 + i / 2 * 168, on = i + 1 == S->field;
            redge(x, y, 212, 152, 5, on ? ORANGE : BORDER, CARD);
            center(x + 106, y + 76, link_field_label(i + 1), 0, on ? ORANGE : WHITE);
        }
    } else {
        int s = E->scope, ok = enabled_field();
        int thi = pressed && S->y < 80;
        int bhi = thi && S->x < 100;
        int pmi = thi && S->x >= 100 && S->x < 325;
        int uhi = thi && S->x >= 325 && (pending(0) || pending(1));
        redge(20, 20, 70, 54, 5, bhi ? ORANGE : BORDER, CARD);
        back_icon(55, 47, bhi ? ORANGE : WHITE);
        redge(110, 20, 205, 54, 5, pmi ? ORANGE : BORDER, CARD);
        center(212, 47, link_field_label(S->field), 0, pmi ? ORANGE : WHITE);
        redge(335, 20, 130, 54, 5, uhi ? ORANGE : BORDER, CARD);
        center(400, 47, "Reset", 0, !(pending(0) || pending(1)) ? LINK_DIM : uhi ? ORANGE : WHITE);
        for (int j = 0; j < 2; j++) {
            int x = j ? 251 : 20;
            redge(x, 87, 214, 58, 5, s == j ? ORANGE : BORDER, CARD);
            center(x + 107, 116, j ? "Select" : "All", 0, s == j ? ORANGE : GREY);
            if (j && solo)
                rrect(x + 16, 111, 9, 9, 3, ORANGE);
            int bh = ok && pressed && S->y >= 252 && (j ? S->x >= 242 : S->x < 242);
            redge(x, 263, 214, 65, 5, bh ? ORANGE : BORDER, CARD);
            unsigned bc = !ok ? LINK_DIM : bh ? ORANGE : WHITE;
            rect(x + 93, 293, 28, 5, bc);
            if (j)
                rect(x + 105, 282, 5, 27, bc);
        }
        const char *t = ok ? edit_text(buf) : "--";
        int w = 0;
        for (int i = 0; t[i]; i++)
            w += t[i] >= '0' ? glyph(0, 0, t[i], 3, -1) : t[i] == '.' ? 12 : 31;
        int x = 205 - w / 2, col = ok ? WHITE : LINK_DIM;
        for (; *t; t++)
            if (*t >= '0')
                x += glyph(x, 204, *t, 3, col);
            else if (*t == '.') {
                rect(x + 2, 226, 8, 8, col);
                x += 12;
            } else {
                rect(x, 201, 25, 6, col);
                if (*t == '+')
                    rect(x + 10, 191, 6, 26, col);
                x += 31;
            }
        int chi = pressed && S->y >= 155 && S->y < 252 && S->x >= 330 && pending(s);
        redge(335, 175, 130, 58, 5, chi ? ORANGE : BORDER, CARD);
        center(400, 204, "Apply", 0, !pending(s) ? LINK_DIM : chi ? ORANGE : WHITE);
    }
}
// Use the native 8-slot journal and its commit protocol. A Gr record starts
// with mode 0..2. Multi tags the high three spare bits of the packed record.
#define CACHE ((volatile uint8_t *)0x1000fe90u)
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
    if (len == 156)
        for (int i = 156; i < 244; i++)
            if (ext[i] != 255)
                return hash(ext, 244);
    return hash(ext, len);
}
// 17 x 21 bits fit in 45 bytes. Keep zoom in its native nibbles. Store
// 28 bytes in the slot, 11 in the extension tail, and 6 in the unused
// Model field (three bits per nibble to preserve native range checks).
static __attribute__((noinline)) unsigned preset_rows(uint8_t *ext, unsigned mask, int save) {
    unsigned slot = CACHE[0] & 7;
    volatile uint8_t *main = CACHE + 8 + slot * 28;
    uint8_t *zoom = ext ? ext + slot * 8 : 0;
    uint8_t *tail = ext ? ext + 156 + slot * 11 : 0;
    uint8_t bits[48];
    for (unsigned j = 0; j < 48; j++)
        ((volatile uint8_t *)bits)[j] = 0;
    if (!save && ext) {
        for (unsigned j = 0; j < 28; j++)
            bits[44 - j] = main[j];
        for (unsigned j = 0; j < 11; j++)
            bits[j + 6] = tail[j];
        for (unsigned j = 0; j < 8; j++) {
            unsigned v = zoom[64 + j];
            v = (v & 7) | ((v >> 1) & 56);
            bits[j * 6 / 8] |= v << (j * 6 % 8);
            bits[j * 6 / 8 + 1] |= v >> (8 - j * 6 % 8);
        }
    }
    init();
    unsigned live = 0;
    for (unsigned i = 0; i < 16 + SHIFT; i++) {
        unsigned shift = i * 21 % 8, pos = i * 21 / 8;
        Pulse r = get_row(i);
        if (save) {
            unsigned p = i == LOCAL && !enabled(i) ? clamp(S->saved_m, 20, 100) : r.p;
            unsigned v = !(mask & 1) ? 0 : (((p - 20) * 100 + r.n - 1) * 100 + r.h - 1) * 2 + enabled(i);
            for (unsigned j = 0; j < 4; j++)
                bits[pos + j] |= (v << shift) >> (8 * j);
            if (i != LOCAL) {
                unsigned z = mask & 2 ? r.z : 15;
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
            if ((mask & 2) && i != LOCAL)
                r.z = ext ? (zoom[i / 2] >> (i % 2 * 4)) & 15 : 0;
            if (i != LOCAL || (mask & 1))
                write_row(i, r.p, r.n, r.h, r.z);
        }
    }
    if (save) {
        bits[44] |= 0xa0;
        for (unsigned j = 0; j < 28; j++)
            main[j] = bits[44 - j];
        for (unsigned j = 0; j < 11; j++)
            tail[j] = bits[j + 6];
        for (unsigned j = 0; j < 8; j++) {
            unsigned pos = j * 6 / 8;
            unsigned v = (bits[pos] | bits[pos + 1] << 8) >> (j * 6 % 8);
            zoom[64 + j] = (v & 7) | ((v & 56) << 1);
        }
        ext[128 + slot] = mask & 3;
        CACHE[4] |= 1 << slot;
    } else if (mask & 1) {
        S->live = live;
        set_mask(S->live);
        S->dirty = 65535;
        S->rev++;
    }
    return 8;
}
void preset_pack(uint8_t *ext, unsigned mask) { preset_rows(ext, mask, 1); }
unsigned preset_action(unsigned action, unsigned mask) {
    if (action == 7)
        return multi() ? preset_rows(0, 3, 0) : preset_native(7, 0);
    unsigned status = preset_native(3, 0), slot = status & 7;
    if ((status & 32) || ((status & 8) && ((CACHE[8 + 28 * slot] >> 5) == 5) != multi()))
        return 32;
    if (!multi() || action == 6)
        return preset_native(action, action == 6 ? 0 : mask);
    mask &= 3;
    if (!mask)
        return 32;
    if (action == 2) {
        if (!preset_commit(mask | 128))
            return 8;
        CACHE[5] = 0; // Reload last committed slot after any write failure.
        preset_native(3, 0);
        return 32;
    }
    const uint8_t *main, *ext;
    if (!(status & 8) || preset_latest(&main, &ext) || !ext || !(mask &= ext[128 + slot]))
        return 32;
    return preset_rows((uint8_t *)ext, mask, 0);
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

static void paint_multi(uint16_t *p, int dy) {
    init();
    S->lcd = p;
    if (S->page == LINK)
        link_grid();
    else {
        TRAVEL->clip_top = dy > -360 ? 360 + dy : 0;
        rect(0, 41, 480, 1, 0);
        rect(0, 302, 480, 2, 0);
        rect(156, 304, 6, 56, 0);
        title();
        if (!S->page)
            footer();
        else
            return_button();
        if (!S->page) {
            sync_ring(!S->down);
            int n = 16 + SHIFT, k = ((int)S->top + (S->offset >= 43)) % n;
            int rel = (ordinal(S->sel) - k + n) % n;
            if (rel >= 3) {
                S->sel = row_id(rel > n / 2 ? k : (k + 2) % n);
                S->field = 0;
            }
            list();
            rect(0, 296, 480, 6, 0);
        } else {
            rect(0, 42, 480, 88, 0);
            rect(0, 212, 480, 90, 0);
            rect(0, 130, 2, 82, 0);
            rect(238, 130, 4, 82, 0);
            rect(478, 130, 2, 82, 0);
            detail();
        }
        TRAVEL->clip_top = 0;
    }
}

typedef void (*Flush)(void *, const int16_t *, uint16_t *);
extern unsigned native_display(void);
void display(void *driver, const int16_t *a, uint16_t *p, Flush flush) {
    volatile unsigned *buf;
    check_list();
    if (p && full_frame(a)) {
        int mode = U(SCREEN + 7);
        if ((U(CTRL) & 3) == 2 && !U(SETTINGS) &&
            ((mode == 0 && U(ROLE) == 0) || (mode == 2 && U(ROLE) == 4))) {
            unsigned idx = mode ? U(SLOT) : 0;
            int v = idx <= 6 ? U(POWER + idx) : 255;
            // Require both native +/- signs (any non-black color) so dialogs/drawer keep ownership.
            if (v >= 20 && v <= 100 && p[83 * 480 + 430] &&
                p[83 * 480 + (mode ? 113 : 50)]) {
                S->lcd = p;
                S->clip = 0;
                int left = mode ? 133 : 80;
                rect(left, 42, 410 - left, 83, 0);
                local_power(mode ? 271 : 240, 82, v);
            }
        }
        // Navigation queues the new root before LVGL replaces the outgoing screen.
        if ((mode == 1 || mode == 5) && WORD(native_display() + 16) !=
            WORD(SCREEN + (mode == 1 ? 0x68 : 0x64)))
            goto submit;
        if (U(LOCKED) && (WORD(SCREEN + 0x84) || !multi() || !master() || in_zoom()))
            goto submit;
        int g = multi() && grid();
        if (mode == 5 && !g && U(ROLE) == 3 && S->page != LINK)
            preset_caption(p);
        if (!g && S->menu) {
            S->menu = S->owner = S->down = S->key = 0;
            back();
        }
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
                            if (ry > -86 && ry < 302)
                                bright_badge(ry);
                        }
                    }
                }
            }
            TRAVEL->clip_top = 0;
        }
        if (g && !S->menu) {
            if (S->page || S->field) {
                restore_row();
                back();
                S->down = S->key = 0;
            }
            // Recover the original antialiased caption from the disabled foreground ramp.
            for (int y = 156; y < 204; y++)
                for (int x = 190; x < 290; x++) {
                    uint16_t *pixel = p + y * 480 + x;
                    int v = clamp(((*pixel >> 11) - 7) * 5 + 7, 7, 31);
                    if (v > 7)
                        *pixel = v * 2113 + (v >= 16 ? 32 : 0);
                }
        } else if (master() && multi() && drawer_y() < 0 && in_zoom()) {
            S->lcd = p;
            int dy = drawer_y();
            TRAVEL->clip_top = dy > -360 ? 360 + dy : 0;
            unsigned list_obj = WORD(GR_LIST);
            if (list_obj && WORD(list_obj + 8)) {
                int scroll = *(volatile int16_t *)(WORD(list_obj + 8) + 18);
                for (int i = 0; i < 16 + SHIFT; i++) {
                    int y = 42 + scroll + 86 * i;
                    if (y > -86 && y < 302)
                        bright_badge(y);
                }
            }
            return_button();
            TRAVEL->clip_top = 0;
        } else if (g || (master() && multi() && drawer_y() < 0 && !in_zoom())) {
            paint_multi(p, g ? -360 : drawer_y());
        }
    }
submit:
    // A line IRQ during composition may have acknowledged the previous frame.
    // Repeat LVGL's two word stores immediately before arming the VBlank reload.
    buf = *(volatile unsigned **)((uint8_t *)driver + 12);
    unsigned last = (buf[6] & 3) == 3;
    __asm volatile("cpsid i" :: "r"(last) : "memory");
    buf[4] = 1;
    buf[5] = last;
    flush(driver, a, p);
    __asm volatile("cpsie i" ::: "memory");
}
