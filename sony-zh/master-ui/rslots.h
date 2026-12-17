/* Retain the R two-record journal and checksums. The opaque 24-byte extension
   contains the first 8 triples. The main record carries the remaining 9,
   8 packed zoom bytes, a type marker and the original journal markers. */
static int mountedR(void) {
    unsigned brand = MEM8(0x200000bc);
    return brand >= 1 && brand <= 7 && brand != 6 && B10 <= 1 && MEM8(0x20000be3) == 1 &&
           MEM8(0x20000828) == 3 && MEM8(0x1000fdc3) == 1;
}
unsigned saveR(unsigned i, unsigned mask) {
    if (!M10)
        return NATIVE(unsigned (*)(unsigned, unsigned), 0x80a7ef8)(i, mask);
    if (i >= 8 || !(mask == 1 || mask == 3) || !mountedR())
        return 1;
    start10();
    uint8_t r[40];
    for (int j = 0; j < 51; j++) {
        uint8_t v = ((uint8_t *)W->p)[j];
        if (j % 3 == 2 && (Q->hidden >> (j / 3) & 1))
            v |= 128;
        if (j < 24)
            MEM8(0x1000fac0 + j) = v;
        else
            r[j - 24] = v;
    }
    for (int j = 0; j < 16; j++) {
        unsigned z = ((mask & 2) && (STATE->managed >> j & 1)) ? zoom_choice(j) : 15;
        if (!(j & 1))
            r[27 + j / 2] = z;
        else
            r[27 + j / 2] |= z << 4;
    }
    r[35] = 0x72;
    r[36] = 0x84 | mask;
    r[37] = 0x39;
    r[38] = 0xba;
    r[39] = 0xa5;
    return NATIVE(unsigned (*)(unsigned, void *, unsigned), 0x809ee9c)(i, r, 1);
}
unsigned applyR(unsigned i) {
    if (i >= 8 || !mountedR())
        return 1;
    uint8_t *r = (uint8_t *)(0x1000fde0 + 40 * i);
    if (r[38] != 0xba) {
        unsigned prev = MEM8(0x20000af9);
        if (M10)
            MEM8(0x20000af9) = prev & ~3;
        unsigned rc = gr_native(i, 1);
        if (rc)
            MEM8(0x20000af9) = prev;
        return rc;
    }
    if (!(MEM8(0x1000fdc6) >> i & 1) || r[39] != 0xa5 || r[37] != 0x39 || (r[36] & 253) != 0x85 ||
        (r[35] != 0x71 && r[35] != 0x72))
        return 1;
    Pulse t[17];
    unsigned hide = 0;
    for (int j = 0; j < 51; j++)
        ((uint8_t *)t)[j] = j < 24 ? MEM8(0x1000fa00 + i * 24 + j) : r[j - 24];
    for (int j = 0; j < 17; j++) {
        if (r[35] == 0x72 && t[j].hz & 128) {
            if (!(t[j].power & 128))
                return 1;
            hide |= 1u << j;
            t[j].hz &= 127;
        }
        unsigned p = t[j].power & 127;
        if (p < 20 || p > 100 || !t[j].count || t[j].count > 100 || !t[j].hz || t[j].hz > 100)
            return 1;
        limit10(t + j);
        if (j < 16) {
            int z = r[27 + j / 2] >> ((j & 1) * 4) & 15;
            if (z > 9 && z != 15)
                return 1;
        }
    }
    for (int j = 0; j < 17; j++)
        W->p[j] = t[j];
    if (r[36] & 2) {
        STATE->managed = 0;
        for (int j = 0; j < 16; j++) {
            unsigned z = r[27 + j / 2] >> ((j & 1) * 4) & 15;
            STATE->sent[j] = 0;
            STATE->zoom[j] = z == 15 ? 0 : z;
            if (z != 15)
                STATE->managed |= 1u << j;
        }
    }
    W->ready = W->sel = 1;
    W->press = W->key = W->focus = W->panel = 0;
    W->dirty = 65535;
    EX10(7) = 0;
    MEM8(0x20000af9) = (MEM8(0x20000af9) & ~3) | 2;
    hide_groups(hide);
    refresh();
    return 0;
}
unsigned clearR(void) {
    if (!M10)
        return NATIVE(unsigned (*)(void), 0x80a302c)();
    if (!mountedR())
        return 1;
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
    refresh();
    return 0;
}
