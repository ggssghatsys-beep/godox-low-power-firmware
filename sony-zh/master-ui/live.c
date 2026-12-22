#include "native.h"
#include "it_abi.h"
#include "digits.h"
static Area zoom_back_bounds(void) { return (Area){177, 1, 223, 28}; }
static __attribute__((noinline)) void draw_u_arrow(void *c, Area a, int unused) {
    a.y1 += (a.y2 - a.y1 - 20) / 2;
    label_font(c, a, BACK, 65535, FONT_ICON);
}
#define decimal write_decimal
#include "wheel.h"
// Only consecutive single detents in the same numeric editor can accelerate.
// A batched hardware sample already represents multiple detents.
static __attribute__((noinline)) int dial_delta(int d, unsigned field, unsigned linked) {
    if (field < 1 || field > 3 || (d != 1 && d != -1)) {
        DIAL_TAG = 0;
        return d;
    }
    unsigned now = lv_tick_get(), dt = now - DIAL_TIME;
    unsigned tag = field | (linked << 3) | ((d < 0) << 4), previous = DIAL_TAG;
    unsigned rate = 0;
    if ((previous & 31) == tag && dt && dt <= 70)
        rate = dt <= 35 ? 2 : 1;
    DIAL_TIME = now;
    DIAL_TAG = tag | (rate << 5);
    unsigned prior = previous >> 5;
    return d * (1 + (rate < prior ? rate : prior));
}
#include "presets.h"
#if IS_R
#include "rslots.h"
#else
#include "slots.h"
extern void native_encoder(void *, void *);
#endif
#include "it_drawer.h"
#if IS_R
    uint8_t *step = PTR(0x1000fb54);
    if ((!tx || M10) && valid(step) && PTR(step + 4) == grid) {
        NATIVE(void (*)(void *, int, int), 0x804f9a2)(step, tx ? 10 : 165, tx ? 388 : 324);
        pad = 10;
    }
#endif
    NATIVE(void (*)(void *, int, unsigned), 0x804feb0)(grid, pad, 0);
    if (scroll_y(grid) != 162) scroll_to(grid, 162, 0);
}
void drawer_build(void *card) {
    void *grid = card ? PTR((uint8_t *)card + 4) : 0;
    if (!grid) return;
    NATIVE(void (*)(void *), 0x805005c)(grid);
    scroll_to(grid, 162, 0);
}
void menu_scroll(void *outer, int y, int anim) {
    if (!y) park_grid();
    else gr_layout(1);
    scroll_to(outer, y, anim);
}
static __attribute__((noinline)) int bottom_bounds(Area *a) {
    if (SCENE != 1 || !DRAWER || STATE->page || !popups_clear())
        return 0;
    uint8_t *preset = PTR(0x200018a8);
    if (!valid(preset) || PTR(preset + 4) != GRID) return 0;
    int y = ((Area *)(preset + 20))->y1 + 145;
    if (a) *a = (Area){10, y, 154, y + 53};
    return 1;
}
#if !IS_R
// The parent's Step overlay draws on the top layer, outside the grid clip.
int menu6(Area *a) {
    return bottom_bounds(a) && scroll_y(OUTER) == 0;
}
#endif
static Area pick_bounds(Area step) {
    return (Area){165, step.y1 - 64, 309, step.y2 - 64};
}
#define EXTRA W->extra
#define MENU_KEY W->menu_key
#define FIELD W->field
#define ARM W->arm

