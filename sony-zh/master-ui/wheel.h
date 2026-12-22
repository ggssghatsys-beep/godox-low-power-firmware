typedef struct {
    uint8_t power, count, hz;
} Pulse;
typedef struct {
    Pulse p[17];
    uint8_t ready, sel, focus, key, press, moved, gr_press;
    int16_t x, y;
    uint8_t saved_focus, gr_group;
    uint16_t dirty, pick_owned; // radio bits A..9, excluding the local M row
    uint8_t auto_mm, panel, origin, top, origin_cap;
    // UI, encoder and radio share the remaining bytes before glyph scratch.
    uint8_t field, arm, nav;
    volatile uint32_t selected, dial_time;
    volatile uint8_t dial_tag, channel, id, synced, mount, restore;
    uint8_t gr_set_ticks, menu_key : 4, extra : 4;
    uint32_t gr_tick;
} Wheel;
#define WHEEL_BASE 0x1000f6c0
#define W ((Wheel *)WHEEL_BASE)
_Static_assert(offsetof(Wheel, gr_press) == 57 && offsetof(Wheel, x) == 58 &&
               offsetof(Wheel, gr_group) == 63 && offsetof(Wheel, dirty) == 64 &&
               offsetof(Wheel, origin_cap) == 72 && offsetof(Wheel, field) == 73 &&
               offsetof(Wheel, nav) == 75 && offsetof(Wheel, selected) == 76 &&
               offsetof(Wheel, dial_time) == 80 && offsetof(Wheel, dial_tag) == 84 &&
               offsetof(Wheel, channel) == 85 && offsetof(Wheel, restore) == 89 &&
               offsetof(Wheel, gr_set_ticks) == 90 && offsetof(Wheel, gr_tick) == 92 &&
               WHEEL_BASE + sizeof(Wheel) == 0x1000f720, "Wheel/glyph ABI");
