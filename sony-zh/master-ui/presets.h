/* Gr storage passes through the existing journal, including its continuation
 * hash. OFF rows may carry the reserved value 129 (the UI writes 0..100).
 * Power-less records instead use three bytes outside the active fields. */
static unsigned power_pos(unsigned g, int packed) {
    unsigned j = g == 0 ? 4 : g <= 4 ? g - 1 : g;
    return packed ? (j < 5 ? j : j + 5) : (j < 5 ? 3 * j + 1 : 2 * j + 6);
}
static void mark_gr(uint8_t *r, int packed, unsigned fields) {
    if (fields & 1) {
        for (int j = 0; j < 17; j++)
            if (Q->hidden >> j & 1)
                r[power_pos(j, packed)] = 129;
    } else if (Q->hidden) {
        r[21] = Q->hidden;
        r[22] = Q->hidden >> 8;
        r[23] = 0x68 | (Q->hidden >> 16);
    }
}
static int stored_off(uint8_t *r, int packed, int g) {
    if (!packed)
        return r[power_pos(g, 0) - 1] == 2;
    unsigned mode = r[22] | r[23] << 8 | r[24] << 16;
    if (g >= 5)
        return mode >> (g + 5) & 1;
    return ((mode >> (g ? 2 * (g - 1) : 8)) & 3) == 2;
}
static unsigned read_gr(uint8_t *r, int packed, unsigned fields) {
    unsigned hide = 0;
    if (fields & 1) {
        for (int g = 0; g < 17; g++)
            if (r[power_pos(g, packed)] == 129 && stored_off(r, packed, g))
                hide |= 1u << g;
    } else if ((r[23] & 254) == 0x68)
        hide = r[21] | (r[22] << 8) | ((r[23] & 1) << 16);
    return hide;
}
#if IS_R
unsigned storeR(unsigned i, uint8_t *r, unsigned packed) {
    mark_gr(r, 1, r[36]);
    return NATIVE(unsigned (*)(unsigned, void *, unsigned), 0x809ee9c)(i, r, packed);
}
#else
// The native deduplication compares only expanded settings. Retain its
// fast path when both the field values and the visibility mask match.
unsigned compare6(unsigned i, void *buf) {
    unsigned mask = NATIVE(unsigned (*)(unsigned, void *), 0x809446c)(i, buf);
    if (!mask || i >= 8)
        return mask;
    uint8_t *r = (uint8_t *)(0x1000fde0 + 40 * i);
    int packed = MEM8(0x1000fdc6) >> i & 1;
    return read_gr(r, packed, mask) == Q->hidden ? mask : 0;
}
unsigned storeMain(unsigned i, uint8_t *r, unsigned packed) {
    mark_gr(r, packed, packed ? (r[33] ? r[33] & 7 : 3) : 1);
    return NATIVE(unsigned (*)(unsigned, void *, unsigned), 0x809ff48)(i, r, packed);
}
unsigned storeAux(unsigned i, uint8_t *r, void *aux) {
    mark_gr(r, 1, 5);
    return NATIVE(unsigned (*)(unsigned, void *, void *), 0x8094832)(i, r, aux);
}
#endif
static unsigned gr_native(unsigned i, int apply) {
    if (i >= 8)
        return apply;
    uint8_t *r = (uint8_t *)(0x1000fde0 + 40 * i);
    int packed = MEM8(0x1000fdc6) >> i & 1;
    unsigned fields = packed ? (IS_R ? r[36] : r[33] ? r[33] & 7 : 3) : 1;
    unsigned hide = read_gr(r, packed, fields);
    int partial = !(fields & 1) && hide;
    if (partial)
        r[21] = r[22] = r[23] = 0;
    unsigned rc =
        NATIVE(unsigned (*)(unsigned), apply ? (IS_R ? 0x80a9372 : 0x80948bc) : 0x8094436)(i);
    if (partial) {
        r[21] = hide;
        r[22] = hide >> 8;
        r[23] = 0x68 | (hide >> 16);
    }
    if (apply && !rc)
        hide_groups(hide, 1);
    return rc;
}
static __attribute__((noinline)) void multi_apply_state(const Pulse *t, const uint8_t *zpack,
                                                        int has_zoom, unsigned hide) {
    for (int j = 0; j < 17; j++)
        W->p[j] = t[j];
    if (has_zoom) {
        STATE->managed = 0;
        for (int j = 0; j < 16; j++) {
            unsigned z = zpack[j / 2] >> (4 * (j & 1)) & 15;
            STATE->zoom[j] = z == 15 ? 0 : z;
            STATE->sent[j] = 0;
            if (z != 15)
                STATE->managed |= 1u << j;
        }
    }
    W->ready = W->sel = 1;
    W->press = W->key = W->focus = W->panel = 0;
    W->dirty = 65535;
    EX10(7) = 0;
    MEM8(0x20000af9) = (MEM8(0x20000af9) & ~3) | 2;
    hide_groups(hide, 1);
}
static __attribute__((noinline)) void multi_clear_state(void) {
    start10();
    for (int j = 0; j < 17; j++)
        W->p[j].power |= 128;
    STATE->managed = 0;
    for (int j = 0; j < 16; j++) {
        STATE->zoom[j] = 0;
        STATE->sent[j] = 0;
    }
    W->ready = 1;
    W->dirty = 65535;
    W->panel = W->focus = W->press = W->key = 0;
    EX10(7) = 0;
}
static __attribute__((noinline)) unsigned apply_gr_fallback(unsigned i) {
    uint8_t prev = MEM8(0x20000af9);
    if (M10)
        MEM8(0x20000af9) = prev & ~3;
    unsigned rc = gr_native(i, 1);
    if (rc)
        MEM8(0x20000af9) = prev;
    return rc;
}
