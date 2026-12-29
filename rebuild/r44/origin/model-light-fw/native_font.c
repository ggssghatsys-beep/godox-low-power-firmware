#include "native_font.h"
#include <stddef.h>

typedef struct {
    uint32_t index, advance;
    uint16_t width, height;
    int16_t left, bottom;
} GlyphRecord;
typedef struct {
    uint32_t start;
    uint16_t length, first;
    const uint16_t *codes;
    const void *offsets;
    uint16_t count;
    uint8_t type;
} Cmap;
typedef struct {
    const uint8_t *bitmap;
    const GlyphRecord *glyphs;
    const Cmap *maps;
    const void *kern;
    uint16_t kern_scale, flags;
    void *cache;
} FontData;
struct NativeFont {
    uintptr_t describe, get_bitmap;
    int16_t height, baseline;
    uint32_t flags;
    const FontData *data;
    const struct NativeFont *fallback;
    void *user;
};

_Static_assert(sizeof(GlyphRecord)==16 && sizeof(Cmap)==20 && sizeof(FontData)==24 &&
               sizeof(struct NativeFont)==28, "iT32 LVGL font ABI");

#include "native_font.inc"

static const FontData footer_data = {bitmap, glyphs, &cmap, NULL, 0, 0x0801, NULL};
const struct NativeFont native_font_footer_zh = {
    0x08047a95, 0x08047999, 20, 4, 0x1ff00, &footer_data,
    (const struct NativeFont *)0x080679f0, NULL
};
