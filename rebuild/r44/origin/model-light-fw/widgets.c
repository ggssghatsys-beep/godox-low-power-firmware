#include "model.h"
#include "widgets.h"

/* iT32 V1.18, SHA-256 10e61214... . The factory button matrix measures
 * the complete caption at 0x0803917e (lv_txt_get_size), centers its box
 * at 0x08039182, and draws the same string at 0x08039206 (lv_draw_label).
 * The OEM object helpers use lv_btn_create at 0x0805713e and lv_label_create
 * at 0x0805746c. Their object align calls are at 0x08057162 / 0x08057496.
 * The draw path below needs only the current tile and its live draw context. */
typedef struct FooterFace FooterFace;
typedef struct {
    const FooterFace *resolved;
    uint16_t advance, width, height;
    int16_t left, bottom;
    uint8_t flags, pad;
} FooterGlyph;
struct FooterFace {
    int (*metrics)(const FooterFace *, FooterGlyph *, uint32_t, uint32_t);
    const uint8_t *(*bitmap)(const FooterFace *, uint32_t);
    int16_t height, baseline;
    uint32_t flags;
    const void *data;
    const FooterFace *fallback;
    void *user;
};
typedef struct {
    FooterFace face;
    int twice_center_above_baseline;
} ArrowFace;

typedef struct {
    uint32_t font, selection_start, selection_end;
    uint16_t color, selection_color, selection_bg;
    int16_t line_space, letter_space, offset_x, offset_y;
    uint8_t opacity, direction, align, flags, decoration, reserved;
} LabelStyle;

typedef struct { int16_t width, height; } TextSize;
_Static_assert(sizeof(FooterFace) == 28 && offsetof(FooterFace, fallback) == 20,
               "pinned lv_font_t");
_Static_assert(sizeof(FooterGlyph) == 16 && offsetof(FooterGlyph, bottom) == 12,
               "pinned lv_font_glyph_dsc_t");
_Static_assert(sizeof(LabelStyle) == 32 && offsetof(LabelStyle, align) == 28,
               "pinned lv_draw_label_dsc_t");

/* Use the stock icon's advance and bitmap. Center its glyph box on the first
 * letter's glyph box in baseline coordinates, leaving LVGL to place the run. */
static int arrow_metrics(const FooterFace *face, FooterGlyph *glyph,
                         uint32_t code, uint32_t next) {
    if (code != 0xe6be) return 0;
    const FooterFace *stock = (const FooterFace *)(uintptr_t)R32(0x0805ad20);
    if (!stock->metrics(stock, glyph, code, next)) return 0;
    const ArrowFace *arrow = (const ArrowFace *)face;
    glyph->bottom = (arrow->twice_center_above_baseline - glyph->height) / 2;
    return 1;
}

void model_footer_label(void *ctx, int key, uintptr_t text_font, uint16_t color) {
    const char *text;
    ArrowFace mixed;
    switch (key) {
    case INTER_KEY:
        text = english() ? "Inter" : "闪灭";
        break;
    case SYNC_KEY:
        text = english() ? "Sync" : "同步";
        break;
    case LEVEL_KEY: {
        int en = english();
        text = en ? "Level \xee\x9a\xbe" : "亮度 \xee\x9a\xbe";
        const FooterFace *body = (const FooterFace *)text_font;
        const FooterFace *stock = (const FooterFace *)(uintptr_t)R32(0x0805ad20);
        FooterGlyph first;
        if (!FN(0x080479d8, int (*)(const FooterFace *, FooterGlyph *, uint32_t, uint32_t))(
                body, &first, en ? 'L' : 0x4eae, en ? 'e' : 0x5ea6)) return;
        mixed.twice_center_above_baseline = 2 * first.bottom + first.height;
        mixed.face = *stock;
        mixed.face.height = body->height;
        mixed.face.baseline = body->baseline;
        mixed.face.flags = body->flags;
        mixed.face.metrics = arrow_metrics;
        /* OEM lookup at 0x08047a0e follows +0x14 for every text glyph,
         * including the supplied body's own supplement. */
        mixed.face.fallback = body;
        text_font = (uintptr_t)&mixed.face;
        break;
    }
    case BACK_KEY:
        text = "\xee\x9a\x92";
        text_font = 0x08087910;
        break;
    default:
        return;
    }

    LabelStyle style;
    FN(0x08043b64, void (*)(LabelStyle *))(&style);
    style.font = text_font;
    style.color = color;
    style.align = 2; /* LV_TEXT_ALIGN_CENTER */

    TextSize size;
    FN(0x08053918, void (*)(TextSize *, const char *, uintptr_t, int16_t,
                            int16_t, int16_t, unsigned))(
        &size, text, text_font, style.letter_space, style.line_space, 0x1fff, 0);
    Area tile = bounds(key);
    /* Use the measured line box even when the back icon's advance (64)
     * exceeds its tile width. Its visible glyph fits inside the tile. */
    int x = tile.x1 + (tile.x2 - tile.x1 + 1 - size.width) / 2;
    int y = tile.y1 + (tile.y2 - tile.y1 + 1 - size.height) / 2;
    Area line = {x, y, x + size.width - 1, y + size.height - 1};
    FN(0x0804359c, void (*)(void *, LabelStyle *, const Area *, const char *, void *))(
        ctx, &style, &line, text, NULL);
}
