#include <stdint.h>
#include "texts.h"
#define RD(a) (*(volatile uint8_t *)(a))
typedef struct {
    int16_t x, y, x2, y2;
} Rect;
typedef struct {
    const void *font;
    uint32_t data[2];
    uint16_t color;
    uint8_t rest[14], align, tail[3];
} Style;
_Static_assert(sizeof(Style) == 32, "LVGL style size");
extern void original(void *, const Style *, const Rect *, const uint8_t *, void *);
// Temporary glyph codes never escape this call. No LVGL object mutation, no heap.
int metric(void *font, uint16_t *d, unsigned ch, unsigned next) {
    if (ch - FIRST >= TOTAL)
        return 0;
    // Packed and range-checked by build_master.dictionary.
    unsigned m = metrics[ch - FIRST], half = 8 + (m >> 13);
    d[2] = 2 * half;
    d[3] = m & 31;
    d[4] = 16 + ((m >> 5) & 15);
    d[5] = (m >> 9) & 3;
    d[6] = 12 - half + ((m >> 11) & 3);
    ((uint8_t *)d)[14] = 1;
    return 1;
}
const uint8_t *bitmap(void *font, unsigned ch) {
    ch -= FIRST;
    if (ch >= TOTAL)
        return 0;
    return chars[ch];
}
static const struct {
    void *metric, *bitmap;
    short line, base;
    unsigned attributes, data, fallback, user;
} face = {metric, bitmap, 24, 0, 0x1fe00};
void translate(void *ctx, const Style *s, const Rect *r, const uint8_t *t, void *hint) {
    // The left Gr badge is a one-character label. Preserve its color strip,
    // and leave OFF, the drawer and disabled picker cells untouched.
    if (t && *t && !t[1] && r->x >= 0 && r->x2 < 48 && s->color == 0xce59 &&
        RD(0x20000be3 + 4 * IS_R) == 1 && (RD(0x20000af9 + 2 * IS_R) & 3) != 2) {
        Style badge = *s;
        badge.color = 0xffff;
        original(ctx, &badge, r, t, hint);
        return;
    }
    int en = -1;
    if (t && s->font && *t >= 'A' && *t < 0xf0 && t[1]) {
        en = RD(0x2000152c + 0x44 * IS_R + RD(0x200000d8)) == 1;
        // Keep the compact header in English. The Chinese drawer uses the 30 px face.
        if (t[0] == 'S' && t[1] == 't' && t[2] == 'e' && t[3] == 'p' && !t[4]) {
            Style title = *s;
            if (r->x2 - r->x == 48 && r->y == 3) {
                // The stock Multi subset lacks e and p. Use the matching full face for those.
                const uint32_t *multi = (const uint32_t *)(IS_R ? 0x806afb4 : 0x806b22c);
                uint32_t step[7] = {multi[0], multi[1], multi[2], multi[3], multi[4],
                                    IS_R ? 0x806a9d0 : 0x806ac48, 0};
                title.font = step;
                Rect header = *r;
                header.y = 5;
                original(ctx, &title, &header, t, 0);
                return;
            }
            if (!en) {
                Rect card = *r;
                if (r->y2 - r->y == 53) card.y += 15;
                card.y2 = card.y + 25;
                title.font = &face;
                title.align = 2;
                original(ctx, &title, &card, step_zh, 0);
                return;
            }
            title.font = (const void *)(IS_R ? 0x8077c84 : 0x8078024);
            title.align = 2;
            Rect box = *r;
            int h = r->y2 - r->y + 1;
            box.y = h == 54 ? r->y + 12 : r->y - 5;
            box.y2 = box.y + 30;
            original(ctx, &title, &box, t, 0);
            box.x++;
            box.x2++;
            original(ctx, &title, &box, t, 0);
            return;
        }
        const uint8_t *p = words;
        while (*p) {
            const uint8_t *a = p, *b = t;
            while (*a && *a == *b) {
                a++;
                b++;
            }
            if (!*a && !*b) {
                Style z = *s;
                if (p < words + GROUP_END) {
                    int brand = RD(0x200000bc);
                    int active = brand >= 1 && brand <= 7 && brand != 6 &&
                                 RD(0x20000be3 + 4 * IS_R) == 1 &&
                                 (RD(0x20000af9 + 2 * IS_R) & 3) != 2;
                    z.color = !active ? 0x73ae : RD(0x1000ff84) == 165 ? 0xfea0 : 0xffff;
                    if (en) {
                        original(ctx, &z, r, t, hint);
                        return;
                    }
                } else if (en && !(t[0] == 'Z' && t[4] == 'A'))
                    break;
                Rect box = *r;
                int diff = ((const uint16_t *)s->font)[4] - 24;
                // Chinese preset labels match the dictionary before the English fallback.
                int model = t[0] == 'M' && t[1] == 'o' && t[2] == 'd' && t[3] == 'e' &&
                            t[4] == 'l' && !t[5];
                int preset_model = t[0] == 0xe9 && t[1] == 0x80 && t[2] == 0xa0 &&
                                   RD(0x20000be3 + 4 * IS_R) == 1 &&
                                   (*(const void *const *)s->font == (const void *)metric);
                if ((model || preset_model) && (RD(0x20000af9 + 2 * IS_R) & 3) == 2)
                    z.color = 0x73ae;
                z.font = &face;
                z.align = 2;
                box.y += diff / 2;
                box.y2 = box.y + 25;
                original(ctx, &z, &box, a + 1, 0);
                return;
            }
            while (*a++) {
            }
            while (*a++) {
            }
            p = a;
        }
    }
    if (t && s->font &&
        (en < 0 ? RD(0x2000152c + 0x44 * IS_R + RD(0x200000d8)) == 1 : en) &&
        (((uintptr_t)(*(const void *const *)s->font) & ~1u) == ((uintptr_t)metric & ~1u))) {
        Style z = *s;
        z.font = (const void *)(IS_R ? 0x806fd58 : 0x806ffd0);
        if (t[0] == 0xe5 && t[1] == 0x8a)
            t = (const uint8_t *)"Power";
        else if (t[0] == 0xe7 && t[1] == 0x84)
            t = (const uint8_t *)"Zoom";
        else if (t[0] == 0xe9 && t[1] == 0x80 && t[2] == 0xa0) {
            t = (const uint8_t *)"Model";
            if ((RD(0x20000af9 + 2 * IS_R) & 3) == 2)
                z.color = 0x73ae;
        }
        original(ctx, &z, r, t, hint);
        return;
    }
    original(ctx, s, r, t, hint);
}