// Cancel pending RF commands on leaving the lamp page. Keep the OEM
// brightness, group settings and throttle timestamp intact.
#if IS_R
void leave_lamp(unsigned group) {
    // 0x080a8a20 also selects a group (0..16). Only 0xff ends the operation.
    if (group == 0xff) {
        *(volatile uint32_t *)0x1000fc20 = 0;
        // A page transition can bypass the last touch-up. Drop only the local
        // modeling-lamp gesture state. RF queue cleanup and brightness stay native.
        Q->reservedTap = 0;
        Q->gx = Q->gy = 0;
    }
    NATIVE(void (*)(unsigned), 0x80a6326)(group);
}
#else
__attribute__((naked)) void leave_lamp(void) {
    __asm volatile("ldrb r0, [r6, #7]\n"
                   "strb r4, [r6, #7]\n"
                   "cmp r0, #11\n"
                   "bne 1f\n"
                   "cmp r4, #11\n"
                   "beq 1f\n"
                   "ldr ip, =0x1000fc94\n"
                   "movs r0, #0\n"
                   "str r0, [ip]\n"
                   "str r0, [ip, #4]\n"
                   "str r0, [ip, #8]\n"
                   // Quick.reservedTap, gx and gy may survive a page leave.
                   "ldr ip, =0x1000f530\n"
                   "movs r0, #0\n"
                   "strb r0, [ip, #10]\n"
                   "strh r0, [ip, #20]\n"
                   "strh r0, [ip, #22]\n"
                   "1: movs r0, #0x28\n"
                   "bx lr");
}
#endif

