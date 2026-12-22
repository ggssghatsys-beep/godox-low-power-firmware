/* V100 Multi/Gr RF queue, channel tracking, and strobe drain. */
static __attribute__((noinline)) void init(void) {
    if (S->started)
        return;
    S->live = get_mask();
    S->sel = row_id(0);
    unsigned p = clamp(U(POWER), 20, 100), h = clamp(U(HZ), 1, 100),
             n = clamp(U(COUNT), 1, max_count(p, h));
    for (int i = 0; i < 16; i++) {
        Pulse *r = S->row + i;
        r->p = p;
        r->n = n;
        r->h = h;
        r->z = 0;
    }
    S->started = 1;
}
static __attribute__((noinline)) void arm(void) {
    track_channel();
    if (!shoot_all()) {
        S->dirty = 65535;
        S->mode = 1;
    } else
        S->mode = 0;
    S->channel = ident();
    S->active = 1;
    // Input polling can abandon Multi before the OEM return sync runs.
    S->return_sync = 1;
}
static __attribute__((noinline)) void restore_row(void) {
    if (S->down > 1) {
        unsigned row = child(WORD(GR_LIST), S->down - 2);
        if (row)
            U(row + 28) |= 2;
        S->down = 1;
    }
}
static __attribute__((noinline)) void abandon(void) {
    if (!S->active && !S->owned && !S->page && !S->field && !S->menu && !S->down && !S->key && !TRAVEL->ring_init)
        return;
    restore_row();
    back();
    S->page = S->field = S->down = S->key = S->active = S->menu = 0;
    S->owned = 0;
    if (TRAVEL->ring_init) {
        unsigned l = WORD(GR_LIST), a;
        if (l && lv_parent(l) == WORD(SCREEN + 0x68) && (a = lv_attr(l))) {
            int sy = lv_scroll_y(a);
            if (sy) {
                scroll_by(l, 0, -sy, 0);
                invalid(l);
            }
            TRAVEL->ring_init = 0;
        }
    }
    unsigned p = WORD(GROUP - 12);
    if (p)
        *(volatile uint32_t *)(p + 0x20) = *(volatile uint32_t *)(p + 0x24) = *(volatile uint32_t *)(p + 0x30) = 0;
    TRAVEL->clip_top = 0;
}
/* Suppress OEM shared power/count/rate and group zoom only during sender Multi.
   Our native adapter enters the original A9 writer at the busy test. */
void filter_old(int slot, unsigned cmd, unsigned val) {
    if (multi() && (cmd == RF_MODE || cmd == RF_ZOOM || (cmd >= RF_POWER && cmd <= RF_HZ)))
        return;
    tx_native(slot, cmd, val);
}
static __attribute__((noinline)) int eligible(void) { return multi() && ident() == S->channel && !(U(RF_BUSY_ADDR) & 128); }
static __attribute__((noinline)) void drain(int budget) {
    if (S->lock)
        return;
    init();
    track_channel();
    if (!S->active || U(LEGACY + 6) != 1)
        arm();
    int head = clamp(U(HEAD) & 15, 1, ZOOM_MAX);
    if (S->head != head) {
        S->head = head;
        if (!shoot_all())
            for (int i = 0; i < 16; i++)
                if (!zoom_index(S->row[i].z))
                    S->dirty |= S->live & 1u << i;
    }
    if (shoot_all()) {
        S->mode = 0;
        S->dirty &= S->owned;
    }
    S->lock = 1;
    if (S->mode && eligible()) {
        tx_native(80, RF_MODE, 2);
        delay(500);
        if (eligible() && U(LEGACY + 6) == 1 && (U(LEGACY + 7) & 1))
            S->mode = 0;
    }
    while (budget-- > 0 && !S->mode && S->dirty && eligible()) {
        int i = __builtin_ctz(S->dirty), bit = 1 << i, slot = ((i + 10) & 15) - 10 + SHIFT;
        Pulse q = S->row[i];
        int live = S->live & bit & (S->selected ? S->selected : ~0u);
        unsigned rev = S->rev;
        unsigned char val[] = {live ? q.p : 255, q.n, q.h, focal[zoom_index(q.z) ? q.z : head]};
        tx_native(slot, RF_MODE, 2);
        delay(500);
        for (int j = 0; j < (live ? 4 : 1); j++) {
            if (!eligible())
                goto done;
            tx_native(slot, j == 3 ? RF_ZOOM : RF_POWER + j, val[j]);
            delay(500);
        }
        if (eligible() && S->rev == rev && U(LEGACY + 10 + ((i + 10) & 15)) == val[0])
            S->dirty &= ~bit;
        else
            break;
    }
done:
    S->lock = 0;
}
void service(unsigned full) {
    if (!multi()) {
        abandon();
        legacy_poll(full);
        return;
    }
    if (full)
        arm();
    drain(full ? 16 : 1);
}
// A full native sync also broadcasts both D5 settings. Keep the normal
// Gr and single-shooter paths, including the original role check.
extern void native_full_sync(void);
void full_sync(void) {
    if (U(ROLE) != 3) return;
    if (multi() && shoot_all()) {
        service(1);
        return;
    }
    if (!multi() && S->return_sync) {
        S->return_sync = 0;
        if (shoot_all()) {
            abandon();
            return;
        }
    }
    native_full_sync();
}
unsigned gate(void) {
    if (!multi()) {
        abandon();
        return legacy_gate();
    }
    unsigned id = ident();
    drain(16);
    return eligible() && id == ident() && !S->lock && !S->mode && !S->dirty;
}
extern unsigned native_anim_get(unsigned obj, unsigned callback);
extern void native_scroll_y(unsigned, int, int), native_anim_del(unsigned, unsigned);
static int in_zoom(void);
// The timer has cleared its pending flag. Keep native snapping for Gr and Zoom.
void snap_y(unsigned l, int y, int anim) {
    if (!multi() || in_zoom())
        native_scroll_y(l, y, anim);
}
// LCSR holds -scroll.y. Bypass the finite scroll_to_y clamp at the ring seam.
void restore_y(unsigned l, int y, int anim) {
    unsigned attr = WORD(l + 8);
    if (multi() || !attr || WORD(attr + 4) != 16 + SHIFT) {
        native_scroll_y(l, y, anim);
        return;
    }
    int span = (16 + SHIFT) * ROW_STEP;
    y %= span;
    if (y < 0)
        y += span;
    native_anim_del(l, SCROLL_Y_CB); // Focus can animate even when the delta is zero.
    scroll_by(l, 0, -y - *(volatile int16_t *)(attr + 18), 0);
}
// Zero-heap circular roller matching iT32's placeRows() geometry.
