/* One zoom list for Gr and Multi. Gr supplies the native LVGL scroll positions
 * and focus. Multi has only four native widgets, so supply positions from the
 * selected group ring without ever indexing the Gr widget array in Multi. */
static unsigned badge_color(unsigned g) {
    // OEM RGB565 table in wire order 0..9, A..F, M. Its address is odd.
    unsigned index = g ? (g + 9) % 16 : 16;
    const uint8_t *p = (const uint8_t *)(IS_R ? 0x809be3f : 0x809c1cb) + 2 * index;
    return p[0] | (p[1] << 8);
}
static void zoom_row(void *c, int y, unsigned g, int focus, int edit) {
    unsigned frame = focus ? (edit ? 0xfce1 : 65535) : 0;
    fill(c, (Area){2, y, 317, y + 68}, frame, 0);
    fill(c, (Area){4, y + 2, 315, y + 66}, 0x18c3, 0);
    fill(c, (Area){4, y + 2, 47, y + 66}, 0x39c7, 0);
    char name[2] = {groups11[g], 0};
    unsigned face = g < 6 ? 0x8078da4 : g == 6 ? 0x809cfc4 : 0x809cfa8;
    label_font(c, (Area){5, y + 19, 48, y + 43}, name, 0xce59, face);
    fill(c, (Area){20, y + 51, 33, y + 54}, badge_color(g), 1);
    if (!g) {
        label_font(c, (Area){48, y + 18, 271, y + 52}, "--", 0x8410, 0x8078024);
        fill_opa(c, (Area){2, y, 317, y + 68}, 0x4208, 0, 164);
        return;
    }
    unsigned z = zoom_choice(g - 1), bold = IS_R ? 0x80aa080 : 0x80ab650;
    int zhi = M10 && W->panel == 2 && W->press && !W->moved && g == zoom_hit(W->y);
    unsigned mc = !z ? 0x6b4d : zhi && W->x >= 50 && W->x < 96 ? 0xfce1 : 65535;
    unsigned pc = z >= 9 ? 0x6b4d : zhi && W->x >= 268 ? 0xfce1 : 65535;
    fill(c, (Area){62, y + 32, 81, y + 36}, mc, 1);
    fill(c, (Area){282, y + 32, 301, y + 36}, pc, 1);
    fill(c, (Area){290, y + 24, 294, y + 43}, pc, 1);
    if (!z) {
        label_font(c, (Area){126, y + 19, 237, y + 50}, "ZoomAuto", 65535, 0x8078024);
        return;
    }
    // Test7 zoom_label_font.h gives 26 px per m. Keep the two glyphs in a
    // single 30 px-high line with four pixels of layout slack, as in Gr.
    int width = focal_steps[z].label[2] ? 60 : 40, x = 180 - (width + 52) / 2;
    label_font_align(c, (Area){x, y + 21, x + width + 4, y + 45}, focal_steps[z].label, 65535,
                     0x809cfa8, 1);
    x += width;
    label_font_align(c, (Area){x, y + 22, x + 56, y + 51}, "mm", 65535, bold, 1);
    fill(c, (Area){48, y + 61, 47 + 268 * z / 9, y + 66}, focus && edit ? 0xfce1 : 0x2945, 3);
}
static __attribute__((noinline)) void zoom_list(void *c, int multi) {
    void **rows = 0, *focus = 0;
    unsigned mask = visible_mask(), count = 0;
    int editing;
    if (multi) {
        draw_u_arrow(c, zoom_back_bounds(), 0);
        count = bound(count_bits(mask), 0, 2);
        editing = W->focus == 4;
    } else {
        void *group = PTR(0x20001058);
        if (!group || !(rows = gr_rows())) return;
        count = 16 + B10;
        focus = it_focused(group);
        editing = it_editing(group);
    }
    // Preserve LVGL's invalidated rectangle, including partial DMA strips.
    // A sliding row must not paint on top of the mode name or status icons.
    const Area **clip = (const Area **)((uint8_t *)c + 8), *saved = *clip;
    if (!saved || saved->y2 < 30)
        return;
    Area body = *saved;
    if (body.y1 < 30)
        body.y1 = 30;
    *clip = &body;
    fill(c, (Area){0, 30, 319, 171}, 0, 0);
    for (unsigned i = 0; i < count; i++) {
        unsigned g;
        int y, selected;
        if (multi) {
            g = next_group(W->top, i, mask);
            y = 30 + 71 * i;
            selected = g == W->sel;
        } else {
            g = i + 1 - B10;
            if (!(mask >> g & 1) || !rows[i])
                continue;
            y = ((Area *)((uint8_t *)rows[i] + 20))->y1;
            selected = rows[i] == focus;
        }
        if (y <= body.y2 && y + 68 >= body.y1)
            zoom_row(c, y, g, selected, editing);
    }
    *clip = saved;
}
