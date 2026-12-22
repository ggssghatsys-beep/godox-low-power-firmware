/* iT32 / iT32R Gr mode, local Multi power/test-fire, and master row positioning. */
static __attribute__((noinline)) int power_header(void) {
    return !STATE->page && !Q->quick && !overlay() && (!M10 || !W->panel) && master_ready();
}
// The native Multi formatter leaves the last number on screen for 0xff.
// Use the actual local/RX power slot and keep the two remembered values separate.
static __attribute__((noinline)) int local_multi_ready(void) {
    unsigned role = SCENE;
    unsigned field = LOCAL_FIELD;
    return (field == 0 || field == 3 || field == 4) && !PTR(0x20001e98) &&
           M10 && !STATE->page && !DRAWER && input_clear() &&
           ((role == 0 && RADIO_MODE == 0) || (role == 2 && RADIO_MODE == 4));
}
static __attribute__((noinline)) uint8_t *local_object(unsigned field) {
    unsigned base = SCENE ? 0x20001ba8 : 0x20001968;
    return PTR(base + (field == 4 ? 0x24 : field == 3 ? 0x30 : 0));
}
static uint8_t *local_pulse(void) {
    if (!local_multi_ready())
        return 0;
    unsigned role = SCENE;
    unsigned slot = role ? MEM8(0x20000b3b) : 0;
    return slot <= 16 ? (uint8_t *)(0x1000ff34 + slot) : 0;
}
void multi_test_fire(void) {
    unsigned role = RADIO_MODE;
    if (role == 3) {
        unsigned s = MEM8(0x200000c8);
        if (s > 16 || !MEM8(0x20000b3c + s) || PULSE_SLOT(s) == 255)
            return;
    } else if (role == 4) {
        // The native dispatcher already checked ready and stop. Recheck OFF
        // on the receiving group in case it changed since the first pulse.
        unsigned slot = MEM8(0x20000b3b);
        if (slot > 16 || PULSE_SLOT(slot) == 255)
            return;
    }
    NATIVE(void (*)(void), 0x8020ef4)();
}
_Static_assert(offsetof(State, power_tap_focus) == 55, "Test7 power tap ABI");
#define GR_SET_TICKS W->gr_set_ticks
static __attribute__((noinline)) int gr_mode_ready(void) {
    unsigned role = SCENE;
    return !M10 && !STATE->page && !DRAWER && popups_clear() &&
           !LOCK_FLAG && !POPUP_FLAG &&
           ((role == 0 && B10) || (role == 1 && gr_live()) || (role == 2 && RADIO_MODE <= 2));
}
static __attribute__((noinline)) unsigned gr_row_at(int y) {
    void **rows = gr_rows();
    if (!rows) return 255;
    for (unsigned i = 0; i < 16 + B10; i++) {
        uint8_t *row = rows[i];
        if (!row) continue;
        Area *a = (Area *)(row + 20);
        if (y >= a->y1 && y <= a->y2) return i + 1 - B10;
    }
    return 255;
}
static __attribute__((noinline)) unsigned gr_focused_group(void) {
    if (!SCENE) return 0;
    if (SCENE == 1) {
        void **rows = gr_rows(), *foc = drawer_focus();
        if (rows && foc) for (unsigned i = 0; i < 16 + B10; i++)
            if (rows[i] == foc) return i + 1 - B10;
    }
    return MEM8(0x20000b18);
}
static __attribute__((noinline)) void cycle_gr_mode(unsigned g) {
    if (g > 16 || B10 > 1 || (g == 0 && !B10))
        return;
    if (Q->hidden >> g & 1) return;
    unsigned cur = *gr_mode(g);
    set_mode(g, cur == GR_OFF ? GR_TTL : cur == GR_TTL ? GR_MANUAL : GR_OFF);
    it_refresh_local();
    refresh();
}
static __attribute__((noinline)) void toggle_local_off(uint8_t *cell) {
    uint8_t *saved = &Q->saved[SCENE == 2];
    if (*cell == 255)
        *cell = bound(*saved, 20, active_cap());
    else {
        *saved = *cell;
        *cell = 255;
    }
    it_refresh_local();
    refresh();
}
unsigned pulse_step(unsigned down, unsigned p);
// The numeric containers are touch targets on the shoe, but only the RX
// skin supplies an encoder border. Use LV_STATE_FOCUS_KEY on both skins.
static __attribute__((noinline)) void local_input(int delta, int down) {
    unsigned field = LOCAL_FIELD;
    void *group = LVGL_GROUP;
    uint8_t *p = local_pulse();
    if (!group || !p || !local_object(0)) return;
    if (down && !W->key) {
        W->key = 1;
        STATE->set_tick = lv_tick_get();
    } else if (W->key == 1 && (uint16_t)(lv_tick_get() - STATE->set_tick) >= 450) {
        W->key = 2;
        if (!field) toggle_local_off(p);
    }
    if (!down) {
        if (W->key == 1) field = !field ? 4 : field == 4 ? 3 : 0;
        W->key = 0;
    }
    uint8_t *target = local_object(field);
    if (!target) return;
    if (drawer_focus() != target || !it_editing(group) ||
        !(MEM8(target + 32) & 4)) {
        NATIVE(void (*)(void *, int), 0x80483ec)(group, 0);
        if (drawer_focus() != target) {
            NATIVE(void (*)(void *, void *), 0x8048330)(group, target);
            it_focus(target);
        }
        NATIVE(void (*)(void *, int), 0x80486f4)(group, 1);
        if (!SCENE) {
            it_set_style(target, 0x30, 65535, 4);
            it_set_style(target, 0x32, 2, 4);
        }
        native_highlight(target);
        LOCAL_FIELD = field;
        refresh();
    }
    if (!delta || down || (MEM8(0x2000009d) & 16) || (MEM8(0x200000a6) & 2)) return;
    // Same detent sign as Multi TX. Native numeric handlers own the 1/5/10
    // increments. The native limiter also updates the active RX slot.
    for (int i = magnitude(bound(delta, -7, 7)); i; --i) {
        if (!field) *p = pulse_step(delta > 0, *p);
        else if (delta > 0) NATIVE(void (*)(int,int,int), 0x8014982)(0, SCENE, 0);
        else NATIVE(void (*)(void), 0x801d860)();
        NATIVE(void (*)(void), 0x8020df0)();
    }
    it_refresh_local();
    refresh();
}
static __attribute__((noinline)) void master_position(void) {
    if (!master_ready()) {
        Q->root = 0;
        return;
    }
    Hidden *h = HIDDEN;
    if (h->cold) start10();
    if (M10) {
        Q->root = 0;
        if (W->ready && !W->panel && !Q->quick &&
            (h->multi_last_sel >= 17 || !(Q->hidden >> h->multi_last_sel & 1)))
            h->multi_last_sel = W->sel;
    } else if (!gr_live()) Q->root = 0;
    else if (Q->root != GR_ROOT) gr_layout(0);
    else if (Q->root && !Q->quick && !STATE->page) {
        unsigned g = gr_focused_group(), top = gr_row_at(65);
        if (top >= 17) return;
        if (g != top && g != gr_row_at(136)) g = top;
        if (h->gr_last_focus < 17 && (Q->hidden >> h->gr_last_focus & 1) && g == h->fallback)
            return;
        h->gr_last_focus = g;
        h->gr_top = top;
    }
}
