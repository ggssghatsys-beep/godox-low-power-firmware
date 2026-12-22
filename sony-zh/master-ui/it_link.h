/* iT32 / iT32R Link overlay, Pick/Param/Value painter, and quick-hide grid. */
static __attribute__((noinline)) int overlay(void) { return FIELD || SELECT_ONLY; }
static __attribute__((noinline)) int here(void) {
    return M10 && (DRAWER || overlay()) && !STATE->page && tx_ready();
}
static __attribute__((noinline)) unsigned enabled(void) {
    unsigned m = 0;
    for (int i = 1 - B10; i < 17; i++)
        if (!(W->p[i].power & 128))
            m |= 1u << i;
    return m;
}
static uint8_t *menu_child(int i);
static int inside(int x, int y, Area a);
static int tile(int x, int y) {
    for (int i = 5; i <= 5 + IS_R; i++) {
        uint8_t *card = menu_child(i);
        if (card && !(MEM8(card + 28) & 1) && inside(x, y, *(Area *)(card + 20)))
            return i == 5 ? 1 : 3;
    }
    return 0;
}
#define LINK_ROWS 17
#define EDIT_BASE 0x1000f670
#define E ((LinkEdits *)EDIT_BASE)
#define MEMBERS SEL
#define EDIT_FIELD FIELD
#define ELIGIBLE enabled()
#define ZOOM_MASK 0x1fffeu
#define HAS_ZOOM(i) (i)
#define CAP 100
#define BOUND bound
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
#define LINK_WORD_PENDING
#include "edit.h"
_Static_assert(HIDDEN_BASE + sizeof(Hidden) == QUICK_BASE &&
               QUICK_BASE + sizeof(Quick) <= EDIT_BASE &&
               EDIT_BASE + sizeof(LinkEdits) <= WHEEL_BASE, "CCM state split");
void *start_edit(void *p, unsigned n) {
    for (unsigned i = 0; i < WHEEL_BASE + sizeof(Wheel) - HIDDEN_BASE; i++)
        MEM8(HIDDEN_BASE + i) = 0;
    clear_shadow();
    HIDDEN->gr_top = HIDDEN->fallback = 255;
    HIDDEN->gr_last_focus = HIDDEN->multi_last_sel = 255;
    hidden_flash(0, 0);
    return NATIVE(void *(*)(void *, unsigned),
                  0x808e008)(p, n - 16 - 320 - 80 - (IS_R ? 96 : 0x348));
}
#if !IS_R
// Native 0x8086d10 accepts NULL. Borrow only on the main stack, leaving
// at least 2 KiB for nested calls/IRQs above the entire scratch region.
enum { STACK_TOP = 0x2001fb80, GLYPH_BASE = 0x2001d380, GLYPH_BYTES = 1280,
       GLYPH_MIN_SP = GLYPH_BASE + GLYPH_BYTES + 2048 };
