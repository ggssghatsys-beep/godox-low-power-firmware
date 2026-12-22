/* Retain the R two-record journal and checksums. The opaque 24-byte extension
   contains the first 8 triples. The main record carries the remaining 9,
   8 packed zoom bytes, a type marker and the original journal markers. */
static int mountedR(void) {
    return brand_ok(BRAND) && B10 <= 1 && SCENE == 1 &&
           RADIO_MODE == 3 && MEM8(0x1000fdc3) == 1;
}
unsigned saveR(unsigned i, unsigned mask) {
    if (!M10)
        return NATIVE(unsigned (*)(unsigned, unsigned), 0x80a7ef8)(i, mask);
    if (i >= 8 || !(mask == 1 || mask == 3) || !mountedR())
        return 1;
    start10();
    uint8_t r[40];
    unsigned hide = Q->hidden;
    const uint8_t *src = (const uint8_t *)W->p;
    for (int g = 0; g < 8; g++) {
        int j = g * 3;
        MEM8(0x1000fac0 + j) = src[j];
        MEM8(0x1000fac0 + j + 1) = src[j + 1];
        MEM8(0x1000fac0 + j + 2) = src[j + 2] | (hide >> g & 1 ? 128 : 0);
    }
    for (int g = 8; g < 17; g++) {
        int j = g * 3, d = j - 24;
        r[d] = src[j];
        r[d + 1] = src[j + 1];
        r[d + 2] = src[j + 2] | (hide >> g & 1 ? 128 : 0);
    }
    unsigned managed = (mask & 2) ? STATE->managed : 0;
    for (int k = 0; k < 8; k++) {
        int j = k * 2;
        unsigned lo = (managed >> j & 1) ? zoom_choice(j) : 15;
        unsigned hi = (managed >> (j + 1) & 1) ? zoom_choice(j + 1) : 15;
        r[27 + k] = (uint8_t)(lo | (hi << 4));
    }
    r[35] = 0x72;
    uint32_t hdr = 0xa5ba3984u | mask;
    __builtin_memcpy(r + 36, &hdr, 4);
    return NATIVE(unsigned (*)(unsigned, void *, unsigned), 0x809ee9c)(i, r, 1);
}
unsigned applyR(unsigned i) {
    if (i >= 8 || !mountedR())
        return 1;
    uint8_t *r = SLOT_REC(i);
    if (r[38] != 0xba)
        return apply_gr_fallback(i);
    if (!(SLOT_PACKED_MASK >> i & 1) || r[39] != 0xa5 || r[37] != 0x39 || (r[36] & 253) != 0x85 ||
        (r[35] != 0x71 && r[35] != 0x72))
        return 1;
    Pulse t[17];
    unsigned hide = 0;
    int has_hide = r[35] == 0x72;
    for (int j = 0; j < 16; j++)
        if (!zpack_valid(zpack_get(r + 27, j)))
            return 1;
    for (int j = 0; j < 17; j++) {
        const volatile uint8_t *src = j < 8 ? (const volatile uint8_t *)(0x1000fa00 + i * 24 + j * 3)
                                            : (const volatile uint8_t *)(r + j * 3 - 24);
        t[j].power = src[0];
        t[j].count = src[1];
        t[j].hz = src[2];
        if (has_hide && (t[j].hz & 128)) {
            if (!(t[j].power & 128))
                return 1;
            hide |= 1u << j;
            t[j].hz &= 127;
        }
        unsigned p = t[j].power & 127;
        if (p < 20 || p > 100 || !t[j].count || t[j].count > 100 || !t[j].hz || t[j].hz > 100)
            return 1;
        limit10(t + j);
    }
    multi_apply_state(t, r + 27, r[36] & 2, hide);
    refresh();
    return 0;
}
unsigned clearR(void) {
    if (!M10)
        return NATIVE(unsigned (*)(void), 0x80a302c)();
    if (!mountedR())
        return 1;
    multi_clear_state();
    refresh();
    return 0;
}
