/* iT32 / iT32R Nikon Z6III 0xB0 16-group wireless telemetry sync. */
extern void native_b0_post(void);
extern unsigned it_nikon_fec(unsigned);

static unsigned z63_map_mode(unsigned m) {
    static const uint8_t map[8] = {2, 0, 1, 0, 1, 255, 1, 255};
    return m < 7 ? map[m] : 255;
}

static uint8_t z63_deci(uint8_t v, int raw, int cap) {
    int d = raw ? (int)v : third_to_deci((v + 1) >> 1);
    return (uint8_t)bound(d, 0, raw ? 100 : cap);
}

void z63_b0_apply(void) {
    volatile uint8_t *p = (volatile uint8_t *)0x20001469;
    int active = BRAND == 2 && (p[0] & 0x40);
    uint8_t tag = p[11], id = p[12], mval = p[13], flags = p[14];
    if (active) {
        p[0] &= (uint8_t)~0x40;
        if (tag < 0x80) {
            if (tag >= 1 && tag <= 32) RF_CH = tag;
            if (id <= 99) RF_ID = id;
            if (flags & 0x80) RADIO_MODE = 3;
            if (flags & 0x20) THIRDS = (uint8_t)((flags >> 6) & 1u);
        }
    }
    native_b0_post();
    if (!active) return;
    int cap = active_cap();
    if (tag >= 0x81 && tag <= 0x83) {
        int raw = (id & 0x20) != 0;
        int base = 5 * (tag - 0x80);
        int cnt = tag == 0x83 ? 2 : 5;
        for (int k = 0; k < cnt; k++) {
            unsigned m = z63_map_mode(p[13 + 2 * k] & 0x0f);
            if (m > 2) continue;
            if (m == 0) m = 1;
            int g = base + k;
            volatile uint8_t *cell = gr_mode(g);
            cell[0] = (uint8_t)m;
            if (m == 1)
                cell[1] = z63_deci(p[14 + 2 * k], raw, cap);
            EXT_DIRTY_MASK |= (uint16_t)(1u << (g - 5));
        }
        it_refresh_local();
        refresh();
        return;
    }
    int raw = (flags & 0x20) != 0;
    unsigned mm = z63_map_mode(flags & 0x0f);
    if (!(flags & 0x80) && mm <= 1) {
        MEM8(0x20000af9) = (uint8_t)((MEM8(0x20000af9) & ~3u) | mm);
        if (mm == 1)
            MEM8(0x1000ff20) = z63_deci(mval, raw, cap);
        else
            MEM8(0x20000b26) = (uint8_t)it_nikon_fec(mval);
    }
    int b10 = B10;
    for (int g = b10 == 1 ? 0 : 1; g <= 4; g++) {
        unsigned m = g ? z63_map_mode(p[13 + 2 * g] & 0x0f) : mm;
        if (m > 2) continue;
        int j = g + b10 - 1;
        uint8_t v = g ? p[14 + 2 * g] : mval;
        MEM8(0x20000afa + j) = MEM8(0x1000ffc0 + 6 * j) = (uint8_t)m;
        if (m == 1) {
            uint8_t deci = z63_deci(v, raw, cap);
            MEM8(0x1000ff20 + j) = MEM8(0x1000ffc1 + 6 * j) = deci;
            MEM8(0x1000ffc3 + 6 * j) |= 0xC0;
        } else if (m == 0) {
            uint8_t fec = (uint8_t)it_nikon_fec(v);
            MEM8(0x20000b26 + j) = MEM8(0x1000ffc2 + 6 * j) = fec;
            MEM8(0x1000ffc3 + 6 * j) |= 0xC0;
        } else {
            MEM8(0x1000ffc3 + 6 * j) &= (uint8_t)~0x40;
        }
    }
    it_refresh_local();
    refresh();
}