_Static_assert(STACK_TOP - GLYPH_BASE == 10240 && GLYPH_MIN_SP < STACK_TOP, "MSP reserve");
void *glyph_alloc_fb(unsigned n) {
    void *p = NATIVE(void *(*)(unsigned), 0x804b18c)(n);
    if (p || !n || n > GLYPH_BYTES) return p;
    uintptr_t sp, msp, exception;
    __asm volatile("mov %0, sp\n mrs %1, msp\n mrs %2, ipsr" : "=r"(sp), "=r"(msp), "=r"(exception));
    return !exception && sp == msp && sp >= GLYPH_MIN_SP && sp <= STACK_TOP &&
           *(const volatile uint32_t *)0x800c000 == STACK_TOP ? (void *)GLYPH_BASE : 0;
}
// Normal draw cleanup checks the heap range. The decode error path does not.
void glyph_decode_free(void *p) {
    if (p != (void *)GLYPH_BASE) NATIVE(void (*)(void *), 0x804b33c)(p);
}
#endif
extern void it_lv_label_set_text_fmt(unsigned, const char *, ...);
extern void it_lv_obj_set_style_text_color(unsigned, unsigned, unsigned);
extern void it_lv_obj_set_style_text_font(unsigned, unsigned, unsigned);
void it_multi_dec(unsigned lbl, unsigned raw, unsigned denom_lbl) {
    if (raw >= 20 && raw <= 100) {
        unsigned trim = (100 - raw) % 10;
        if (trim) {
            it_lv_obj_set_style_text_font(lbl, FONT_UI, 0);
            // Only the wide fractional labels need the wheel’s 33 px ROM face.
            // LVGL draws the local and RX numerator and slash separately.
            if (raw > 80)
                it_lv_obj_set_style_text_font(denom_lbl, GRDIGITS, 0);
            it_lv_label_set_text_fmt(lbl, "+0.%d", trim);
            it_lv_obj_set_style_text_color(lbl, 0xffff, 0);
        }
    }
}
#define PICK_ROW(k) (k)
static void route_test(unsigned old) {
    unsigned mask = SEL;
    if (!shoot_all10()) {
        W->dirty = 65535;
        return;
    }
    // Zero means all enabled rows. Only explicit choices acquire receivers.
    W->pick_owned |= mask >> 1;
    unsigned changed = (old ? old : ~0u) ^ (mask ? mask : ~0u);
    W->dirty |= W->pick_owned & ((mask | changed) >> 1);
    // ALL edits and a previous session can mask rows outside pick_owned.
    W->dirty |= Q->masked_off & (mask ? mask >> 1 : ~0u);
}
#include "picker.h"
static __attribute__((noinline)) void sync_edit(void) {
    mirror10();
    refresh();
}
static void close_drawer(void);
static __attribute__((noinline)) void open_overlay(int link) {
    start10();
    Q->origin = 0;
    W->press = W->key = W->panel = 0;
    W->moved = 0;
    if (W->saved_focus) W->focus = W->saved_focus;
    FIELD = link;
    ARM = link ? 0 : 4;
    W->pick_owned = SEL = 0;
    zero_edits();
    if (link)
        for (int i = 0; i < 17; i++) E->base[i] = read_row(i);
    unsigned choices = enabled();
    E->cursor = link ? ((choices >> W->sel & 1) ? W->sel : 18) : first_group(choices | (1u << 17));
    W->nav = 0;
    refresh();
}
static void open_link(void) { open_overlay(1); }
static void close_drawer(void) {
    if (valid(OUTER)) scroll_to(OUTER, 172, 0);
    *(volatile uint32_t *)0x20000db4 = 0;
    LOCAL_FIELD = 0;
    park_grid();
}
static __attribute__((noinline)) void open_pick(void) {
    STATE->pressed = STATE->lock = 0;
    W->press = Q->grPress = 0;
    if (DRAWER) {
        close_drawer();
        NATIVE(void (*)(void), 0x803e128)();
    }
    if (M10) {
        open_overlay(0);
        return;
    }
    Q->root = 0;
    open_native_page(4);
    refresh();
}
static __attribute__((noinline)) void closeLink(void) {
    int to_master = SCENE == 1 && DRAWER;
    if (valid(OUTER)) it_clear_flag(OUTER, 1);
    HIDDEN->latch = W->press;
    unsigned old = SEL;
    SEL = 0;
    route_test(old);
    W->pick_owned = 0;
    if (B10 <= 1) {
        undo_edits();
        if (M10 && SCENE == 1)
            sync_edit();
    }
    DIAL_TAG = 0;
    E->pane = W->nav = EXTRA = MENU_KEY = 0;
    FIELD = ARM = W->press = W->key = W->moved = 0;
    STATE->pressed = STATE->lock = 0;
    if (to_master) {
        close_drawer();
        NATIVE(void (*)(void), 0x803e128)();
    }
    else if (SCENE == 1) park_grid();
    refresh();
}
int multi_menu(void) {
    if (!overlay()) return NATIVE(int (*)(void), 0x808c964)();
    closeLink();
    return 1;
}
static __attribute__((noinline)) void keybox_a(void *c, const Area *box, const char *t, int on, uint32_t font) {
    Area a = *box;
    int y = a.y1, h = a.y2 - a.y1 + 1;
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
static __attribute__((noinline)) void keybox(void *c, int x, int y, int w, int h, const char *t, int on, uint32_t font) {
    Area a = {x, y, x + w - 1, y + h - 1};
    keybox_a(c, &a, t, on, font);
}
static const char *const fields[] = {"Power", "Count", "Freq", "Zoom"};
static __attribute__((noinline)) void button(void *c, int x, int y, int w, int h, const char *t, int on) {
    keybox(c, x, y, w, h, t, on, FONT_UI);
}
static void menu_frame(void *, Area);
// VALUE starts in direct edit. SET switches to navigation without undoing
// edits.
static uint8_t *const nav = &W->nav;
// Match Gr link_btn_bounds / link_visual_bounds. Keep Multi's parameter
// selector on the central offset, and its ALL toggle on the lower right.
static const Area actions[] = {{73, 77, 220, 128}, {222, 91, 317, 114}, {10, 4, 57, 31},
                               {10, 42, 153, 73}, {166, 42, 309, 73}, {64, 4, 255, 31},
                               {262, 4, 309, 31}, {8, 134, 224, 166}, {232, 134, 311, 166}};
extern void draw_link_reset_button(void *c, Area box, int available);
static __attribute__((noinline)) void paint(void *c, int pane, unsigned m) {
    char buf[12];
    fill(c, (Area){0, 0, 319, 171}, 0, 0);
    if (pane == PICK) {
        for (int i = 0; i < 18; i++) {
            int x = cell_x(i), y = cell_y(i, PICK_TOP, PICK_STEP);
            char n[2] = {groups11[i], 0};
            int live = (m >> i) & 1, on = SEL >> i & 1;
            if (i == 17)
                keybox(c, x, y, CELL_W, PICK_STEP - 2, BACK, 0, FONT_ICON);
            else
                button(c, x, y, CELL_W, PICK_STEP - 2, n, !live ? -1 : on);
            if (live)
                fill(c, (Area){x + 41, y + 5, x + 45, y + 9}, on ? LIT : FIELD ? 0xb597 : 65535, 2);
            if (i == E->cursor) {
                if (FIELD) fill(c, (Area){x + 12, y + 36, x + 37, y + 37}, 65535, 0);
                else menu_frame(c, (Area){x, y, x + 49, y + 39});
            }
        }
        if (!FIELD) {
            fill(c, (Area){306, 4, 314, 12}, LIT, 4);
            return;
        }
        int lhi = W->press && !W->moved && W->y >= 134;
        keybox_a(c, &actions[7], fields[FIELD - 1], lhi && W->x < 228, FONT_UI);
        if ((SEL & m) && (SEL & m) != m)
            fill(c, (Area){18, 147, 25, 154}, LIT, 3);
        keybox_a(c, &actions[8], "ALL", !m ? -1 : SEL == m, FONT_UI);
        if (E->cursor >= 18)
            menu_frame(c, actions[E->cursor - 11]);
        for (int k = 0; k < 5; k++)
            for (int d = -1; d <= 1; d += 2) {
                int x = 156 + (4 - k) * d;
                fill(c, (Area){x, 148 + k, x + 1, 149 + k}, 65535, 0);
            }
    } else if (pane == PARAM) {
        for (int i = 0; i < 4; i++)
            button(c, 6 + 158 * (i % 2), 5 + 84 * (i / 2), 150, 78, fields[i], i + 1 == FIELD);
    } else {
        int any = pending(0) || pending(1), scope = E->scope, ok = enabled_field_mask(m);
        int lhi = W->press && !W->moved;
        for (int j = 0; j < 2; j++) {
            keybox_a(c, &actions[3 + j], j ? "Select" : "ALL", scope == j ? 1 : 2, FONT_MED);
            int pbh = ok && lhi && W->y >= 130 && (j ? W->x >= 160 : W->x < 160);
            keybox(c, 10 + j * 156, 132, 144, 32, j ? "+" : "-", !ok ? -1 : pbh, FONT_MED);
        }
        if ((SEL & m) && (SEL & m) != m)
            fill(c, (Area){174, 54, 181, 61}, LIT, 3);
        keybox_a(c, &actions[5], "Groups", 0, FONT_UI);
        keybox_a(c, &actions[6], BACK, 0, FONT_ICON);
        draw_link_reset_button(c, actions[2], any);
        keybox_a(c, &actions[1], "Apply", pending(scope) ? 2 : -1, FONT_UI);
        const char *t = ok ? edit_text(buf) : "--";
        int w = 0;
        for (const char *p = t + 1; *p; p++)
            w += *p == '.' ? 13 : 27;
        int x = 160 - (23 + w) / 2;
        fill(c, (Area){x, 101, x + 16, 105}, ok ? 65535 : DIM, 0);
        if (*t == '+')
            fill(c, (Area){x + 6, 95, x + 10, 111}, 65535, 0);
        if (ok)
            label_font(c, (Area){x + 7, 86, x + 38 + w, 122}, t + 1, 65535, FONT_LG);
        else
            fill(c, (Area){x + 24, 101, x + 40, 105}, DIM, 0);
        if (*nav)
            menu_frame(c, actions[*nav - 1]);
    }
}
// Translate both LVGL rectangles together so partial strips and full frames
// have the same origin. Keep the caller's rectangles immutable.
static __attribute__((noinline)) void slide_pane(void *c, int pane, int offset, unsigned choices) {
    const Area **ctx = c, *buf = ctx[1], *clip = ctx[2];
    Area a = *buf, b = *clip;
    a.y1 += offset; a.y2 += offset;
    b.y1 += offset; b.y2 += offset;
    ctx[1] = &a; ctx[2] = &b;
    paint(c, pane, choices);
    ctx[1] = buf; ctx[2] = clip;
}
static void draw_quick(void *c) {
    fill(c, (Area){0, 0, 319, 171}, 0, 0);
    for (int i = 0; i < 20; i++) {
        int bottom = i >= 18, x = bottom ? (i == 18 ? 2 : 66) : cell_x(i),
            y = bottom ? 132 : cell_y(i, QUICK_TOP, QUICK_STEP);
        int w = bottom ? (i == 18 ? 60 : 246) : CELL_W, h = bottom ? 37 : QUICK_STEP - 2;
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
                       i < 1 - B10 ? DIM : 65535, FONT_UI);
        }
    }
}
// Wheel reserve, outside the radio bytes and touch latch.
static void *drawer_focus(void);
static __attribute__((noinline)) uint8_t *menu_child(int i) {
    static const uint8_t order[] = {0, 6, 2, 7, 4, 1, 5, 3, 8, 9};
    void *grid = GRID;
    return grid ? it_child(grid, order[i]) : 0;
}
static int extra_card(int i) { return i == 5 || (IS_R && i == 6); }
// Same 56-byte draw descriptor as fill_opa. The native card uses radius 8,
// a two-pixel border and all four sides. Keep background opacity zero.
static __attribute__((noinline)) void menu_frame(void *c, Area a) {
    RectDrawDesc style;
    rect_init(&style, 8);
    style.words[15] = 65535;
    style.words[16] = 2;
    style.bytes[34] = 255;
    style.bytes[35] = 0x1e;
    rect_draw(c, &style, &a);
}
static void native_highlight(void *f) {
    NATIVE(void (*)(void *, unsigned), 0x804b806)(f, 6);
}
static void release_extra(void) {
    if (!EXTRA)
        return;
    EXTRA = MENU_KEY = 0;
    uint8_t *f = drawer_focus();
    if (f && PTR(f + 4) == GRID) {
        native_highlight(f);
        invalidate(GRID);
    }
}