#define SEL W->selected
#define DIAL_TIME W->dial_time
#define DIAL_TAG W->dial_tag
#define M10 ((MEM8(0x20000af9) & 3) == 2)
#define B10 MEM8(0x200000c9)
#define ACC10 0xfd00
static void mirror10(void);
#include "quick.h"
static inline unsigned group_addr(unsigned i) {
    return (i + B10 - (i >= 6 ? 16 : 0)) & 255;
}
static inline unsigned group_face(unsigned g) {
    return g < 6 ? 0x8078da4 : g == 6 ? 0x809cfc4 : 0x809cfa8;
}
// zpack_get / zpack_set / zpack_valid live in ../flash_math.h
static __attribute__((noinline)) int ceiling(int p, int h) {
    return times_limit(0x8061ff6, p, h);
}
static __attribute__((noinline)) void limit10(Pulse *p) {
    unsigned raw = bound(p->power & 127, 20, 100);
    p->power = (p->power & 128) | raw;
    unsigned max = ceiling(raw, p->hz);
    if (p->count > max)
        p->count = max;
}
static void clamp12(void);
static __attribute__((noinline)) void start10(void) {
    if (W->ready && W->origin_cap != 100)
        clamp12();
    W->origin_cap = 100;
    if (!W->ready) {
        unsigned v = MEM8(0x1000ff34);
        if (v < 20 || v > 100)
            v = 20;
        Pulse base = {(uint8_t)v, (uint8_t)bound(MEM8(0x20000ae0), 1, 100),
                      (uint8_t)bound(MEM8(0x20000ae2), 1, 100)};
        limit10(&base);
        int b10 = B10;
        for (int i = 0; i <= 16; i++) {
            Pulse *p = W->p + i;
            p->power = base.power |
                ((i < 1 - b10 || i >= 5 - b10 || MEM8(0x20000b3b + i + b10) != 1) ? 128 : 0);
            p->count = base.count;
            p->hz = base.hz;
        }
        W->sel = HIDDEN->multi_last_sel < 17 ? HIDDEN->multi_last_sel : 1;
        W->ready = 1;
        // multi_rf schedules the initial sync only in single-shooter mode.
        W->dirty = 0;
    }
    if (HIDDEN->cold) {
        load_parameters();
        mute_hidden();
    }
    if (Q->hidden) {
        for (int i = 0; i < 17; i++)
            if (Q->hidden >> i & 1)
                W->p[i].power |= 128;
    }
    W->sel = next_group(W->sel, 0, visible_mask());
}
static __attribute__((noinline)) int included(unsigned row) {
    unsigned mask = SEL;
    return !mask || (mask >> row & 1);
}
static __attribute__((noinline)) void mirror10(void) {
    unsigned mask = 0;
    for (unsigned i = 0; i < 4; i++) {
        unsigned on = included(i + 1 - B10) && !(W->p[i + 1 - B10].power & 128);
        MEM8(0x20000b3c + i) = on;
        mask |= on << i;
    }
    MEM8(0x200009fa) = mask;
    Pulse *p = W->p + 1 - B10;
    MEM8(0x1000ff34) = p->power & 127;
    MEM8(0x20000ae0) = p->count;
    MEM8(0x20000ae2) = p->hz;
}
static __attribute__((noinline)) int units12(int v) { return THIRDS ? deci_to_third(v) : v; }
static __attribute__((noinline)) void clamp12(void) {
    if (!W->ready)
        return;
    for (unsigned i = 0; i < 17; i++)
        limit10(W->p + i);
    W->dirty = 65535;
    if (M10 && MEM8(0x20000828) == 3)
        mirror10();
}
static __attribute__((noinline)) void change10(int d, int toggle) {
    int s = W->sel, f = W->focus, old_focus = f;
    Pulse *p = W->p + s;
    unsigned vis = visible_mask();
    if (!(vis >> s & 1))
        return;
    int old_s = s, old_p = p->power, old_n = p->count, old_h = p->hz;
    int old_z = s ? (int)zoom_choice(s - 1) : 0;
    if (toggle)
        p->power ^= 128;
    else if (!f) {
        HIDDEN->multi_last_sel = W->sel = next_group(s, bound(d, -16, 16), vis);
    } else if (f == 1)
        p->power = step_power(p->power & 127, d, 100, THIRDS);
    else if (f == 2)
        p->count = bound(p->count + d, 1, 100);
    else if (f == 3)
        p->hz = bound(p->hz + d, 1, 100);
    else if (s) {
        STATE->zoom[s - 1] = bound(zoom_choice(s - 1) + d, 0, ZOOM_MAX);
        STATE->managed |= 1u << (s - 1);
    }
    if (W->sel == old_s && p->power == old_p && p->count == old_n && p->hz == old_h &&
        (!s || (int)zoom_choice(s - 1) == old_z))
        return;
    if (toggle || f) {
        limit10(p);
        mirror10();
        if (s)
            W->dirty |= 1u << (s - 1);
    }
    if (!toggle && !W->panel && old_focus == 1 && W->focus == 1)
        refresh_area(62, 76, 319, 171);
    else if (!toggle && W->panel == 2 && old_focus == 4 && W->focus == 4)
        refresh_area(0, 30, 319, 171);
    else
        refresh();
}
static __attribute__((noinline)) void close11(void) {
    if (W->panel == 2)
        W->sel = next_group(W->origin, 0, visible_mask());
    W->panel = W->focus = W->key = W->press = 0;
    refresh();
}
#include "gesture.h"
static __attribute__((noinline)) void text10(void *c, int x, int y, int width, const char *t, unsigned color, unsigned font) {
    label_font(c, (Area){x, y, x + width - 1, y + 49}, t, color, font);
    if (font != GRDIGITS && font != GRPREFIX && font != 0x8078da4)
        label_font(c, (Area){x + 1, y, x + width, y + 49}, t, color, font);
}
#define num10(b, v) decimal((b), (unsigned)(v))
static const char groups11[] = "MABCDEF0123456789";
static const char *mm11(unsigned s, char *buf) {
    if (!s)
        return "--";
    unsigned z = zoom_choice(s - 1);
    if (!z)
        return "AUTO";
    char *q = num10(buf, focal_steps[z].mm);
    *q++ = 'm';
    *q++ = 'm';
    *q = 0;
    return buf;
}
static __attribute__((noinline)) void detail_draw11(void *c) {
    char buf[12];
    if (W->panel == 1) {
        fill(c, (Area){0, 0, 319, 171}, 0, 0);
        fill(c, (Area){0, 81, 319, 131}, 0x2945, 0);
        draw_u_arrow(c, (Area){261, 1, 309, 41}, 0);
        for (int i = 0; i < 2; i++) {
            int x = 50 + i * 112;
            unsigned color = W->focus == 2 + i ? ACC10 : 65535;
            int en = MEM8(0x2000152c + MEM8(0x200000d8)) == 1;
            label_font(c, (Area){x, 17, x + 107, 42},
                       en ? (i ? "Hz" : "Count") : (i ? "\u9891\u7387" : "\u6b21\u6570"), color,
                       0x80651ac);
            Pulse *p = W->p + W->sel;
            num10(buf, i ? p->hz : p->count);
            text10(c, x, 92, 108, buf, 65535, GRDIGITS);
            for (int k = 0; k < 2; k++) {
                if (W->press && !W->moved && (W->x < 160) == !i &&
                    (k ? W->y > 131 : W->y >= 40 && W->y < 81))
                    fill(c, (Area){x + 26, k ? 135 : 59, x + 82, k ? 153 : 77}, 0x39e8, 5);
                for (int j = 0; j < 7; j++) {
                    int y = k ? 147 - j : 65 + j;
                    fill(c, (Area){x + 54 - j, y, x + 54 + j, y}, color, 0);
                }
            }
        }
    }
}
#include "zoom.h"

