// The historical ../digits.h also feeds the pinned parent build. Keep only
// its first glyph here. The slash codepoint draws the combined 1/ prefix.
static const uint8_t grbits[] = {
    5, 0, 0, 73, 150, 0, 128, 1, 6, 5, 245, 0, 0, 207, 250, 129,
    10, 5, 11, 224, 0, 26, 255, 130, 10, 4, 47, 128, 3, 191, 131, 10,
    4, 143, 32, 14, 255, 131, 10, 4, 235, 0, 15, 254, 128, 10, 130, 49,
    2, 15, 194, 128, 10, 130, 49, 2, 5, 0, 128, 10, 129, 49, 128, 5,
    128, 10, 129, 49, 130, 10, 130, 49, 130, 10, 129, 49, 131, 10, 129, 49,
    131, 10, 129, 49, 131, 10, 129, 49, 131, 10, 132, 49, 3, 0, 204, 200,
    131, 49, 0,
};
static const ZoomLabelGlyph grglyph[] = {{0}, {0, 368, 20, 16, 0, 0}};
static const ZoomLabelCmap grmap = {'/', 1, 1, NULL, NULL, 0, 2};
static const ZoomLabelData grdata = {grbits, grglyph, &grmap, NULL, 0, 0x0801, NULL};
extern const uint8_t *glyph_read(const void *, uint32_t);
static const ZoomLabelFont grprefix = {
    0x08047a95, (uint32_t)glyph_read, 32, 0, 0x0001fe00, &grdata, NULL, NULL};
_Static_assert(sizeof grbits + sizeof grglyph + sizeof grmap + sizeof grdata + sizeof grprefix == 203,
               "Gr prefix font size");
#define GRPREFIX ((uint32_t)(uintptr_t)&grprefix)
// Pinned parent LVGL face, relocated by build_master.RMAP for R.
// All ten advances are 367/16 px, rounded by LVGL to 23.
#define GRDIGITS 0x0807a6e8
enum { DIGIT_WIDTH = 23, PREFIX_WIDTH = 368 / 16 };
