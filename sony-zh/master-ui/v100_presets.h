/* V100 VPM2 8-slot preset journal and caption painter. */
// Use the native 8-slot journal and its commit protocol. A Gr record starts
// with mode 0..2. Multi tags the high three spare bits of the packed record.
typedef struct {
    uint8_t index, reserved[3], valid, loaded, pad[2], slot[PRESET_SLOTS][SLOT_BYTES];
} PresetCache;
typedef struct {
    uint8_t zoom[PRESET_SLOTS][ZOOM_BYTES], model[PRESET_SLOTS][ZOOM_BYTES];
    uint8_t mask[PRESET_SLOTS], reserved[20], tail[PRESET_SLOTS][EXT_TAIL];
} PresetExt;
_Static_assert(offsetof(PresetCache, index) == PRESET_INDEX && offsetof(PresetCache, valid) == 4 &&
               offsetof(PresetCache, loaded) == 5 && offsetof(PresetCache, slot) == 8 &&
               sizeof(PresetCache) == 232 && SLOT_MASK == 7, "native preset cache");
_Static_assert(offsetof(PresetExt, model) == 64 && offsetof(PresetExt, mask) == 128 &&
               offsetof(PresetExt, tail) == EXT_NATIVE && sizeof(PresetExt) == EXT_BYTES &&
               EXT_NATIVE + PRESET_SLOTS * EXT_TAIL == EXT_BYTES && EXT_BYTES == 244 &&
               6 + EXT_TAIL + SLOT_BYTES == 45 && 17 * 21 + 3 == 45 * 8, "VPM2 journal");
#define CACHE ((volatile PresetCache *)PRESET_CACHE)
extern unsigned preset_query(unsigned), preset_native(unsigned, unsigned), preset_commit(unsigned),
    preset_latest(const uint8_t **, const uint8_t **);
