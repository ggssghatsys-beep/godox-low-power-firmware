/* V100 RGB565 renderer, glyph unpacker, list/detail/link views. */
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
#define TILE_OFF 0x4208u
#define TRACK_OFF 0x39c7u
#define FOCUS_WARM 0xfce1u
static const char GROUP_CHARS[] = "ABCDEF0123456789M";
static __attribute__((noinline)) void clip_bounds(int *lo, int *hi) {
    int ct = S->page == LINK ? 0 : TRAVEL->clip_top;
    *lo = S->clip ? (ct > LIST_TOP ? ct : LIST_TOP) : ct;
    *hi = S->clip ? LIST_END : 360;
}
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
static void border(int x, int y, int w, int h, int t, unsigned c) {
    rect(x, y, w, t, c);
    rect(x, y + h - t, w, t, c);
    rect(x, y, t, h, c);
    rect(x + w - t, y, t, h, c);
}
static void edge(int x, int y, int w, int h, unsigned c) {
    border(x, y, w, h, 2, c);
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
// LVGL expands a 4-bit mask to 8-bit opacity and rounds to 32 RGB565 steps.
static __attribute__((noinline)) uint16_t mix32(unsigned bg, unsigned fg, unsigned a) {
    unsigned rb = (((fg & 0xf81f) * a + (bg & 0xf81f) * (32 - a)) >> 5) & 0xf81f;
    return rb | ((((fg & 2016) * a + (bg & 2016) * (32 - a)) >> 5) & 2016);
}
static uint16_t glyph_mix(unsigned bg, unsigned fg, unsigned a) {
    return mix32(bg, fg, (17 * a + 4) >> 3);
}
static __attribute__((noinline)) void cn(int x, int y, int start, int w, int c) {
    const int src_w = SC_SIZE;
    x -= w;
    y -= w / 2;
    if (x < 0 || y < 0 || x + 2 * w > LCD_W || y + w > LCD_H)
        return;
    int ct = S->page == LINK ? 0 : TRAVEL->clip_top;
    int cb = S->clip ? LIST_END : LCD_H;
    for (int k = 0; k < 2; k++, x += w) {
        const uint8_t *p = unpack(sc_data + sc_idx[start + k]);
        if (!p)
            continue;
        uint16_t *d = S->lcd + LCD_W * y + x;
        for (int j = 0, sy = 0, ry = w / 2; j < w; j++, d += LCD_W) {
            if (y + j >= ct && y + j < cb) {
                unsigned row = (unsigned)sy * src_w;
                for (int i = 0, sx = 0, rx = w / 2; i < w; i++) {
                    unsigned a = row + sx, v = (p[a >> 2] >> (6 - 2 * (a & 3))) & 3;
                    if (v == 3) d[i] = c;
                    else if (v) d[i] = mix32(d[i], c, v * 10);
                    rx += src_w;
                    while (rx >= w) { rx -= w; sx++; }
                }
            }
            ry += src_w;
            while (ry >= w) { ry -= w; sy++; }
        }
    }
}
typedef struct {
    unsigned v;
    uint8_t w, h;
    int8_t x, y;
} Glyph;
static __attribute__((noinline)) int glyph(int x, int y, char ch, int sz, int c) {
    // 4: 56px denominator. 6: the native numerator and slash.
    int scale = 60;
    if (sz == 4) {
        scale = 56;
        sz = 3;
    }
    int i = sz == 6                             ? (ch == '1' ? 7 : 5)
            : (sz == 2 || sz == 3) && ch == 'O' ? 15
            : (sz == 2 || sz == 3) && ch == 'F' ? 13
            : ch >= 'a'                         ? ch - 'a' + 44
            : ch >= 'A'                         ? ch - 'A' + 18
            : ch >= '0'                         ? ch - '0' + (sz == 2 || sz == 3 ? 3 : 7)
            : ch == '/'                         ? 6
            : ch == '.'                         ? 5
            : ch == '-'                         ? 4
            : ch == '+'                         ? 3
                                                : 1;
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
            int lo, hi;
            clip_bounds(&lo, &hi);
            int start = clamp(lo - y, 0, h), end = clamp(hi - y, 0, h);
            if (start >= end)
                return aw;
            if (sz <= 1) {
                p = unpack(p);
                if (!p)
                    return 0;
            }
            uint16_t *d = S->lcd + (y + start) * 480 + x;
            int step_x = scale == 60 ? w : g->w;
            for (int j = start; j < end; j++, d += 480) {
                unsigned row = (scale == 60 ? j : (j * g->h + g->h / 2) / h) * g->w;
                int sx = 0, rx = scale == 60 ? 0 : g->w / 2;
                for (int k = 0; k < w; k++) {
                    unsigned a = row + sx;
                    int v = (a & 1) ? p[a >> 1] & 15 : p[a >> 1] >> 4;
                    if (v == 15) d[k] = c;
                    else if (v) d[k] = glyph_mix(d[k], c, v);
                    rx += step_x;
                    while (rx >= w) { rx -= w; sx++; }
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
    char ch = GROUP_CHARS[i];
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
    int lo, hi;
    clip_bounds(&lo, &hi);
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
    char t[2] = {GROUP_CHARS[i], 0};
    center(x, y, t, sz, c);
}
static __attribute__((noinline)) void badge(int x, int y, int i, int c) {
    badge_sz(x, y, i, 1, c);
}
static __attribute__((noinline)) void title(void) {
    int hi = multi() && !S->page && S->down && !S->drag && S->y < LIST_TOP;
    rect(58, 0, 329, 41, 0);
    center(208, 20, multi() ? "Multi" : "Gr", 0, WHITE);
    if (!S->page) {
        center(106, 20, THIRD ? "1/3" : "1/10", 0, hi && S->x >= HDR_STEP_X0 && S->x < HDR_STEP_X1 ? ORANGE : GREY);
        int lh = hi && S->x >= HDR_LINK_X0 && S->x < HDR_LINK_X1;
        redge(290, 5, 84, 30, 4, lh ? ORANGE : FILL, FILL);
        if (ui_lang() == 1)
            center(332, 20, "LINK", 0, lh ? ORANGE : WHITE);
        else
            cn(332, 20, SC_LIAN, 22, lh ? ORANGE : WHITE);
    } else if (S->page == PAIR) {
        rrect(260, 6, 36, 28, 4, FILL);
        badge(278, 20, S->sel, ORANGE);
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
    cn(240, 331, SC_FAN, 26, hi ? ORANGE : WHITE);
}
static void footer(void) {
    const int top = FTR_TOP, h = FTR_H, cy = top + h / 2;
    int hx = S->down && !S->drag && S->y >= FOOTER_TOP ? S->x : -1;
    if (!S->page && (unsigned)hx < FTR_ZOOM_X1)
        border(0, top, 156, h, 3, ORANGE);
    rect(162, top, 318, h, FILL);
    Pulse r = get_row(S->sel);
    int on = enabled(S->sel);
    int lo = S->field == 4 ? !r.z : S->field ? (!on || r.p >= 100) : 0;
    int hi = S->field == 4 ? r.z >= ZOOM_MAX : S->field ? (!on || r.p <= 20) : 0;
    rect(185, cy - 2, 26, 4, lo ? DIM : (unsigned)(hx - FTR_ZOOM_X1) < (FTR_MINUS_X1 - FTR_ZOOM_X1) ? ORANGE : WHITE);
    rect(311, cy - 10, 20, 20, (unsigned)(hx - FTR_MINUS_X1) < (FTR_PLUS_X0 - FTR_MINUS_X1) ? ORANGE : WHITE);
    unsigned pc = hi ? DIM : hx >= FTR_PLUS_X0 ? ORANGE : WHITE;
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
    static const uint8_t lut8[5] = {14, 20, 25, 31, 31};
    static const uint8_t lut10[15] = {11, 13, 14, 16, 17, 18, 20, 21, 23, 24, 25, 27, 28, 30, 31};
    int mid = clamp(y + 32, top, LIST_END - 1);
    int is8 = (S->lcd[480 * mid + 4] >> 11) == 8;
    int low = is8 ? 8 : 10, hi_v = is8 ? 13 : 25;
    const uint8_t *lut = is8 ? lut8 : lut10;
    for (int j = clamp(y + 10, top, LIST_END), je = clamp(y + 59, top, LIST_END); j < je; j++) {
        uint16_t *p = S->lcd + 480 * j;
        for (int x = 3; x < 46; x++) {
            unsigned c = p[x], v = c >> 11;
            if (v > low && v <= hi_v && (c & 31) == v) {
                v = lut[v - low - 1];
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
        rect(2, y + 2, 44, 78, on ? TILE : TILE_OFF);
        rect(46, y + 2, 322, 78, FILL);
        rect(370, y + 2, 108, 78, FILL);
        gr_badge(25, y + 38, i, on);
        if (on)
            rect(18, y + 62, 14, 4, bcol[i]);
        else {
            rect(18, y + 62, 14, 4, mix32(TILE_OFF, bcol[i], 7));
            rect(19, y + 62, 12, 4, mix32(TILE_OFF, bcol[i], 10));
            rect(18, y + 63, 14, 2, mix32(TILE_OFF, bcol[i], 11));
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
                 (hot || sel) ? ORANGE : TRACK_OFF);
        }
        if (sel)
            edge(0, y, LCD_W, 82, S->badge_focus ? FOCUS_WARM : WHITE);
    }
    S->clip = 0;
}
static void detail(void) {
    Pulse r = get_row(S->sel);
    for (int f = 2; f <= 3; f++) {
        int x = f == 2 ? 120 : 360, v = f == 2 ? r.n : r.h,
            max = f == 2 ? max_count(r.p, r.h) : 100;
        rect(x - 118, 130, 236, 82, TRACK_OFF);
        if (f == 3)
            cn(x + 65, 155, SC_PIN, 22, GREY);
        else
            cn(x + 60, 171, SC_CI, 24, GREY);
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
        rect(0, 0, LCD_W, LCD_H, 0);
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
