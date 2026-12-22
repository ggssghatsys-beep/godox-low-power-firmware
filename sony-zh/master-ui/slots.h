/* Ordinary iT32 uses 25 main bytes and a checked 21-byte continuation.
   17 x 21 bits in 45 bytes. Byte 24 is invalid in a Gr modes word. */
typedef uint8_t U;
#define CALL(a) NATIVE(unsigned (*)(), a)
#define R32(a) (*(volatile unsigned *)(a))
static U *root6(unsigned i) {
    return SLOT_REC(i);
}
int aux_multi(unsigned i, U *r, U *dst) {
    if (!r[34] || r[34] > 31)
        return 0;
    U *p = (U *)(0x800b010 + 48 * (r[34] - 1));
    unsigned h = CALL(0x80a84dc)(p, 44);
    if (h == ~0u)
        h--;
    if (R32(p) != (0x53540200 | i) || p[43] != 0x5c || R32(p + 44) != h)
        return 0;
    for (int j = 0; j < 4; j++)
        if (p[44 + j] != r[35 + j])
            return 0;
    for (int j = 0; j < 21; j++)
        dst[j] = p[j + 4];
    return 1;
}
static int is6(unsigned i) {
    if (i >= 8)
        return 0;
    U *r = root6(i);
    return (MEM8(0x1000fdc6) >> i & 1) && r[39] == 165 && r[24] == 0xba && (r[33] & 253) == 0xd5;
}
// A hidden row is OFF but retains the last values for re-enabling. Rank
// the valid (Hz, count) pairs within each raw level. The largest bucket
// has 4650 pairs. All 81 buckets fit above the legacy 1620000 values.
static unsigned hidden6(unsigned raw, unsigned hz, unsigned count, int encode, Pulse *out) {
    unsigned n = 0;
    for (unsigned i = 1; i <= 100; i++) {
        if (encode && i == hz)
            return 1620000 + (raw - 20) * 4650 + n + count - 1;
        unsigned cap = (unsigned)ceiling((int)raw, (int)i);
        if (!encode && count < n + cap) {
            out->power = (uint8_t)(raw | 128);
            out->count = (uint8_t)(count - n + 1);
            out->hz = (uint8_t)i;
            return 1;
        }
        n += cap;
    }
    return 0;
}
static int decode6(unsigned i, int apply) {
    U *r = root6(i), x[46];
    Pulse t[17];
    unsigned hide = 0;
    if (!aux_multi(i, r, x + 24))
        return 0;
    for (int j = 0; j < 24; j++)
        x[j] = r[j];
    x[45] = 0;
    for (int j = 0; j < 17; j++) {
        unsigned k = j * 21, off = k >> 3, v;
        __builtin_memcpy(&v, x + off, 4);
        v = v >> (k & 7) & 2097151;
        if (v >= 1620000) {
            v -= 1620000;
            if (v >= 81 * 4650 || !hidden6(20 + v / 4650, 0, v % 4650, 0, t + j))
                return 0;
            hide |= 1u << j;
            continue;
        }
        t[j].hz = v % 100 + 1;
        v /= 100;
        t[j].count = v % 100 + 1;
        v /= 100;
        if (v >= 162)
            return 0;
        t[j].power = v >= 81 ? v + 67 : v + 20;
        limit10(t + j);
    }
    for (int j = 0; j < 16; j++) {
        if (!zpack_valid(zpack_get(r + 25, j)))
            return 0;
    }
    if (apply) {
        multi_apply_state(t, r + 25, r[33] & 2, hide);
        invalidate(top_layer());
    }
    return r[33] & 3;
}
unsigned fields6(unsigned i) {
    if (!MEM8(0x1000fdc3))
        CALL(0x80a8332)();
    if (is6(i))
        return decode6(i, 0);
    return gr_native(i, 0);
}
unsigned apply6(unsigned i) {
    if (!fields6(i))
        return 1;
    if (is6(i))
        return !decode6(i, 1);
    return apply_gr_fallback(i);
}
unsigned save6(unsigned i, unsigned mask) {
    if (!M10)
        return CALL(0x8094630)(i, mask);
    if (i >= 8 || (mask != 1 && mask != 3) || !CALL(0x809479a)())
        return 1;
    start10();
    U x[46], r[40];
    for (int j = 0; j < 46; j++)
        x[j] = 0;
    for (int j = 0; j < 17; j++) {
        Pulse p = W->p[j];
        limit10(&p);
        unsigned v = ((p.power & 127) - 20 + (p.power & 128 ? 81 : 0)) * 10000 +
                     (p.count - 1) * 100 + p.hz - 1;
        if (Q->hidden >> j & 1)
            v = hidden6(p.power & 127, p.hz, p.count, 1, 0);
        unsigned k = j * 21, off = k >> 3, w;
        __builtin_memcpy(&w, x + off, 4);
        w |= v << (k & 7);
        __builtin_memcpy(x + off, &w, 4);
    }
    for (int j = 0; j < 40; j++)
        r[j] = j < 24 ? x[j] : 0;
    r[24] = 0xba;
    r[33] = 0xd4 | mask;
    r[39] = 165;
    if (mask & 2)
        for (int j = 0; j < 16; j++)
            zpack_set(r + 25, j, (STATE->managed >> j & 1) ? zoom_choice(j) : 15);
    if (MEM8(0x1000fdc4) > 29 && CALL(0x8094246)(R32(0x1000fd3c) >> 21 & 7, 1))
        return 1;
    return CALL(0x8094832)(i, r, x + 24);
}
unsigned clear6(void) {
    if (!M10)
        return CALL(0x809506c)();
    if (SCENE != 1 || RADIO_MODE != 3 || B10 > 1)
        return 1;
    multi_clear_state();
    invalidate(top_layer());
    return 0;
}