static void native_power_off(void *c) {
    label_font(c, (Area){64, 87, 318, 128}, "OFF", 65535, FONT_LG);
}
static __attribute__((noinline)) void wheel_draw(void *c) {
    start10();
    unsigned vm = visible_mask();
    if (W->panel == 1 && vm) {
        detail_draw11(c);
        return;
    }
    unsigned s = W->sel, f = W->focus;
    Pulse *p = W->p + s;
    int raw = p->power & 127, v = (raw + 9) / 10;
    fill(c, (Area){0, 28, 319, 171}, 0, 0);
    fill(c, (Area){3, 30, 60, 169}, 0x2104, 10);
    if (!vm) {
        native_power_off(c);
        return;
    }
    fill(c, (Area){4, 75, 59, 124}, f ? 0x3186 : 0x4208, 6);
    for (int j = -1; j <= 1; j++) {
        int a = next_group(s, j, vm);
        if (j && a == s)
            continue;

        char name[2] = {groups11[a], 0};
        text10(c, 4, j ? 86 + 45 * j : 83, 57, name, j ? 0x94b2 : 65535,
               j ? 0x80679f0 : group_face(a));
        if (!j)
            fill(c, (Area){19, 116, 45, 119}, ACC10, 2);
    }
    char pair[16], mm[10];
    char *q = num10(pair, p->count);
    int nc = q - pair;
    *q++ = '-';
    q = num10(q, p->hz);
    int nh = q - pair - nc - 1;
    *q++ = ' ';
    *q++ = 'H';
    *q++ = 'z';
    *q = 0;
    // Native 20/17 px glyphs with vertical overstrike for 21/19 px ink height.
    const char *focal = mm11(s, mm);
    for (int i = 0; i < 5; i++) {
        int z = i >= 2, x = (z ? 216 : 62) + (i & 1);
        label_font(c, (Area){x, 36 + i, x + (z ? 102 : 152), 69}, z ? focal : pair,
                   z && !s ? 0x8c71 : 65535, z ? 0x80747a8 : FONT_MED);
    }
    if (f == 2 || f == 3) {
        int x0 = 62 + (153 - (16 * (nc + nh) + 49)) / 2;
        int ul = f == 2 ? x0 : x0 + 16 * nc + 8;
        int ur = ul + 16 * (f == 2 ? nc : nh) - 1;
        fill(c, (Area){ul, 66, ur, 68}, ACC10, 1);
    }
    if (p->power & 128) {
        native_power_off(c);
        if (f == 1)
            fill(c, (Area){151, 131, 231, 134}, ACC10, 2);
        return;
    }
    char b[8];
    int width = DIGIT_WIDTH * (num10(b, 1 << v) - b);
    unsigned col = 65535;
    int extra = v * 10 - raw;
    // Match baselines at y=119 (prefix 32/0, native digits 33/3).
    // Keep the denominator centered over the slider, independent of trim.
    int left = 191 - width / 2 - (v == 10 ? 4 : 0);
    text10(c, left - PREFIX_WIDTH, 87, PREFIX_WIDTH, "/", col, GRPREFIX);
    text10(c, left, 89, width, b, col, GRDIGITS);
    if (extra) {
        char suffix[] = {'+', '0', '.', '0' + extra, 0};
        text10(c, left + width + 2, 102, 39, suffix, col, 0x80651ac);
    }
    int hi = W->press && !W->moved && W->y >= 76 && W->y < 132;
    unsigned mc = raw >= 100 ? 0x6b4d : hi && W->x >= 56 && W->x < 114 ? ACC10 : 65535;
    unsigned pc = raw <= 20 ? 0x6b4d : hi && W->x >= 269 ? ACC10 : 65535;
    text10(c, 64, 89, 43, "-", mc, FONT_MED);
    text10(c, 275, 89, 43, "+", pc, FONT_MED);
    fill(c, (Area){76, 147, 306, 154}, 0x4208, 4);
    int x = 76 + (((100 - raw) * 23) >> 3);
    fill(c, (Area){76, 147, x + 1, 154}, f == 1 ? ACC10 : 0x8410, 4);
}
static __attribute__((noinline)) int tx10(void) { return MEM8(0x20000828) == 3 && !(MEM8(0x200000a5) & 128) && B10 <= 1; }
static __attribute__((noinline)) int shoot_all10(void) { return MEM8(0x1000ff84u) == 165; }
void multi_bcast_guard(unsigned addr, unsigned cmd, unsigned val) {
    if (!shoot_all10())
        it_send(addr, cmd, val);
}
void multi_rf(unsigned force) {
    if (!tx10() || !M10)
        return;
    start10();
    unsigned live = MEM8(0x200009f7);
    if (live && W->auto_mm != live) {
        W->auto_mm = live;
        if (!shoot_all10())
            for (unsigned i = 0; i < 16; i++)
                if ((STATE->managed >> i & 1) && !zoom_choice(i) && !(W->p[i + 1].power & 128))
                    W->dirty |= 1u << i;
    }
    unsigned ch = RF_CH, id = RF_ID, mt = B10;
    if (force || !W->synced || W->channel != ch || W->id != id || W->mount != mt) {
        if (!shoot_all10())
            W->dirty = 65535;
        W->channel = ch;
        W->id = id;
        W->mount = mt;
        W->synced = W->restore = 1;
    }
    for (unsigned i = 0; i < 16; i++) {
        if (!(W->dirty >> i & 1))
            continue;
        unsigned addr = group_addr(i);
        Pulse p = W->p[i + 1];
        unsigned bit = 1u << i;
        int masked = !(p.power & 128) && !included(i + 1);
        if (masked)
            p.power |= 128;
        unsigned z = zoom_choice(i);
        unsigned mm = z ? focal_steps[z].mm : MEM8(0x200009f7);
        uint8_t values[4] = {(uint8_t)(p.power & 128 ? 255 : p.power), p.count, p.hz, (uint8_t)mm};
        if (!tx10() || !M10)
            return;
        it_send(addr, RF_MODE, 2);
        it_wait(500);
        for (int j = 0; j < 4; j++) {
            if (!tx10() || !M10)
                return;
            if (j && (p.power & 128))
                break;
            if (j == 3) {
                if (!(STATE->managed >> i & 1) || !mm)
                    break;
                if (mm < 24)
                    values[3] = 24;
            }
            it_send(addr, j == 3 ? RF_ZOOM : RF_POWER + j, values[j]);
            if (masked) // OFF is the only payload for a masked row.
                Q->masked_off |= bit;
            it_wait(500);
        }
        // An interrupted restore keeps both bits. A deliberate OFF also
        // supersedes a temporary one once the real row has been sent.
        if (!masked)
            Q->masked_off &= ~bit;
        W->dirty &= ~bit;
        if (masked && included(i + 1)) W->dirty |= bit;
    }
}
void multi_restore(void) {
    if (M10)
        return;
    if (!Q->quick)
        W->panel = W->key = W->press = W->focus = 0;
    if (W->restore != 1 || !tx10())
        return;
    W->synced = 0;
    // A periodic restore may precede the OEM return sync. Leave its
    // one-shot marker for full_sync, independent of the UI refresh order.
    if (shoot_all10()) {
        W->restore = 2;
        return;
    }
    W->restore = 0;
    if (W->channel != RF_CH || W->id != RF_ID || W->mount != B10)
        return;
    for (unsigned i = 4; i < 16; i++) {
        unsigned addr = group_addr(i);
        volatile uint8_t *row = gr_mode(i + 1);
        unsigned mode = row[0], power = row[1];
        if (!tx10() || M10)
            return;
        it_send(addr, 0xb1, 1);
        it_wait(200);
        if (!tx10() || M10)
            return;
        it_send(addr, 0xbc, mode == GR_MANUAL && power <= 100 ? power : 255);
        it_wait(200);
    }
}

// The OEM full-sync tail broadcasts B3 even after the per-group sender
// returns. Bypass that tail only for All-Shoot Multi and its return to Gr.
extern void native_full_sync(void);
void full_sync(void) {
    if (MEM8(0x20000828) != 3) return;
    if (shoot_all10() && (M10 || W->restore)) {
        if (M10)
            multi_rf(1);
        else {
            multi_restore();
            W->restore = 0;
        }
    } else {
        if (!M10 && W->restore == 2)
            W->restore = 0;
        native_full_sync();
    }
}
