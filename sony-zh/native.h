/* Native drawing ABI and helpers from supplied Test7. */
extern unsigned lv_tick_get(void);
#include <stdint.h>
#include <stddef.h>
#include "flash_math.h"

#define MEM8(address) (*(volatile uint8_t *)(address))
#define MEM16(address) (*(volatile uint16_t *)(address))
#define PTR(address) (*(void *volatile *)(address))
#define NATIVE(type, address) ((type)((address) | 1U))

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
#define FOCAL_STEP(mm) {mm, #mm}
static const struct {
    uint8_t mm;
    char label[4];
} focal_steps[] = {
    {0, ""}, FOCAL_VALUES(FOCAL_STEP)
};
_Static_assert(sizeof focal_steps / sizeof *focal_steps == ZOOM_MAX + 1, "zoom ABI");
#undef FOCAL_STEP
static const char min_power[4][8] = {"1/128", "1/256", "1/512", "1/1024"};
static int magnitude(int n) { return n < 0 ? -n : n; }

static unsigned step_index(void) { return (STATE->cap - 70) / 10; }

static int active_cap(void) {
    int c = STATE->cap;
    if (c < 70 || c > 100) return 100;
    return c;
}

static int third_max(int cap) { return (cap / 10) * 3; }

static __attribute__((noinline)) void *top_layer(void) {
    void *display = NATIVE(void *(*)(void), 0x08042f54)();
    return display ? *(void **)((uint8_t *)display + 0x20) : NULL;
}
static __attribute__((noinline)) unsigned zoom_choice(unsigned group) {
    return zoom_index(STATE->zoom[group] & 15U);
}
typedef union { uint32_t align; uint16_t words[28]; uint8_t bytes[56]; } RectDrawDesc;
_Static_assert(sizeof(RectDrawDesc) == 56 && _Alignof(RectDrawDesc) == 4, "LVGL rect ABI");
static void rect_init(RectDrawDesc *dsc, unsigned radius) {
    NATIVE(void (*)(void *, unsigned), 0x0804b618)(dsc, sizeof *dsc);
    dsc->words[0] = radius;
}
static void rect_draw(void *ctx, RectDrawDesc *dsc, const Area *area) {
    void (*draw)(void *, void *, const Area *) =
        *(void (**)(void *, void *, const Area *))((uint8_t *)ctx + 0x10);
    if (draw) draw(ctx, dsc, area);
}
static void fill_opa(void *ctx, Area area, uint16_t color, unsigned radius, uint8_t opacity) {
    RectDrawDesc dsc;
    rect_init(&dsc, radius);
    dsc.bytes[3] = opacity;
    dsc.words[2] = color;
    rect_draw(ctx, &dsc, &area);
}

static void fill(void *ctx, Area area, uint16_t color, unsigned radius) {
    fill_opa(ctx, area, color, radius, 255);
}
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