int preset_tx(void) { return U(ROLE) == 3; }
unsigned preset_menu(unsigned slot, unsigned page) {
    if (multi())
        U(page + 0x99) &= 3; // Model is not a Multi preset field.
    return preset_query(slot);
}
unsigned preset_hash(const uint8_t *ext, unsigned len, unsigned (*hash)(const uint8_t *, unsigned)) {
    // Preserve the original checksum for Gr-only journals and legacy ZOM1.
    if (len == EXT_NATIVE)
        for (int i = EXT_NATIVE; i < EXT_BYTES; i++)
            if (ext[i] != 255)
                return hash(ext, EXT_BYTES);
    return hash(ext, len);
}
// 17 x 21 bits fit in 45 bytes. Keep zoom in its native nibbles. Store
// 28 bytes in the slot, 11 in the extension tail, and 6 in the unused
// Model field (three bits per nibble to preserve native range checks).
static __attribute__((noinline)) unsigned preset_rows(PresetExt *ext, unsigned mask, int save) {
    unsigned slot = CACHE->index & SLOT_MASK;
    volatile uint8_t *main = CACHE->slot[slot];
    uint8_t *zoom = ext ? ext->zoom[slot] : 0;
    uint8_t *tail = ext ? ext->tail[slot] : 0;
    uint32_t bits_w[12];
    for (unsigned j = 0; j < 12; j++)
        ((volatile uint32_t *)bits_w)[j] = 0;
    uint8_t *bits = (uint8_t *)bits_w;
    if (!save && ext) {
        for (unsigned j = 0; j < SLOT_BYTES; j++)
            bits[44 - j] = main[j];
        for (unsigned j = 0; j < EXT_TAIL; j++)
            bits[j + 6] = tail[j];
        for (unsigned j = 0; j < ZOOM_BYTES; j++) {
            unsigned v = ext->model[slot][j];
            v = (v & 7) | ((v >> 1) & 56);
            bits[j * 6 / 8] |= v << (j * 6 % 8);
            bits[j * 6 / 8 + 1] |= v >> (8 - j * 6 % 8);
        }
    }
    init();
    unsigned before = S->live, live = 0;
    for (unsigned i = 0; i < 16 + SHIFT; i++) {
        unsigned shift = i * 21 % 8, pos = i * 21 / 8;
        Pulse r = get_row(i);
        if (save) {
            unsigned p = i == LOCAL && !enabled(i) ? clamp(S->saved_m, 20, 100) : r.p;
            unsigned v = !(mask & 1) ? 0 : (((p - 20) * 100 + r.n - 1) * 100 + r.h - 1) * 2 + enabled(i);
            for (unsigned j = 0; j < 4; j++)
                bits[pos + j] |= (v << shift) >> (8 * j);
            if (i != LOCAL) {
                unsigned z = mask & 2 ? zoom_index(r.z) : 15;
                zoom[i / 2] = i & 1 ? zoom[i / 2] | (z << 4) : z;
            }
        } else {
            if (mask & 1) {
                unsigned v = 0;
                for (unsigned j = 0; j < 4; j++)
                    v |= (unsigned)bits[pos + j] << (8 * j);
                v = ext ? (v >> shift) & 0x1fffff : 0;
                live |= (v & 1) << i;
                v >>= 1;
                r.h = v % 100 + 1;
                r.p = clamp(v / 10000 + 20, 20, 100);
                r.n = clamp(v / 100 % 100 + 1, 1, max_count(r.p, r.h));
                if (i == LOCAL) {
                    S->saved_m = r.p;
                    if (!(live & (1 << LOCAL)))
                        r.p = 255;
                }
            }
            if ((mask & 2) && i != LOCAL) {
                unsigned z = ext ? (zoom[i / 2] >> (i % 2 * 4)) & 15 : 0;
                // 15 means unsaved. Ignore corrupt 10..14 too, preserving the live row.
                if (z <= ZOOM_MAX) r.z = z;
            }
            if (i != LOCAL || (mask & 1))
                write_row(i, r.p, r.n, r.h, r.z);
        }
    }
    if (save) {
        bits[44] |= 0xa0;
        for (unsigned j = 0; j < SLOT_BYTES; j++)
            main[j] = bits[44 - j];
        for (unsigned j = 0; j < EXT_TAIL; j++)
            tail[j] = bits[j + 6];
        for (unsigned j = 0; j < ZOOM_BYTES; j++) {
            unsigned pos = j * 6 / 8;
            unsigned v = (bits[pos] | bits[pos + 1] << 8) >> (j * 6 % 8);
            ext->model[slot][j] = (v & 7) | ((v & 56) << 1);
        }
        ext->mask[slot] = mask & 3;
        CACHE->valid |= 1 << slot;
    } else if (mask & 1) {
        S->live = live;
        set_mask(S->live);
        // write_row already queued parameter changes. Include enable-only
        // changes, excluding LOCAL and untouched receivers on a shared channel.
        mark_group(before ^ S->live);
        if (!S->group_shoot) S->dirty = 65535;
        S->rev++;
    }
    return 8;
}
void preset_pack(uint8_t *ext, unsigned mask) { preset_rows((PresetExt *)ext, mask, 1); }
unsigned preset_action(unsigned action, unsigned mask) {
    if (action == 7)
        return multi() ? preset_rows(0, 3, 0) : preset_native(7, 0);
    unsigned status = preset_native(3, 0), slot = status & SLOT_MASK;
    if ((status & 32) || ((status & 8) && ((CACHE->slot[slot][0] >> 5) == 5) != multi()))
        return 32;
    if (!multi() || action == 6)
        return preset_native(action, action == 6 ? 0 : mask);
    mask &= 3;
    if (!mask)
        return 32;
    if (action == 2) {
        if (!preset_commit(mask | MULTI_SAVE))
            return 8;
        CACHE->loaded = 0; // Reload last committed slot after any write failure.
        preset_native(3, 0);
        return 32;
    }
    const uint8_t *main, *ext;
    if (!(status & 8) || preset_latest(&main, &ext) || !ext ||
        !(mask &= ((const PresetExt *)ext)->mask[slot]))
        return 32;
    return preset_rows((PresetExt *)ext, mask, 0);
}

extern void preset_clear_model(unsigned, unsigned);
void preset_clear_group(unsigned i, unsigned v) {
    if (!multi())
        preset_clear_model(i, v);
}
static void preset_caption(uint16_t *p) {
    unsigned parent = WORD(SCREEN + 0x64);
    unsigned root = parent ? child(parent, -1) : 0;
    unsigned attr = root ? WORD(root + 8) : 0;
    if (!attr || WORD(attr + 4) != 24 || !WORD(attr))
        return;
    unsigned model = child(root, 19);
    if (!model || (U(model + 28) & 1) || WORD(model + 20) != (298u << 16 | 320))
        return;
    // Stack the mode under the native slot status in the first header column.
    unsigned bg = p[3 * 480 + 90];
    for (int y = 0; y < 48; y++)
        for (int x = 8; x < 84; x++)
            p[y * 480 + x] = y < 27 ? p[(y + 9) * 480 + x] : bg;
    S->lcd = p;
    S->clip = 0;
    center(36, 36, multi() ? "Multi" : "Gr", 0, GREY);
    if (multi())
        for (int y = 298; y < 350; y++)
            for (int x = 320; x < 468; x++) {
                uint16_t *q = p + y * 480 + x;
                if (*q != bg)
                    *q = ((*q >> 7) & 15) * 0x841;
            }
}

// IRQ 88. RRIE is the one-shot ownership bit for the single display.
// A line match can never retire a buffer. Preserve unrelated error sources.
#define SRCR WORD(LTDC_BASE + LTDC_SRCR_OFF)
#define IER WORD(LTDC_BASE + LTDC_IER_OFF)
#define ISR WORD(LTDC_BASE + LTDC_ISR_OFF)
#define ICR WORD(LTDC_BASE + LTDC_ICR_OFF)