// Native touch and SET share this event dispatch. Hide just the sync target
// from the comparison in TX Multi. Keep the LVGL focus list intact.
__attribute__((naked)) void sync_target(void) {
    __asm volatile("ldr ip, =0x20000be3\n"
                   "ldrb ip, [ip]\n"
                   "cmp ip, #1\n"
                   "bne 1f\n"
                   "ldr ip, =0x20000af9\n"
                   "ldrb ip, [ip]\n"
                   "and ip, ip, #3\n"
                   "cmp ip, #2\n"
                   "itt eq\n"
                   "moveq ip, #0\n"
                   "bxeq lr\n"
                   "1: ldr.w ip, [r7, #0x94]\n"
                   "bx lr");
}
// ARM 1..3 are pending drawer taps. 4 owns only the temporary TEST mask.
#define SELECT_ONLY (ARM == 4)
#include "it_link.h"
#include "it_gr.h"
int liveDraw(void *o, unsigned event, void *c) {
    if (o == GR_ROOT || Q->root != GR_ROOT || HIDDEN->cold) master_position();
    int rc = NATIVE(int (*)(void *, unsigned, void *), 0x808c826)(o, event, c);
    if (rc != 1 || !c)
        return rc;
    uint8_t *display = it_display();
    if (!display)
        return rc;
    // Screen post-draw precedes the native drawer, including partial scroll frames.
    if (o == PTR(display + 16)) {
        if (M10 && !STATE->page && B10 <= 1 &&
            SCENE == 1 && RADIO_MODE == 3) {
            if (W->panel == 2)
                zoom_list(c, M10);
            else
                wheel_draw(c);
        } else {
            uint8_t *p = local_pulse();
            if (p && *p == 255) {
                fill(c, (Area){0, 78, 319, 171}, 0, 0);
                label_font(c, (Area){0, 97, 319, 144}, "OFF", 65535, FONT_LG);
                if (!LOCAL_FIELD) menu_frame(c, *(Area *)(local_object(0) + 20));
            }
        }
        if (power_header()) {
            fill(c, (Area){132, 2, 180, 26}, 0x18c3, 8);
            label_font(c, (Area){132, 3, 180, 26}, "Step", 65535, FONT_UI);
        }
    }
    // Use the grid's own clip while it slides, before DRAWER is latched.
    if (o == GRID && SCENE == 1 && !FIELD) {
        if (M10) {
            // These actions are backed by disabled native objects. Paint the normal
            // card first.
            for (int i = 5; i <= 5 + IS_R; i++) {
                uint8_t *o = menu_child(i);
                if (o && !(MEM8(o + 28) & 1)) {
                    Area box = *(Area *)(o + 20);
                    fill(c, box, SHADE, 8);
                    box.y1 += 23;
                    label_font(c, box, i == 5 ? "Link" : "Preset", 65535, FONT_UI);
                }
            }
        }
        Area a;
        if (bottom_bounds(&a)) {
            for (int i = 9; i <= 10; i++) {
                Area box = i == 9 ? pick_bounds(a) : a;
                fill(c, box, SHADE, 8);
                if (EXTRA == i) menu_frame(c, box);
                if (i == 9) box.y1 += 15;
                label_font(c, box, i == 9 ? "Pick" : "Step", 65535, i == 9 ? FONT_UI : FONT_MED);
            }
        }
        if (extra_card(EXTRA) && here()) {
            uint8_t *card = menu_child(EXTRA);
            if (card)
                menu_frame(c, *(Area *)(card + 20));
        }
    }
    if (o == PTR(display + 32)) {
#if IS_R
        if (MEM8(0x1000fcda) == 5)
#else
        if (PTR(0x1000fa78))
#endif
            label_font(c, (Area){206, 0, 280, 24}, M10 ? "Multi" : "Gr", M10 ? TINT : 65535,
                       FONT_UI);
        if (overlay() && here()) {
            unsigned choices = enabled();
            if (W->moved >= 3) {
                if (Q->carry < 172) slide_pane(c, PICK, Q->carry, choices);
                slide_pane(c, VALUE, Q->carry - 172, choices);
            } else paint(c, E->pane, choices);
        }
        else if (Q->quick && master_ready())
            draw_quick(c);
        else if (STATE->page == 1 && gr_live() && visible_mask())
            zoom_list(c, M10);
        else if (gr_live() && !visible_mask()) {
            fill(c, (Area){0, 29, 319, 171}, 0, 0);
            text10(c, 0, 83, 319, "OFF", 0x94b2, FONT_UI);
        }
    }
    return rc;
}
static int inside(int x, int y, Area a) {
    return x >= a.x1 && x <= a.x2 && y >= a.y1 && y <= a.y2;
}
static __attribute__((noinline)) int link_hit(int x, int y) {
    if (E->pane == PICK) {
        if (FIELD && inside(x, y, actions[7])) return 18;
        if (FIELD && inside(x, y, actions[8])) return 19;
        return grid_hit(x, y, PICK_TOP, PICK_STEP, 1);
    }
    if (E->pane == PARAM) return (x >= 160) + 2 * (y >= 86);
    if (y >= 130) return 7 + (x >= 160);
    if (y >= 36 && y < 76) return 3 + (x >= 160);
    for (int i = 0; i < 7; i++)
        if (inside(x, y, actions[i])) return i;
    return -1;
}
static void item(int i) {
    *nav = 0;
    if (E->pane == PICK) {
        if (i == 17) { closeLink(); return; }
        if (i == 18) E->pane = VALUE;
        else {
            unsigned choices = enabled();
            if (i == 19 || (choices >> i & 1)) {
                E->cursor = i;
                pick_light(i == 19 ? 17 : i, choices);
                sync_edit();
                return;
            }
        }
    } else if (E->pane == PARAM) {
        FIELD = 1 + i;
        E->pane = VALUE;
        sync_edit();
        return;
    } else if (i == 6) { closeLink(); return; }
    else if (i == 5) E->pane = PICK;
    else if (i == 0) E->pane = PARAM;
    else if (i == 3 || i == 4) E->scope = i - 3;
    else {
        if (i == 1) commit_scope();
        else if (i == 2) undo_edits();
        else offset_edit(i == 7 ? -1 : 1);
        sync_edit();
        return;
    }
    refresh();
}
static void dial_link(int d, int click) {
    if (E->pane == VALUE) {
        if (!*nav) {
            if (click)
                *nav = 1;
            else {
                offset_edit(dial_delta(d, FIELD, 1));
                sync_edit();
                return;
            }
        } else if (click) {
            item(*nav - 1);
            return;
        } else {
            do {
                *nav = 1 + (*nav + (d < 0 ? 5 : 7)) % 7;
            } while ((*nav == 2 && !pending(E->scope)) ||
                     (*nav == 3 && !pending(0) && !pending(1)));
        }
    } else if (E->pane == PARAM) {
        if (click) {
            E->pane = VALUE;
            sync_edit();
            return;
        } else
            FIELD = 1 + (FIELD - 1 + (d < 0 ? 3 : 1)) % 4;
    } else if (click) {
        item(E->cursor);
        return;
    } else if (d) {
        int i = E->cursor;
        unsigned m = enabled(), valid = m | (3u << 17) | (!!m << 19);
        if (!FIELD) valid = m | (1u << 17);
        do
            i = (i + (d < 0 ? 19 : 1)) % 20;
        while (!(valid >> i & 1));
        E->cursor = i;
    }
    refresh();
}
static void open_step(void) {
    open_native_page(2);
    refresh();
}
static int bottom_hit(int x, int y) {
    Area a;
    if (!bottom_bounds(&a)) return 0;
    if (inside(x, y, a)) return 10;
    return inside(x, y, pick_bounds(a)) ? 9 : 0;
}
// Single Test7 address set; build_master.py RMAP relocates all 5 for iT32R.
#define ML_LEVEL   MEM8(0x20000ae9)
#define ML_MASTER  MEM8(0x1000fce8)
#define ML_UI      0x20001eb0u
#define ML_BAR_SET 0x80419d8u
#define ML_LBL_FMT 0x804ac0au
static __attribute__((noinline)) int local_ml_active(void) {
    return SCENE == 11 && !ML_MASTER && !DRAWER && input_clear();
}
static inline void clear_mod_drag(void) {
    Q->reservedTap = 0;
    Q->gx = Q->gy = 0;
}
static __attribute__((noinline)) void ml_step(int delta) {
    int v = bound((int)ML_LEVEL + delta, 0, 9);
    ML_LEVEL = (uint8_t)v;
    void *bar = PTR(ML_UI + 0x24);
    void *lbl = PTR(ML_UI + 0x30);
    if (bar)
        NATIVE(void (*)(void *, int, int), ML_BAR_SET)(bar, v + 1, 1);
    if (lbl)
        NATIVE(void (*)(void *, const char *, int), ML_LBL_FMT)(lbl, "%d", v + 1);
}
static __attribute__((noinline)) void link_step(void) {
    int diff = Q->prev - Q->carry, step = (magnitude(diff) + 1) / 2;
    if (step < 24) step = 24;
    if (magnitude(diff) <= step) {
        if (Q->prev == 344) { closeLink(); return; }
        if (valid(OUTER)) it_clear_flag(OUTER, 1);
        E->pane = !!Q->prev;
        W->moved = 0;
        W->press = 0;
    } else Q->carry += diff > 0 ? step : -step;
    refresh();
}
// A cancelled contact stays cancelled until lift, even after re-entry.
// Zero means no pending TX tap. Group+1 also represents local M (group 0).
enum { IDLE, BODY_PRESS, TX_PRESS, CANCELLED, DOUBLE_TAP_MS = 512 };
static void clear_gr_touch(void) { W->gr_press = W->gr_group = 0; }
static __attribute__((noinline)) void gr_touch(int x, int y, int down) {
    unsigned role = SCENE;
    if (role > 1 || HIDDEN->latch || Q->quick || FIELD || !gr_mode_ready()) {
        clear_gr_touch();
        return;
    }
    unsigned now = lv_tick_get();
    if (!role || now - W->gr_tick > DOUBLE_TAP_MS) W->gr_group = 0;
    int target = role ? TX_PRESS : BODY_PRESS;
    int hit = role ? !Q->grPress && x >= 48 && y >= 30 && y < 160
                   : x >= 68 && x < 252 && y >= 50 && y < 145;
    int press = W->gr_press;
    if (press == IDLE) {
        if (!down) return; // LVGL repeats releases while idle.
        Q->gx = x;
        Q->gy = y;
        press = STATE->pressed ? CANCELLED : target;
    }
    W->gr_press = down ? press : IDLE;
    if (!hit || press != target || magnitude(x - Q->gx) > 10 || magnitude(y - Q->gy) > 10) {
        if (down) W->gr_press = CANCELLED;
        W->gr_group = 0;
        return;
    }
    if (down) return;
    if (!role) {
        cycle_gr_mode(0);
        return;
    }
    unsigned g = gr_row_at(y);
    if (g > 16) W->gr_group = 0;
    else if (W->gr_group == g + 1) {
        W->gr_group = 0;
        // Test7 sender_touch_action also cycles an already editing row.
        // Consume only its matching click, preserving native focus and release.
        if (STATE->power_tap_focus == (g ? g : 17)) STATE->power_tap_focus = 0;
        cycle_gr_mode(g);
    } else {
        W->gr_group = g + 1;
        W->gr_tick = now;
    }
}
void liveTouch(void *data) {
    uint8_t *level = (uint8_t *)data + 14;
    int x = bound(((int16_t *)data)[0], 0, 319), y = bound(((int16_t *)data)[1], 0, 171),
        down = !!*level;
    // Clear only the MOD drag states. Values 1 and 2 belong to the local
    // OFF tap and must survive until its release sample toggles the cell.
    int ml = local_ml_active();
    if (!ml && Q->reservedTap >= 3)
        clear_mod_drag();
    gr_touch(x, y, down);
    if (HIDDEN->latch) {
        HIDDEN->latch = down;
        *level = 0;
        return;
    }
    if (!DRAWER && SCENE <= 2 && down && y <= 36 && valid(OUTER) && scroll_y(OUTER) >= 170)
        park_grid();
    if (SCENE == 1 && !M10 && STATE->page == 3) {
        if (down && !STATE->pressed) {
            Q->gx = x;
            Q->gy = y;
            Q->sample = lv_tick_get();
        } else if (STATE->pressed && Q->gx >= 280 && edge_ok(Q->gx - x, y - Q->gy)) {
            NATIVE(void (*)(int), 0x80a9f58)(0);
            if (DRAWER) close_drawer();
            Q->root = 0;
            master_position();
            HIDDEN->latch = down;
            *level = 0;
            return;
        }
    }
    if (ml) {
        if (down && y >= 28 && !Q->reservedTap) {
            Q->reservedTap = 3;
            Q->gx = x;
            Q->gy = y;
        } else if (Q->reservedTap >= 3) {
            if (down) {
                int dx = x - Q->gx, dy = y - Q->gy;
                if (Q->reservedTap == 3 && magnitude(dx) >= 12 && magnitude(dx) >= magnitude(dy))
                    Q->reservedTap = 4;
                if (Q->reservedTap == 4) {
                    int step = dx / 18;
                    if (step) {
                        ml_step(step);
                        Q->gx += step * 18;
                    }
                    *level = 0;
                    return;
                }
            } else {
                int was_drag = Q->reservedTap == 4;
                Q->reservedTap = 0;
                if (was_drag) {
                    *level = 0;
                    return;
                }
            }
        }
    }
    if (Q->reservedTap < 3) {
    // Observe the native slider gesture. Only a stationary release on the number toggles.
    uint8_t *cell = local_pulse();
    if (cell && down && !STATE->pressed && !Q->reservedTap && x >= 68 && x < 252 && y >= 83 && y < 142) {
        Q->reservedTap = 1;
        Q->gx = x;
        Q->gy = y;
    }
    if (Q->reservedTap) {
        if (!cell || magnitude(x - Q->gx) > 10 || magnitude(y - Q->gy) > 10)
            Q->reservedTap = 2;
        if (!down) {
            if (cell && Q->reservedTap == 1)
                toggle_local_off(cell);
            Q->reservedTap = 0;
        }
    }
    }
    if (down) {
        if (!FIELD && !STATE->page)
            release_extra();
        DIAL_TAG = 0;
    }
    if (M10)
        Q->root = 0;
    if (!master_ready()) {
        Q->root = 0;
        Q->grPress = Q->quick = 0;
    } else if (quick_touch(x, y, down) || badge_touch(x, y, down)) {
        *level = 0;
        return;
    }

    if (SCENE == 1 && DRAWER && !FIELD) {
        if (down && !STATE->pressed) gr_layout(1);
        uint8_t *held = &HIDDEN->held_card;
        if (down && !STATE->pressed && !*held) *held = bottom_hit(x, y);
        else if (*held) {
            int bh = bottom_hit(x, y);
            if (!down || *held != bh) {
                int action = *held;
                *held = 0;
                if (!down && action == bh) {
                    STATE->pressed = STATE->lock = ARM = 0;
                    if (action == 9) open_pick(); else open_step();
                    *level = 0;
                    return;
                }
            }
        }
    } else HIDDEN->held_card = 0;
    if (!here()) {
        if (overlay())
            closeLink();
        ARM = 0;
    } else if (overlay()) {
        if (W->moved == 4) {
            HIDDEN->latch = down;
        } else if (down && !W->press) {
            W->press = 1;
            W->x = x;
            W->y = y;
            W->moved = 0;
            Q->sample = lv_tick_get();
            if ((E->pane == PICK && y >= 134) || (E->pane == VALUE && y >= 126))
                refresh();
        } else if (W->press) {
            int dx = x - W->x, dy = y - W->y;
            if (W->moved != 3 && W->x >= 280 && edge_ok(-dx, dy)) {
                closeLink();
                HIDDEN->latch = down;
                *level = 0;
                return;
            }
            int ax = magnitude(dx), ay = magnitude(dy);
            if (!W->moved && (ax >= 10 || ay >= 10))
                W->moved = down && FIELD && E->pane <= VALUE && ay * 4 >= ax * 5 ? 3 : 1;
            if (W->moved == 3) {
                // One continuous coordinate: PICK 0, VALUE 172, TX 344.
                int base = E->pane * 172;
                int pos = bound(base - dy, 0, base + 172);
                Q->carry = pos;
                if (down) {
                    if (valid(OUTER)) {
                        if (pos > 172) it_add_flag(OUTER, 1);
                        else it_clear_flag(OUTER, 1);
                    }
                } else {
                    W->moved = 4;
                    W->press = 0;
                    *nav = 0;
                    Q->prev = base + (Q->carry >= base + 36 ? 172 : Q->carry <= base - 36 ? -172 : 0);
                }
                refresh();
            } else if (down && E->pane == VALUE && inside(W->x, W->y, actions[0]) && ax >= 16) {
                *nav = 0;
                offset_edit(bound(dx / 16, -5, 5));
                W->x = x;
                W->moved = 2;
                sync_edit();
            } else if (!down) {
                W->press = 0;
                int hit = link_hit(x, y);
                if (!W->moved && hit >= 0 && hit == link_hit(W->x, W->y)) item(hit);
                else refresh();
            }
        }
        *level = 0;
        return;
    } else if (down) {
        if (!ARM) {
            int hit = tile(x, y);
            ARM = hit ? hit : 2;
            W->x = x;
            W->y = y;
        } else if (magnitude(W->y - y) > 12 || magnitude(W->x - x) > 12)
            ARM = 2;
    } else if (ARM) {
        int open = ARM == tile(x, y) ? ARM : 0;
        ARM = 0;
        if (IS_R && open == 3) {
            open_native_page(5);
            *level = 0;
            return;
        }
        if (open == 1)
            open_link();
    }
    if (wheel_touch(data, x, y, down)) {
        *level = 0;
        return;
    }
    if (STATE->page == 1 && down && !STATE->pressed) {
        Q->prev = x;
        Q->carry = 0;
    }
    // Use the native OPEN_STEP lock for release, drag cancellation and menu swipes.
    int step = down && !STATE->pressed && x >= 132 && x <= 180 && y <= 27 && power_header();
    NATIVE(void (*)(void *), 0x8091000)(data);
    master_position();
    if (step && STATE->pressed) {
        STATE->lock = 2;
        *level = 0;
    }
}
// Gr uses one native object for the last two positions. Multi on R registers
// Step before the preceding row. Navigate by screen order, never by heap order.
static __attribute__((noinline)) void *drawer_focus(void) {
    void *g = LVGL_GROUP;
    return g ? it_focused(g) : 0;
}
static void drawer_move(void) {
    volatile int *delta = &ENC_DELTA;
    unsigned scene = SCENE;
    if (!*delta || !DRAWER || STATE->page || scene > 2 ||
        !popups_clear() ||
        LOCK_FLAG)
        return;
    void *grid = GRID, *f = drawer_focus();
    if (!grid || !f || PTR((uint8_t *)f + 4) != grid)
        return;

    int i = 0, d = *delta > 0 ? 1 : -1;
    while (i < 10 && menu_child(i) != f)
        i++;
    if (i == 10)
        return;
    if (EXTRA) i = EXTRA;
    unsigned brand = BRAND;
    int count = scene == 1 ? 11 : 10;
    invalidate(grid);
    *delta = 0;
    for (int n = 0; n < count; ++n) {
        i = (i + d + count) % count;
        if (scene == 1 && i >= 9) {
            EXTRA = i;
            NATIVE(void (*)(void *, unsigned), 0x804c138)(f, 6);
            scroll_to(grid, 290, 0);
            return;
        }
        if (i == 8 && (scene != 1 || M10 || !brand_ok(brand))) continue;
        uint8_t *target = menu_child(i);
        if (!target || (MEM8(target + 28) & 1))
            continue;
        int proxy = extra_card(i) && here();
        if (!proxy && (MEM8(target + 32) & 128))
            continue;
        // Outside master mode both models supply a real Step object. Some
        // R mounts omit the last row entirely. Never synthesize a missing tile.
        if (i == 8 && (scene != 1 || target != PTR(0x1000ff88)))
            continue;
        if (i == 9 && !(IS_R ? target == PTR(0x1000fb54) : (MEM8(target + 31) & 0x40)))
            continue;
        if (proxy) {
            EXTRA = i;
            NATIVE(void (*)(void *, unsigned), 0x804c138)(f, 6);
        } else {
            EXTRA = 0;
            it_focus(target);
            if (target == f)
                native_highlight(f);
        }
        Area *a = (Area *)(target + 20);
        if (a->y1 < 0 || a->y2 >= 172)
            scroll_to(grid, (i / 2 - (i >= 2 && a->y1 >= 0)) * 81, 0);
        else if (IS_R && scene == 1 && brand == 6)
            // Pentax has no native last row. Cancel LVGL's pending scroll
            // to the padded bottom when the selected card is already visible.
            scroll_to(grid, scroll_y(grid), 0);
        break;
    }
}
void liveEncoder(void *d, void *data) {
    if (W->gr_press || W->gr_group) {
        if (Q->quick || FIELD || !gr_mode_ready() || SCENE > 1) clear_gr_touch();
    }
    if (local_ml_active()) {
        int v = ENC_DELTA;
        if (v) {
            ml_step(bound(v, -3, 3));
            ENC_DELTA = 0;
            ((int16_t *)data)[6] = 0;
            uint8_t *k = (uint8_t *)data + 14;
            if (!*k)
                return;
        }
    } else if (Q->reservedTap >= 3) {
        clear_mod_drag();
    }
    if (M10 || !master_ready())
        Q->root = 0;
    if (overlay() && !here())
        closeLink();
    if (W->key || !M10 || (!FIELD && DRAWER))
        DIAL_TAG = 0;
    if (!here() && !(DRAWER && SCENE == 1 && EXTRA >= 9 && STATE->page <= 2)) {
        release_extra();
        MENU_KEY = 0;
    }
    int local = local_multi_ready();
    if (local || overlay() || wheel_live() || (gr_live() && !visible_mask()) || (Q->quick && master_ready())) {
        int v = ENC_DELTA;
        ENC_DELTA = 0;
#if IS_R
        NATIVE(void (*)(void *, void *), 0x80979d8)(d, data);
#else
        native_encoder(d, data);
#endif
        ((int16_t *)data)[6] = 0;
        uint8_t *k = (uint8_t *)data + 14;
        if (*k)
            DIAL_TAG = 0;
        if (!DRAWER && !overlay()) W->saved_focus = 0;
        if (local) local_input(v, !!*k);
        else if (overlay() && W->moved >= 3) {
            W->key = 0;
            if (W->moved == 4) link_step();
        } else if (overlay() || Q->quick) {
            int click = !*k && W->key;
            W->key = !!*k;
            if (Q->quick)
                quick_key(-bound(v, -3, 3), click);
            else if (click || v)
                dial_link(-bound(v, -3, 3), click);
        } else
            wheel_key(v, !!*k);
        *k = 0;
        return;
    }
    if (!DRAWER || !M10)
        Q->origin = 0;
    else if (W->panel == 2)
        Q->origin = 1;
    if (DRAWER && !W->panel && M10 && SCENE == 1) {
        if (W->focus) W->saved_focus = W->focus;
    } else W->saved_focus = 0;
    W->panel = W->focus = W->key = 0;
    if (Q->hidden) {
        if (*(const volatile uint32_t *)HIDE_BASE == 0xFFFFFFFFu)
            hidden_flash(1, Q->hidden);
        if (gr_live())
            gr_layout(0);
    }
    drawer_move();
    if (gr_mode_ready() && !Q->quick && !FIELD) {
        uint8_t *key = (uint8_t *)data + 14;
        if (*key) {
            if (GR_SET_TICKS < 254) {
                GR_SET_TICKS++;
                if (GR_SET_TICKS == 15) {
                    GR_SET_TICKS = 255;
                    clear_gr_touch();
                    cycle_gr_mode(gr_focused_group());
                    *key = 0;
                }
            } else {
                *key = 0;
            }
        } else {
            GR_SET_TICKS = 0;
        }
    } else {
        GR_SET_TICKS = 0;
    }
    NATIVE(void (*)(void *, void *), 0x809647e)(d, data);
    master_position();
    int choice = EXTRA;
    if (choice && !STATE->page) {
        uint8_t *key = (uint8_t *)data + 14;
        int click = !*key && MENU_KEY == choice;
        MENU_KEY = *key ? choice : 0;
        *key = 0;
        if (click) {
            if (choice == 9) open_pick();
            else if (choice == 10) open_step();
            else if (choice == 5) open_link();
            else if (IS_R) open_native_page(5);
        }
    } else
        MENU_KEY = 0;
}
const uint8_t *large_glyph(const void *font, unsigned cp) {
    typedef const uint8_t *(*Reader)(const void *, unsigned);
    const uint8_t *p = NATIVE(Reader, 0x8047998)(font, cp);
    if (!p || !*p)
        return p ? p + 1 : 0;
    return glyph_read(font, cp);
}

// Local Multi uses Gr's selected minimum and detent grid. OFF is preserved
// until the user increases power. RX packets keep their original precision.
unsigned pulse_step(unsigned down, unsigned p) {
    int cap = active_cap();
    if (p == 255)
        return down ? p : cap;
    unsigned step = THIRDS ? 3 : 1;
    int v = NATIVE(int (*)(unsigned, unsigned, unsigned, unsigned),
                   0x802e504)(down, p, step, 0x20000942);
    return bound(v, 20, cap);
}
unsigned pulse_slide(uint8_t *p, int last, int pos) {
    int cap = active_cap(), v = *p == 255 ? cap : *p;
    int delta = pos - last, thirds = THIRDS;
    int next = step_power(v, thirds ? (delta + (delta > 0 ? 1 : -1)) / 2 : delta * 3 / 2,
                          cap, thirds);
    *p = next;
    return 100 - next;
}

#include "it_z63.h"
