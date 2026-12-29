/* ABI of menu2's LVGL callbacks. All persistent image resources live in flash. */
#include <stdint.h>
#include <stddef.h>
#include "images.h"

extern void *lv_mem_alloc(unsigned size);
extern void lv_mem_free(void *ptr);
extern unsigned lookup(const void *font, unsigned code);

typedef struct {
    uint32_t index, advance;
    uint16_t w, h;
    int16_t left, bottom;
} Glyph;

typedef struct {
    const uint8_t *data;
    const Glyph *glyph;
} Face;

typedef struct Font Font;
struct Font {
    const void *metrics;
    const uint8_t *(*bitmap)(const Font *, unsigned);
    uint32_t sizes, flags;
    const Face *face;
};

const uint8_t *get_bitmap(const Font *font, unsigned cp)
{
    unsigned id = lookup(font, cp == 9 ? 32 : cp);
    if (!id || id > font->face->glyph[0].index) return NULL;
    const Glyph *g = font->face->glyph + id;
    unsigned tag = g->index;
    const uint8_t *src = font->face->data + (tag & 0xffff);
    if (!(tag >> 31)) return src;
    const uint8_t *end = src + ((tag >> 16) & 0x7fff);
    unsigned size = ((unsigned)g->w * g->h + 1) / 2;
    if (!size || size > 1201) return NULL;
    uint8_t *out = lv_mem_alloc(size);
    if (!out) return NULL;
    unsigned n = 0;
    while (n < size && src < end) {
        unsigned flags = *src++;
        for (unsigned bit = 1; bit < 256 && n < size; bit <<= 1) {
            if (src == end) goto invalid;
            if (!(flags & bit)) {
                out[n++] = *src++;
                continue;
            }
            if (end - src < 2) goto invalid;
            unsigned pair = src[0] | ((unsigned)src[1] << 8);
            src += 2;
            unsigned back = 1 + (pair & 4095), count = 3 + (pair >> 12);
            if (back > n || count > size - n) goto invalid;
            while (count--) {
                out[n] = out[n - back];
                n++;
            }
        }
    }
    if (n == size && src == end) return out;
invalid:
    lv_mem_free(out);
    return NULL;
}

extern void raster_letter(void *, const void *, const void *, const Font *const *, const uint8_t *);

/* This is menu2's sole bitmap consumer. The renderer reads the mask synchronously.
 * Both raw and other-font pointers retain the OEM lifetime. */
void draw_and_release(void *ctx, const void *style, const void *pos,
                      const Font *const *metrics, const uint8_t *pixels)
{
    int owned = (*metrics)->bitmap == get_bitmap &&
                (uintptr_t)pixels >= 0x10000000 && (uintptr_t)pixels < 0x1000fd10;
    raster_letter(ctx, style, pos, metrics, pixels);
    if (owned) lv_mem_free((void *)pixels);
}

typedef struct {
    uint32_t header, size;
    const uint8_t *data;
} Image;

typedef struct {
    void *decoder;
    const Image *src;
    uint32_t color, frame;
    uint8_t type, padding[3];
    uint32_t header;
    uint8_t *pixels;
    uint32_t time;
    const void *error;
    uint8_t *working;
} Decoder;

_Static_assert(offsetof(Decoder, working) == 0x24, "iT32 decoder layout");
extern int stock_open(void *, Decoder *);
extern int stock_read(void *, Decoder *, int, int, int, uint8_t *);
extern void stock_close(void *, Decoder *);
extern void *lv_mem_buf_get(unsigned);

static int packed_handle(const Image *src)
{
    uintptr_t p = (uintptr_t)src;
    return p == IMG0 || p == IMG1 || p == IMG2 || p == IMG3;
}

static int packed_image(const Decoder *d)
{
    return d->type == 0 && packed_handle(d->src);
}

extern Decoder *stock_cache_open(const Image *, unsigned, unsigned);
extern int decoder_open(Decoder *, const Image *, unsigned, unsigned);

Decoder *open_for_draw(const Image *src, unsigned color, unsigned frame, Decoder *local)
{
    if (!packed_handle(src)) return stock_cache_open(src, color, frame);
    return decoder_open(local, src, color, frame) == 1 ? local : NULL;
}

static void decode_pixels(const Image *im, unsigned offset, unsigned count, uint8_t *dst)
{
    const uint8_t *indices = im->data + 1024 + offset;
    while (count--) {
        const uint8_t *bgra = im->data + 4 * *indices++;
        unsigned rgb = (bgra[0] >> 3) | ((bgra[1] & 252u) << 3) | ((bgra[2] & 248u) << 8);
        *dst++ = rgb;
        *dst++ = rgb >> 8;
        *dst++ = bgra[3];
    }
}

int open_image(void *decoder, Decoder *d)
{
    if (!packed_image(d)) return stock_open(decoder, d);
    d->pixels = d->working = NULL;
    return 1;
}

int read_image(void *decoder, Decoder *d, int x, int y, int n, uint8_t *dst)
{
    if (!packed_image(d)) return stock_read(decoder, d, x, y, n, dst);
    unsigned w = (d->header >> 10) & 2047, h = d->header >> 21;
    if (!dst || (unsigned)x > w || (unsigned)y >= h || (unsigned)n > w - x) return 0;
    decode_pixels(d->src, w * y + x, n, dst);
    return 1;
}

void close_image(void *decoder, Decoder *d)
{
    if (!packed_image(d)) {
        stock_close(decoder, d);
        return;
    }
    lv_mem_free(d->working);
    d->pixels = d->working = NULL;
}

/* OEM streams one clipped row unless the drawing operation needs the full source
 * for rotation/zoom. Preserve the OEM full-bitmap transform and clipping path. */
int prepare_image(Decoder *d, const uint16_t *style)
{
    if (!packed_image(d)) return 1;
    unsigned w = (d->header >> 10) & 2047;
    int transform = style[0] || style[1] != 256;
    unsigned count = transform ? w * (d->header >> 21) : w;
    d->working = lv_mem_alloc(3 * count);
    if (!d->working) return 0;
    if (transform) {
        decode_pixels(d->src, 0, count, d->working);
        d->pixels = d->working;
    }
    return 1;
}

void *row_buffer(unsigned size, Decoder *d)
{
    return packed_image(d) ? d->working : lv_mem_buf_get(size);
}

extern void lv_mem_buf_release(void *);
void release_row(void *buf, Decoder *d)
{
    if (!packed_image(d)) lv_mem_buf_release(buf);
    /* Packed rows belong to the local decoder and are freed on close. */
}
