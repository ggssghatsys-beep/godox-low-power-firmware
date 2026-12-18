#include "native.h"
#define TINT 0xfea0
#define DIM 0x73ae
static __attribute__((noinline)) void invalidate(void *p) {
    if (p)
        NATIVE(void (*)(void *), 0x804e398)(p);
}
static __attribute__((noinline)) void refresh_area(int x1, int y1, int x2, int y2) {
    uint8_t *display = NATIVE(void *(*)(void), 0x8042f54)();
    if (display && PTR(display + 16)) {
        Area a = {x1, y1, x2, y2};
        NATIVE(void (*)(void *, const Area *), IS_R ? 0x804e394 : 0x804e40c)(PTR(display + 16), &a);
    }
}
static __attribute__((noinline)) void refresh(void) {
    uint8_t *display = NATIVE(void *(*)(void), 0x8042f54)();
    if (display) {
        invalidate(PTR(display + 16));
        invalidate(PTR(display + 32));
    }
}
// Wheel reserve bytes 80..84. Radio state starts at 85.
#define DIAL_TIME (*(volatile uint32_t *)0x1000f710)
#define DIAL_TAG MEM8(0x1000f714)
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
#include "digits.h"
static Area zoom_back_bounds(void) { return (Area){177, 1, 223, 28}; }
static __attribute__((noinline)) void draw_u_arrow(void *c, Area a, int unused) {
    a.y1 += (a.y2 - a.y1 - 20) / 2;
    label_font(c, a, "\xee\x9a\x92", 65535, 0x8087910);
}
#define SEL (*(volatile unsigned *)0x1000f70c)
static __attribute__((noinline)) char *decimal(char *t, unsigned n) {
    if (n >= 10)
        t = decimal(t, n / 10);
    *t++ = '0' + n % 10;
    *t = 0;
    return t;
}
#include "wheel.h"
#include "presets.h"
#if IS_R
#include "rslots.h"
#else
#include "slots.h"
extern void native_encoder(void *, void *);
#endif
#define DRAWER MEM8(0x20000db4)
#define GRID PTR(0x20000c88)
#define OUTER PTR(0x20001854)
#define SCENE MEM8(0x20000be3)
#define scroll_y NATIVE(int (*)(void *), 0x804d15c)
#define scroll_to NATIVE(void (*)(void *, int, int), 0x804f844)
static __attribute__((noinline)) int valid(void *o) {
    return o && NATIVE(int (*)(void *), 0x804e4b4)(o);
}
static __attribute__((noinline)) void park_grid(void) {
    void *grid = GRID;
    if (!valid(grid)) return;
    // The grid survives scene changes. Reuse its existing local pad_bottom
    // property and move a reused R Step too, before either opening animation.
    int tx = SCENE == 1;
    int pad = !tx ? 10 : (IS_R && MEM8(0x200000bc) == 6 ? 138 : 74);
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
    if (SCENE != 1 || !DRAWER || STATE->page || (IS_R ? MEM8(0x1000fcda) : !!PTR(0x1000fa78)) || PTR(0x1000ffbc))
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
// Bytes 73..79 are between the wheel and Test7's radio state. No new heap
// allocations.
_Static_assert(offsetof(Wheel, origin_cap) == 72, "Wheel ABI");
#define FIELD MEM8(0x1000f709)
#define ARM MEM8(0x1000f70a)

// Cancel pending RF commands on leaving the lamp page. Keep the OEM
// brightness, group settings and throttle timestamp intact.
#if IS_R
void leave_lamp(unsigned group) {
    // 0x080a8a20 also selects a group (0..16). Only 0xff ends the operation.
    if (group == 0xff)
        *(volatile uint32_t *)0x1000fc20 = 0;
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
static __attribute__((noinline)) int here(void) {
    return M10 && B10 <= 1 && (DRAWER || FIELD) && MEM8(0x20000be3) == 1 && MEM8(0x20000828) == 3 &&
           !STATE->page && !PTR(0x1000fa78) && !PTR(0x1000ffbc) && !MEM8(0x20000bdd) &&
           !MEM8(0x20000bde) && !MEM8(0x20000b86) && !MEM8(0x20000b70) && !MEM8(0x20000ab7);
}
static __attribute__((noinline)) unsigned enabled(void) {
    unsigned m = 0;
    for (int i = 1 - B10; i < 17; i++)
        if (!(W->p[i].power & 128))
            m |= 1u << i;
    return m;
}
static int tile(int x, int y) {
    void *d = PTR(0x20000c88);
    if (!d || x < (IS_R ? 10 : 165) || x > 309)
        return 0;
    uint8_t *o = NATIVE(void *(*)(void *, int), 0x804cbc0)(d, 0);
    if (!o)
        return 0;
    int top = ((Area *)(o + 20))->y1 + 162;
    if (IS_R && x < 155)
        return y >= top + 81 && y <= top + 151 ? 3 : 0;
    return x >= 165 && y >= top && y <= top + 70;
}
#define LINK_ROWS 17
#define E ((LinkEdits *)0x1000f670)
#define MEMBERS SEL
#define EDIT_FIELD FIELD
#define ELIGIBLE enabled()
#define ZOOM_MASK 0x1fffeu
#define HAS_ZOOM(i) (i)
#define THIRDS MEM8(0x20000115)
#define CAP 100
#define BOUND bound
static int ceiling(int p, int h) {
    static const uint8_t steps[] = {1, 2, 3, 4, 5, 7, 9, 10, 11, 14, 19, 59};
    unsigned k = 0;
    while (k < 12 && steps[k] < h)
        k++;
    return MEM8(0x8061ff6 + 13 * (bound(p / 10, 2, 7) - 2) + k);
}
#define LIMIT_N ceiling
#define store_row(i, a) write_row(i, (a).power, (a).count, (a).hz, (a).zoom)
static __attribute__((noinline)) void write_row(int i, int p, int n, int h, int z) {
    Pulse *r = W->p + i;
    if (r->power == p && r->count == n && r->hz == h && (!i || STATE->zoom[i - 1] == z))
        return;
    r->power = p;
    r->count = n;
    r->hz = h;
    if (i) {
        if (STATE->zoom[i - 1] != z) {
            STATE->zoom[i - 1] = z;
            STATE->managed |= 1u << (i - 1);
        }
        W->dirty |= 1u << (i - 1);
    }
}
#define read_row(i)                                                                                \
    ((LinkRow){W->p[i].power, W->p[i].count, W->p[i].hz, (i) ? STATE->zoom[(i) - 1] : 0})
#include "edit.h"
_Static_assert(sizeof(LinkEdits) <= 80, "edit reserve");
void *start_edit(void *p, unsigned n) {
    for (unsigned i = 0; i < 16 + 32 + 80 + 96; i++)
        MEM8(0x1000f520 + i) = 0;
    clear_shadow();
    HIDDEN->gr_top = HIDDEN->fallback = 255;
    HIDDEN->gr_last_focus = HIDDEN->multi_last_sel = 255;
    hidden_flash(0, 0);
    return NATIVE(void *(*)(void *, unsigned),
                  IS_R ? 0x80a8140 : 0x808e008)(p, n - 16 - 320 - 80 - (IS_R ? 96 : 0x348));
}
#if !IS_R
// Fallback for 0x8086d10 LZSS icon decompression when LVGL heap momentarily
// OOMs during rapid TX<->RX drawer switching. 0x2001d380 is the bottom 1280 B
// of the 10 KB main stack (>7 KB below deepest observed SP 0x2001f680);
// 0x8086e02 skips lv_mem_free() for pointers outside 0x10000000..0x1000fd0f.
void *glyph_alloc_fb(unsigned n) {
    void *p = NATIVE(void *(*)(unsigned), 0x804b18c)(n);
    return p ? p : (n <= 1280 ? (void *)0x2001d380u : 0);
}
#endif
extern void it_lv_label_set_text_fmt(unsigned, const char *, ...);
extern void it_lv_obj_set_style_text_color(unsigned, unsigned, unsigned);
extern void it_lv_obj_set_style_text_font(unsigned, unsigned, unsigned);
void it_multi_dec(unsigned lbl, unsigned raw, unsigned denom_lbl) {
    if (raw >= 20 && raw <= 100) {
        unsigned trim = (100 - raw) % 10;
        if (trim) {
            it_lv_obj_set_style_text_font(lbl, 0x806ffd0, 0);
            if (raw > 80)
                it_lv_obj_set_style_text_font(denom_lbl, GRDIGITS, 0);
            it_lv_label_set_text_fmt(lbl, "+0.%d", trim);
            it_lv_obj_set_style_text_color(lbl, 0xffff, 0);
        }
    }
}
#define PICK_ROW(k) (k)
static void route_test(void) {
    if (MEM8(0x1000ff84u) != 165)
        W->dirty = 65535;
    else
        W->dirty |= (SEL >> 1) & 65535u;
}
#include "picker.h"
static __attribute__((noinline)) void sync_edit(void) {
    mirror10();
    refresh();
}
static void open_link(void) {
    start10();
    Q->origin = 0;
    W->press = W->key = W->panel = 0;
    FIELD = 1;
    SEL = 0;
    zero_edits();
    for (int i = 0; i < 17; i++)
        E->base[i] = read_row(i);
    E->cursor = (enabled() >> W->sel & 1) ? W->sel : 18;
    MEM8(0x1000f70b) = 0;
    refresh();
}
static void close_drawer(void) {
    if (valid(OUTER)) scroll_to(OUTER, 172, 0);
    *(volatile uint32_t *)0x20000db4 = 0;
    MEM8(0x20000b1a) = 0;
    park_grid();
}
static __attribute__((noinline)) void open_pick(void) {
    STATE->pressed = STATE->lock = 0;
    W->press = Q->grPress = 0;
    if (M10) {
        open_link();
        return;
    }
    if (DRAWER) {
        close_drawer();
        NATIVE(void (*)(void), IS_R ? 0x803e118 : 0x803e128)();
    }
    Q->root = 0;
    NATIVE(void (*)(unsigned), IS_R ? 0x80a6d6c : 0x80a3aca)(4);
    refresh();
}
static __attribute__((noinline)) void closeLink(void) {
    int to_master = here() && DRAWER;
    SEL = 0;
    route_test();
    if (B10 <= 1) {
        undo_edits();
        if (M10 && MEM8(0x20000be3) == 1)
            sync_edit();
    }
    DIAL_TAG = 0;
    FIELD = ARM = W->press = W->key = 0;
    if (to_master) close_drawer();
    else if (SCENE == 1) park_grid();
    refresh();
}
#define SHADE 0x18c3
#define LIT 0xfd20
#define BACK "\xee\x9a\x92"
static __attribute__((noinline)) void keybox(void *c, int x, int y, int w, int h, const char *t, int on, uint32_t font) {
    Area a = {x, y, x + w - 1, y + h - 1};
    if (on == 1 || on == 2) {
        fill(c, a, on == 1 ? LIT : 0x39e8, 8);
        a.x1++;
        a.x2--;
        a.y1++;
        a.y2--;
    }
    fill(c, a, SHADE, 7);
    a.y1 = y + (h - *(const uint16_t *)(font + 8)) / 2;
    label_font(c, a, t, on < 0 ? 0x94b2 : on == 1 ? LIT : 65535, font);
}
static const char *const fields[] = {"Power", "Count", "Freq", "Zoom"};
static __attribute__((noinline)) void button(void *c, int x, int y, int w, int h, const char *t, int on) {
    keybox(c, x, y, w, h, t, on, 0x806ffd0);
}
static void menu_frame(void *, Area);
// VALUE starts in direct edit. SET switches to navigation without undoing
// edits.
static uint8_t *const nav = (uint8_t *)0x1000f70b;
static const Area actions[] = {{90, 61, 227, 110}, {228, 66, 314, 105}, {5, 66, 88, 105},
                               {10, 8, 153, 39},   {166, 8, 266, 39},   {267, 8, 309, 39}};
static __attribute__((noinline)) void paint(void *c) {
    char buf[12];
    unsigned m = enabled();
    fill(c, (Area){0, 0, 319, 171}, 0, 0);
    if (E->pane == PICK) {
        for (int i = 0; i < 18; i++) {
            int x = 2 + i % 6 * 52, y = 4 + i / 6 * 42;
            char n[2] = {groups11[i], 0};
            int live = (m >> i) & 1, on = SEL >> i & 1;
            if (i == 17)
                button(c, x, y, 50, 40, "ALL", !m ? -1 : SEL == m);
            else
                button(c, x, y, 50, 40, n, !live ? -1 : on);
            if (live)
                fill(c, (Area){x + 41, y + 5, x + 45, y + 9}, on ? LIT : 0xb597, 2);
            if (i == E->cursor)
                fill(c, (Area){x + 12, y + 36, x + 37, y + 37}, 65535, 0);
        }
        int lhi = W->press && !W->moved && W->y >= 134;
        button(c, 8, 134, 217, 33, fields[FIELD - 1], lhi && W->x < 228);
        if ((SEL & m) && (SEL & m) != m)
            fill(c, (Area){18, 147, 25, 154}, LIT, 3);
        keybox(c, 232, 134, 80, 33, BACK, lhi && W->x >= 228, 0x8087910);
        if (E->cursor >= 18)
            menu_frame(c, E->cursor == 18 ? (Area){8, 134, 224, 166} : (Area){232, 134, 311, 166});
        for (int k = 0; k < 5; k++)
            for (int d = -1; d <= 1; d += 2) {
                int x = 156 + (4 - k) * d;
                fill(c, (Area){x, 148 + k, x + 1, 149 + k}, 65535, 0);
            }
    } else if (E->pane == PARAM) {
        for (int i = 0; i < 4; i++)
            button(c, 6 + 158 * (i % 2), 5 + 84 * (i / 2), 150, 78, fields[i], i + 1 == FIELD);
    } else {
        int any = pending(0) || pending(1), scope = E->scope, ok = enabled_field();
        int lhi = W->press && !W->moved;
        for (int j = 0; j < 2; j++) {
            keybox(c, 10 + j * 156, 8, 144, 32, j ? "Select" : "ALL", scope == j ? 1 : 2,
                   0x8078024);
            int pbh = ok && lhi && W->y >= 126 && (j ? W->x >= 160 : W->x < 160);
            keybox(c, 10 + j * 156, 132, 144, 32, j ? "+" : "-", !ok ? -1 : pbh, 0x8078024);
        }
        if ((SEL & m) && (SEL & m) != m)
            fill(c, (Area){174, 20, 181, 27}, LIT, 3);
        for (int k = 0; k < 7; k++)
            fill(c, (Area){283 - k, 21 + k, 283 + k, 21 + k}, 65535, 0);
        fill(c, (Area){5, 66, 88, 105}, SHADE, 7);
        static const uint16_t arrow[16] = {0x0000, 0x0000, 0x07cc, 0x0fec, 0x183c, 0x301c,
                                           0x600c, 0x60fc, 0x60fc, 0x6000, 0x6000, 0x3018,
                                           0x1830, 0x0fe0, 0x07c0, 0x0000};
        for (int y = 0; y < 16; y++)
            for (int x = 0; x < 16; x++)
                if (arrow[y] >> x & 1)
                    fill(c, (Area){31 + 2 * x, 70 + 2 * y, 32 + 2 * x, 71 + 2 * y},
                         any ? 65535 : DIM, 0);
        button(c, 228, 66, 87, 40, "Apply", pending(scope) ? 2 : -1);
        const char *t = ok ? edit_text(buf) : "--";
        int w = 0;
        for (const char *p = t + 1; *p; p++)
            w += *p == '.' ? 13 : 27;
        int x = 160 - (23 + w) / 2;
        fill(c, (Area){x, 83, x + 16, 87}, ok ? 65535 : DIM, 0);
        if (*t == '+')
            fill(c, (Area){x + 6, 77, x + 10, 93}, 65535, 0);
        if (ok)
            label_font(c, (Area){x + 7, 68, x + 38 + w, 104}, t + 1, 65535, 0x807bee4);
        else
            fill(c, (Area){x + 24, 83, x + 40, 87}, DIM, 0);
        if (*nav)
            menu_frame(c, actions[*nav - 1]);
    }
}
static void draw_quick(void *c) {
    fill(c, (Area){0, 0, 319, 171}, 0, 0);
    for (int i = 0; i < 20; i++) {
        int bottom = i >= 18, x = bottom ? (i == 18 ? 2 : 66) : 2 + i % 6 * 52,
            y = bottom ? 132 : 2 + i / 6 * 43;
        int w = bottom ? (i == 18 ? 60 : 246) : 50, h = bottom ? 37 : 41;
        int on = i == ALL_GROUPS ? Q->draft == available() : (Q->draft >> i) & 1;
        char name[2] = {i < 17 ? groups11[i] : 0, 0};
        Area a = {x, y, x + w - 1, y + h - 1};
        if (i == Q->cursor) {
            fill(c, a, 65535, 7);
            a.x1 += 2;
            a.y1 += 2;
            a.x2 -= 2;
            a.y2 -= 2;
        }
        fill(c, a, on ? 0x7b80 : 0x18c3, 5);
        if (i == CANCEL)
            draw_u_arrow(c, a, 0);
        else {
            a.y1 = y + (h - 24) / 2;
            label_font(c, a,
                       i == ACCEPT       ? "OK"
                       : i == ALL_GROUPS ? "ALL"
                                         : name,
                       i < 1 - B10 ? DIM : 65535, 0x806ffd0);
        }
    }
}
// Wheel reserve, outside the radio bytes and touch latch.
#define EXTRA MEM8(0x1000f71e)
#define MENU_KEY MEM8(0x1000f71d)
static void *drawer_focus(void);
static __attribute__((noinline)) uint8_t *menu_child(int i) {
    static const uint8_t order[] = {0, 6, 2, 7, 4, 1, 5, 3, 8, 9};
    void *grid = PTR(0x20000c88);
    return grid ? NATIVE(void *(*)(void *, int), 0x804cbc0)(grid, order[i]) : 0;
}
static int extra_card(int i) { return i == 5 || (IS_R && i == 6); }
// Same 56-byte draw descriptor as fill_opa. The native card uses radius 8,
// a two-pixel border and all four sides. Keep background opacity zero.
static __attribute__((noinline)) void menu_frame(void *c, Area a) {
    union {
        uint32_t align;
        uint16_t words[28];
        uint8_t bytes[56];
    } style;
    NATIVE(void (*)(void *, unsigned), 0x804b618)(&style, sizeof style);
    style.words[0] = 8;
    style.words[15] = 65535;
    style.words[16] = 2;
    style.bytes[34] = 255;
    style.bytes[35] = 0x1e;
    void (*draw)(void *, void *, const Area *) =
        *(void (**)(void *, void *, const Area *))((uint8_t *)c + 16);
    if (draw)
        draw(c, &style, &a);
}
static void native_highlight(void *f) {
    NATIVE(void (*)(void *, unsigned), IS_R ? 0x804b78e : 0x804b806)(f, 6);
}
static void release_extra(void) {
    if (!EXTRA)
        return;
    EXTRA = MENU_KEY = 0;
    uint8_t *f = drawer_focus();
    if (f && PTR(f + 4) == PTR(0x20000c88)) {
        native_highlight(f);
        invalidate(PTR(0x20000c88));
    }
}
static __attribute__((noinline)) int power_header(void) {
    return !STATE->page && !Q->quick && !FIELD && (!M10 || !W->panel) && master_ready();
}
// The native Multi formatter leaves the last number on screen for 0xff.
// Use the actual local/RX power slot and keep the two remembered values separate.
static __attribute__((noinline)) int local_multi_ready(void) {
    unsigned role = MEM8(0x20000be3);
    return M10 && !STATE->page && !DRAWER && !PTR(0x1000fa78) && !PTR(0x1000ffbc) &&
           !MEM8(0x20000bde) && !MEM8(0x20000bdd) &&
           ((role == 0 && MEM8(0x20000828) == 0) || (role == 2 && MEM8(0x20000828) == 4));
}
static uint8_t *local_pulse(void) {
    if (!local_multi_ready() || MEM8(0x20000b1a))
        return 0;
    unsigned role = MEM8(0x20000be3);
    unsigned slot = role ? MEM8(0x20000b18) : 0;
    return slot <= 16 ? (uint8_t *)(0x1000ff34 + slot) : 0;
}
void multi_test_fire(void) {
    unsigned s = MEM8(0x200000c8);
    if (!MEM8(0x20000b3c + s) || MEM8(0x1000ff34 + s) == 0xff)
        return;
    NATIVE(void (*)(void), IS_R ? 0x8020f84 : 0x8020ef4)();
}
#define GR_SET_TICKS MEM8(0x1000f71a)
#define GR_TAP_TIME  MEM8(0x1000f71b)
#define GR_LAST_ROW  MEM8(0x1000f71c)
#define GR_TAP_ARMED MEM8(0x1000f71f)
static __attribute__((noinline)) int gr_mode_ready(void) {
    unsigned role = MEM8(0x20000be3);
    return !M10 && !STATE->page && !DRAWER && !PTR(0x1000fa78) && !PTR(0x1000ffbc) &&
           !MEM8(0x20000bde) && !MEM8(0x20000bdd) &&
           ((role == 0 && B10) || (role == 1 && gr_live()) || (role == 2 && MEM8(0x20000828) <= 2));
}
static __attribute__((noinline)) unsigned gr_row_at(int y) {
    void *root = PTR(0x200019e8);
    if (!root)
        return 255;
    uint8_t *attr = *(uint8_t **)((uint8_t *)root + 8);
    if (!attr || *(unsigned *)(attr + 4) != 16 + B10)
        return 255;
    void **rows = *(void ***)attr;
    unsigned n = 16 + B10;
    for (unsigned i = 0; i < n; i++) {
        uint8_t *row = rows[i];
        if (!row)
            continue;
        Area *a = (Area *)(row + 20);
        if (y >= a->y1 && y <= a->y2)
            return i + 1 - B10;
    }
    return 255;
}
static __attribute__((noinline)) unsigned gr_focused_group(void) {
    unsigned role = MEM8(0x20000be3);
    if (role == 0)
        return 0;
    if (role == 2)
        return MEM8(0x20000b18);
    void *root = PTR(0x200019e8);
    void *foc = drawer_focus();
    if (root && foc) {
        uint8_t *attr = *(uint8_t **)((uint8_t *)root + 8);
        if (attr && *(unsigned *)(attr + 4) == 16 + B10) {
            void **rows = *(void ***)attr;
            for (unsigned i = 0; i < 16 + B10; i++)
                if (rows[i] == foc)
                    return i + 1 - B10;
        }
    }
    return MEM8(0x20000b18);
}
static __attribute__((noinline)) void cycle_gr_mode(unsigned g) {
    // 0 = TTL, 1 = M, 2 = OFF -> strict 3-state cycle: OFF -> TTL -> M -> OFF
    if (g > 16 || (g == 0 && !B10))
        return;
    if (Q->hidden >> g & 1) return;
    unsigned cur = *gr_mode(g);
    set_mode(g, cur == 2 ? 0 : cur == 0 ? 1 : 2);
    NATIVE(void (*)(void), 0x8059290)();
    refresh();
}
void multi_set_next(void) {
    unsigned cur = MEM8(0x20000b1a);
    MEM8(0x20000b1a) = cur == 0 ? 4 : cur == 4 ? 3 : 0;
}
static __attribute__((noinline)) void toggle_local_off(void) {
    unsigned role = MEM8(0x20000be3);
    unsigned slot = role ? MEM8(0x20000b18) : 0;
    if (slot > 16)
        return;
    uint8_t *cell = (uint8_t *)(0x1000ff34 + slot);
    uint8_t *saved = &Q->saved[role == 2];
    if (*cell == 255)
        *cell = bound(*saved, 20, active_cap());
    else {
        *saved = *cell;
        *cell = 255;
    }
    NATIVE(void (*)(void), 0x8059290)();
    refresh();
}
static __attribute__((noinline)) void master_position(void) {
    if (!master_ready()) {
        Q->root = 0;
        return;
    }
    Hidden *h = HIDDEN;
    if (h->cold) start10();
    if (M10) {
        Q->root = 0;
        if (W->ready && !W->panel && !Q->quick &&
            (h->multi_last_sel >= 17 || !(Q->hidden >> h->multi_last_sel & 1)))
            h->multi_last_sel = W->sel;
    } else if (!gr_live()) Q->root = 0;
    else if (Q->root != PTR(0x200019e8)) gr_layout(0);
    else if (Q->root && !Q->quick && !STATE->page) {
        unsigned g = gr_focused_group(), top = gr_row_at(65);
        if (top >= 17) return;
        if (g != top && g != gr_row_at(136)) g = top;
        if (h->gr_last_focus < 17 && (Q->hidden >> h->gr_last_focus & 1) && g == h->fallback)
            return;
        h->gr_last_focus = g;
        h->gr_top = top;
    }
}
int liveDraw(void *o, unsigned event, void *c) {
    if (o == PTR(0x200019e8) || Q->root != PTR(0x200019e8) || HIDDEN->cold) master_position();
    int rc = NATIVE(int (*)(void *, unsigned, void *), IS_R ? 0x8097d14 : 0x808c826)(o, event, c);
    if (rc != 1 || !c)
        return rc;
    uint8_t *display = NATIVE(void *(*)(void), 0x8042f54)();
    if (!display)
        return rc;
    // Screen post-draw precedes the native drawer, including partial scroll frames.
    if (o == PTR(display + 16) && M10 && !STATE->page && B10 <= 1 &&
        MEM8(0x20000be3) == 1 && MEM8(0x20000828) == 3) {
        if (W->panel == 2)
            zoom_list(c, M10);
        else
            wheel_draw(c);
    }
    if (o == PTR(display + 16) && power_header()) {
        fill(c, (Area){132, 2, 180, 26}, 0x18c3, 8);
        label_font(c, (Area){132, 3, 180, 26}, "Step", 65535, 0x806ffd0);
    }
    if (o == PTR(display + 16)) {
        uint8_t *p = local_pulse();
        if (p && *p == 255) {
            fill(c, (Area){0, 78, 319, 171}, 0, 0);
            label_font(c, (Area){0, 97, 319, 144}, "OFF", 65535, 0x807bee4);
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
                    label_font(c, box, i == 5 ? "Link" : "Preset", 65535, 0x806ffd0);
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
                label_font(c, box, i == 9 ? "Pick" : "Step", 65535, i == 9 ? 0x806ffd0 : 0x8078024);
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
                       0x806ffd0);
        if (FIELD && here())
            paint(c);
        else if (Q->quick && master_ready())
            draw_quick(c);
        else if (STATE->page == 1 && gr_live() && visible_mask())
            zoom_list(c, M10);
        else if (gr_live() && !visible_mask()) {
            fill(c, (Area){0, 29, 319, 171}, 0, 0);
            text10(c, 0, 83, 319, "OFF", 0x94b2, 0x806ffd0);
        }
    }
    return rc;
}
static void item(int x, int y) {
    *nav = 0;
    if (E->pane == PICK) {
        if (y >= 130) {
            if (x < 228)
                E->pane = VALUE;
            else {
                closeLink();
                return;
            }
        } else {
            unsigned i = bound((y - 3) / 42, 0, 2) * 6 + bound((x - 1) / 52, 0, 5);
            if (pick_bits(i, enabled()) & enabled()) {
                E->cursor = i;
                pick_light(i);
            }
        }
    } else if (E->pane == PARAM) {
        FIELD = 1 + (x >= 160) + 2 * (y >= 86);
        E->pane = VALUE;
    } else if (y < 54) {
        if (x >= 267)
            E->pane = PICK;
        else
            E->scope = x >= 160;
    } else if (y >= 126)
        offset_edit(x < 160 ? -1 : 1);
    else if (x < 90)
        undo_edits();
    else if (x >= 228)
        commit_scope();
    else
        E->pane = PARAM;
    sync_edit();
}
static void dial_link(int d, int click) {
    if (E->pane == VALUE) {
        if (!*nav) {
            if (click)
                *nav = 1;
            else
                offset_edit(dial_delta(d, FIELD, 1));
        } else if (click) {
            Area a = actions[*nav - 1];
            item(a.x1, a.y1);
            return;
        } else {
            do {
                *nav = 1 + (*nav + (d < 0 ? 4 : 6)) % 6;
            } while ((*nav == 2 && !pending(E->scope)) ||
                     (*nav == 3 && !pending(0) && !pending(1)));
        }
    } else if (E->pane == PARAM) {
        if (click)
            E->pane = VALUE;
        else
            FIELD = 1 + (FIELD - 1 + (d < 0 ? 3 : 1)) % 4;
    } else if (click) {
        int i = E->cursor;
        if (i < 18)
            pick_light(i);
        else if (i == 18)
            E->pane = VALUE;
        else {
            closeLink();
            return;
        }
    } else if (d) {
        int i = E->cursor;
        unsigned m = enabled(), valid = m | (!!m << 17) | (3u << 18);
        do
            i = (i + (d < 0 ? 19 : 1)) % 20;
        while (!(valid >> i & 1));
        E->cursor = i;
    }
    sync_edit();
}
static void open_step(void) {
    NATIVE(void (*)(unsigned), IS_R ? 0x8099780 : 0x80a3aca)(2);
    refresh();
}
static int bottom_hit(int x, int y) {
    Area a;
    if (!bottom_bounds(&a)) return 0;
    if (x >= a.x1 && x <= a.x2 && y >= a.y1 && y <= a.y2) return 10;
    a = pick_bounds(a);
    return x >= a.x1 && x <= a.x2 && y >= a.y1 && y <= a.y2 ? 9 : 0;
}
#if IS_R
#define ML_PAGE    MEM8(0x20000be7)
#define ML_LEVEL   MEM8(0x20000aeb)
#define ML_UI      0x20001ef4u
#define ML_BAR_SET 0x8041960u
#define ML_LBL_FMT 0x804ab92u
#else
#define ML_PAGE    MEM8(0x20000be3)
#define ML_LEVEL   MEM8(0x20000ae9)
#define ML_UI      0x20001eb0u
#define ML_BAR_SET 0x80419d8u
#define ML_LBL_FMT 0x804ac0au
#endif
static __attribute__((noinline)) void ml_set_level(int v) {
    v = bound(v, 0, 9);
    ML_LEVEL = (uint8_t)v;
    void *bar = PTR(ML_UI + 0x24);
    void *lbl = PTR(ML_UI + 0x30);
    if (bar)
        NATIVE(void (*)(void *, int, int), ML_BAR_SET)(bar, v + 1, 1);
    if (lbl)
        NATIVE(void (*)(void *, const char *, int), ML_LBL_FMT)(lbl, "%d", v + 1);
}
void liveTouch(void *data) {
    uint8_t *level = (uint8_t *)data + 14;
    int x = bound(((int16_t *)data)[0], 0, 319), y = bound(((int16_t *)data)[1], 0, 171),
        down = !!*level;
    // LVGL repeats the last release while idle, including after closing
    // Modeling. Consume each Gr press once, even if coordinates repeat.
    int armed = GR_TAP_ARMED;
    GR_TAP_ARMED = 0;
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
            NATIVE(void (*)(int), IS_R ? 0x80a4480 : 0x80a9f58)(0);
            if (DRAWER) close_drawer();
            Q->root = 0;
            master_position();
            HIDDEN->latch = down;
            *level = 0;
            return;
        }
    }
    if (ML_PAGE == 11) {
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
                        ml_set_level((int)ML_LEVEL + step);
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
                toggle_local_off();
            Q->reservedTap = 0;
        }
    }
    }
    if (gr_mode_ready() && !Q->quick && !FIELD) {
        unsigned role = MEM8(0x20000be3);
        if (role == 0 && B10 && x >= 68 && x < 252 && y >= 50 && y < 145) {
            if (down && !STATE->pressed && !GR_LAST_ROW) {
                GR_LAST_ROW = 250;
                Q->gx = x; Q->gy = y;
            } else if (GR_LAST_ROW == 250) {
                if (magnitude(x - Q->gx) > 10 || magnitude(y - Q->gy) > 10)
                    GR_LAST_ROW = 251;
                if (!down) {
                    if (GR_LAST_ROW == 250)
                        cycle_gr_mode(0);
                    GR_LAST_ROW = 0;
                }
            }
        } else if (role == 1 && x >= 48 && y >= 30 && y < 160) {
            if (down && !Q->grPress && (armed || !STATE->pressed)) {
                if (!armed) {
                    Q->gx = x;
                    Q->gy = y;
                }
                GR_TAP_ARMED = 1;
            }
            if (!down && armed && !Q->grPress && magnitude(x - Q->gx) <= 10 && magnitude(y - Q->gy) <= 10) {
                unsigned g = gr_row_at(y);
                uint8_t now16 = (uint8_t)(lv_tick_get() >> 4);
                if (g <= 16 && GR_TAP_TIME && GR_LAST_ROW == g && (uint8_t)(now16 - GR_TAP_TIME) <= 32) {
                    GR_TAP_TIME = 0;
                    GR_LAST_ROW = 255;
                    cycle_gr_mode(g);
                } else if (g <= 16) {
                    GR_TAP_TIME = now16 ? now16 : 1;
                    GR_LAST_ROW = g;
                }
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
        else if (*held && (!down || *held != bottom_hit(x, y))) {
            int action = *held;
            *held = 0;
            if (!down && action == bottom_hit(x, y)) {
                STATE->pressed = STATE->lock = ARM = 0;
                if (action == 9) open_pick(); else open_step();
                *level = 0;
                return;
            }
        }
    } else HIDDEN->held_card = 0;
    if (!here()) {
        if (FIELD)
            closeLink();
        ARM = 0;
    } else if (FIELD) {
        if (down && !W->press) {
            W->press = 1;
            W->x = x;
            W->y = y;
            W->moved = 0;
            Q->sample = lv_tick_get();
            if ((E->pane == PICK && y >= 134) || (E->pane == VALUE && y >= 126))
                refresh();
        } else if (W->press) {
            int dx = x - W->x, dy = y - W->y;
            if (W->x >= 280 && edge_ok(-dx, dy)) {
                closeLink();
                HIDDEN->latch = down;
                *level = 0;
                return;
            }
            if (W->moved != 2 && magnitude(dy) >= 32 && magnitude(dy) > magnitude(dx))
                W->moved = 3;
            if (down) {
                if (W->moved != 3 && E->pane == VALUE && W->y >= 54 && W->y < 126 && W->x >= 90 &&
                    W->x < 228 && magnitude(dx) >= 16) {
                    *nav = 0;
                    offset_edit(bound(dx / 16, -5, 5));
                    W->x = x;
                    W->moved = 2;
                    sync_edit();
                } else if (!W->moved && (magnitude(dx) > 14 || magnitude(dy) > 14))
                    W->moved = 1;
            } else {
                W->press = 0;
                if (W->moved == 3) {
                    *nav = 0;
                    if (E->pane == PICK && dy <= -32)
                        E->pane = VALUE;
                    else if (E->pane == VALUE && dy >= 32)
                        E->pane = PICK;
                    refresh();
                } else if (!W->moved && magnitude(dx) < 15 && magnitude(dy) < 15)
                    item(W->x, W->y);
                else if ((E->pane == PICK && W->y >= 134) || (E->pane == VALUE && W->y >= 126))
                    refresh();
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
#if IS_R
        if (open == 3) {
            NATIVE(void (*)(unsigned), 0x80a6d6c)(5);
            *level = 0;
            return;
        }
#endif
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
    NATIVE(void (*)(void *), IS_R ? 0x808abd8 : 0x8091000)(data);
    master_position();
    if (step && STATE->pressed) {
        STATE->lock = 2;
        *level = 0;
    }
}
// Gr uses one native object for the last two positions. Multi on R registers
// Step before the preceding row. Navigate by screen order, never by heap order.
static __attribute__((noinline)) void *drawer_focus(void) {
    void *g = PTR(0x20001058);
    return g ? NATIVE(void *(*)(void *), 0x804854c)(g) : 0;
}
static void drawer_move(void) {
    volatile int *delta = (volatile int *)0x20000094;
    unsigned scene = MEM8(0x20000be3);
    if (!*delta || !DRAWER || STATE->page || scene > 2 ||
        (IS_R ? MEM8(0x1000fcda) : !!PTR(0x1000fa78)) || PTR(0x1000ffbc) ||
        MEM8(0x20000bde))
        return;
    void *grid = PTR(0x20000c88), *f = drawer_focus();
    if (!grid || !f || PTR((uint8_t *)f + 4) != grid)
        return;

    int i = 0, d = *delta > 0 ? 1 : -1;
    while (i < 10 && menu_child(i) != f)
        i++;
    if (i == 10)
        return;
    if (EXTRA) i = EXTRA;
    unsigned brand = MEM8(0x200000bc);
    int count = scene == 1 ? 11 : 10;
    invalidate(grid);
    *delta = 0;
    for (int n = 0; n < count; ++n) {
        i = (i + d + count) % count;
        if (scene == 1 && i >= 9) {
            EXTRA = i;
            NATIVE(void (*)(void *, unsigned), IS_R ? 0x804c0c0 : 0x804c138)(f, 6);
            scroll_to(grid, 290, 0);
            return;
        }
        if (i == 8 && (scene != 1 || M10 || brand == 6 || brand < 1 || brand > 7)) continue;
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
            NATIVE(void (*)(void *, unsigned), IS_R ? 0x804c0c0 : 0x804c138)(f, 6);
        } else {
            EXTRA = 0;
            NATIVE(void (*)(void *), 0x804842c)(target);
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
    if (ML_PAGE == 11) {
        volatile int *delta = (volatile int *)0x20000094;
        int v = *delta;
        if (v) {
            ml_set_level((int)ML_LEVEL + bound(v, -3, 3));
            *delta = 0;
            ((int16_t *)data)[6] = 0;
            uint8_t *k = (uint8_t *)data + 14;
            if (!*k)
                return;
        }
    }
    if (M10 || !master_ready())
        Q->root = 0;
    if (FIELD && !here())
        closeLink();
    if (W->key || !M10 || (!FIELD && DRAWER))
        DIAL_TAG = 0;
    if (!here() && !(DRAWER && SCENE == 1 && EXTRA >= 9 && STATE->page <= 2)) {
        release_extra();
        MENU_KEY = 0;
    }
    if (FIELD || wheel_live() || (gr_live() && !visible_mask()) || (Q->quick && master_ready())) {
        int v = *(volatile int *)0x20000094;
        *(volatile int *)0x20000094 = 0;
#if IS_R
        NATIVE(void (*)(void *, void *), 0x80979d8)(d, data);
#else
        native_encoder(d, data);
#endif
        ((int16_t *)data)[6] = 0;
        uint8_t *k = (uint8_t *)data + 14;
        if (*k)
            DIAL_TAG = 0;
        if (FIELD || Q->quick) {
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
    W->panel = W->focus = W->key = 0;
    if (Q->hidden) {
        if (*(const volatile uint32_t *)HIDE_BASE == 0xFFFFFFFFu)
            hidden_flash(1, Q->hidden);
        if (gr_live())
            gr_layout(0);
    }
    drawer_move();
    int lm = local_multi_ready();
    if (lm) {
        // Intercept the native 0->255<-3/4 Multi prompt loop (never show 255):
        // cycle 0 (power) -> 4 (count) -> 3 (hz) -> 0 (power).
        unsigned cur = MEM8(0x20000b1a);
        if (cur == 255) {
            unsigned prev = DIAL_TAG;
            cur = prev == 0 ? 4 : prev == 4 ? 3 : 0;
            MEM8(0x20000b1a) = cur;
            refresh();
        }
        DIAL_TAG = cur;
    }
    if (gr_mode_ready() && !Q->quick && !FIELD) {
        uint8_t *key = (uint8_t *)data + 14;
        if (*key) {
            if (GR_SET_TICKS < 254) {
                GR_SET_TICKS++;
                if (GR_SET_TICKS == 15) {
                    GR_SET_TICKS = 255;
                    cycle_gr_mode(gr_focused_group());
                    *key = 0;
                }
            } else {
                *key = 0;
            }
        } else if (GR_SET_TICKS == 255) {
            GR_SET_TICKS = 0;
            *key = 0;
        } else {
            GR_SET_TICKS = 0;
        }
    } else {
        GR_SET_TICKS = 0;
    }
    NATIVE(void (*)(void *, void *), IS_R ? 0x809f868 : 0x809647e)(d, data);
    if (lm) {
        unsigned cur = MEM8(0x20000b1a);
        if (cur == 255) {
            unsigned prev = DIAL_TAG;
            cur = prev == 0 ? 4 : prev == 4 ? 3 : 0;
            MEM8(0x20000b1a) = cur;
            refresh();
        }
        DIAL_TAG = cur;
    }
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
#if IS_R
            else NATIVE(void (*)(unsigned), 0x80a6d6c)(5);
#endif
        }
    } else
        MENU_KEY = 0;
}
const uint8_t *large_glyph(const void *font, unsigned cp) {
    typedef const uint8_t *(*Reader)(const void *, unsigned);
    const uint8_t *p = NATIVE(Reader, IS_R ? 0x8047920 : 0x8047998)(font, cp);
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
    unsigned step = MEM8(0x20000115) ? 3 : 1;
    int v = NATIVE(int (*)(unsigned, unsigned, unsigned, unsigned),
                   IS_R ? 0x802e4e4 : 0x802e504)(down, p, step, 0x20000942);
    return bound(v, 20, cap);
}
unsigned pulse_slide(uint8_t *p, int last, int pos) {
    int cap = active_cap(), v = *p == 255 ? cap : *p;
    int next = bound(v + (last - pos) * 3 / 2, 20, cap);
    if (MEM8(0x20000115)) {
        int delta = last - pos;
        next = third_to_deci(
            bound((v * 3 + 5) / 10 + (delta + (delta > 0 ? 1 : -1)) / 2, 6, cap * 3 / 10));
    }
    *p = next;
    return 100 - next;
}
