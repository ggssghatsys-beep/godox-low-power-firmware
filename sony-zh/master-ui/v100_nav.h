/* V100 ring scroll, navigation, zoom, and LVGL child draw hook. */
static __attribute__((noinline)) void shift_scroll_anim(unsigned l, int dy) {
    unsigned anim = native_anim_get(l, SCROLL_Y_CB);
    if (anim) {
        WORD(anim + 32) += dy;
        WORD(anim + 36) += dy;
        WORD(anim + 40) += dy;
    }
}
static __attribute__((noinline)) void gr_place_rows(unsigned l, int wrap) {
    unsigned attr = l ? WORD(l + 8) : 0;
    if (!attr)
        return;
    int n = 16 + SHIFT, span = n * ROW_STEP;
    if (WORD(attr + 4) != (unsigned)n)
        return;
    int pos = *(volatile int16_t *)(attr + 18);
    unsigned *rows = (unsigned *)WORD(attr);
    if (!rows)
        return;
    if (abs1(pos) > 4 * span) {
        // LVGL animates absolute Y. Rebase start/current/end together with
        // scroll.y by whole turns, leaving timing, focus and visible rows intact.
        int shift = pos / span * span;
        shift_scroll_anim(l, -shift);
        pos -= shift;
        *(volatile int16_t *)(attr + 18) = pos;
    }
    for (int i = 0; i < n; i++) {
        unsigned row = rows[i];
        if (!row)
            continue;
        int off = pos + i * ROW_STEP;
        if (wrap) {
            off = (off + ROW_STEP - 1) % span;
            off += (off < 0 ? span : 0) - (ROW_STEP - 1);
        }
        int target_y1 = LIST_TOP + off;
        volatile int16_t *y1_p = (volatile int16_t *)(row + 22);
        volatile int16_t *y2_p = (volatile int16_t *)(row + 26);
        int dy = target_y1 - *y1_p;
        if (!dy)
            continue;
        *y1_p += dy;
        *y2_p += dy;
        move_children_by(row, 0, dy, 0);
    }
}
static void rebase_scroll(unsigned l, int dy) {
    shift_scroll_anim(l, dy);
    scroll_by(l, 0, dy, 0);
}
static __attribute__((noinline)) void sync_ring(int recenter) {
    unsigned l = WORD(GR_LIST), a;
    if (!l || lv_parent(l) != WORD(SCREEN + 0x68) || !(a = lv_attr(l)))
        return;
    if (S->page == LINK || lv_child_cnt(a) != 16 + SHIFT)
        return;
    int n = 16 + SHIFT, span = n * ROW_STEP, mid = -((n - 3) / 2) * ROW_STEP;
    volatile int16_t *sy_p = (volatile int16_t *)(a + 18);
    // Rebase both the hidden native rows and any throw by whole turns.
    if (TRAVEL->ring_init != 1 || abs1(*sy_p) > 4 * span)
        gr_place_rows(l, 0);
    int sy = *sy_p;
    if (TRAVEL->ring_init != 1) {
        rebase_scroll(l, mid - sy);
        TRAVEL->last_sy = *sy_p;
        TRAVEL->ring_init = 1;
        return;
    }
    int delta = TRAVEL->last_sy - sy;
    if (delta) {
        int pos = ((int)S->top * ROW_STEP + S->offset + delta) % span;
        if (pos < 0)
            pos += span;
        S->top = pos / ROW_STEP;
        S->offset = pos % ROW_STEP;
        TRAVEL->last_sy = sy;
    }
    // Only recenter near the actual outer edge (within 0.5 row) so LVGL scroll-throw
    // keeps full silky momentum across the ring instead of snapping mid-flick.
    if (recenter && (sy > -HALF_ROW || sy < -(n - 4) * ROW_STEP + HALF_ROW)) {
        rebase_scroll(l, mid - sy);
        TRAVEL->last_sy = *sy_p;
    }
}
static __attribute__((noinline)) void choose(int i) {
    int n = 16 + SHIFT;
    i = (i % n + n) % n;
    S->sel = row_id(i);
    int dist = (i - (int)S->top + n) % n;
    if (dist == n - 1 || (dist == 0 && S->offset)) {
        S->top = i;
        S->offset = 0;
    } else if (dist >= 3) {
        S->top = (i - 2 + n) % n;
        S->offset = 0;
    }
    unsigned l = WORD(GR_LIST), a;
    if (TRAVEL->ring_init == 1 && l && (a = lv_attr(l)))
        TRAVEL->last_sy = lv_scroll_y(a);
}
static __attribute__((noinline)) void toggle(void) {
    if (S->sel == LOCAL) {
        if (enabled(LOCAL)) {
            S->saved_m = U(POWER);
            U(POWER) = 255;
        } else
            U(POWER) = clamp(S->saved_m, 20, 100);
        return;
    }
    mark_group(1u << S->sel);
    S->live ^= 1u << S->sel;
    set_mask(S->live);
    S->rev++;
}
static __attribute__((noinline)) void change(int d) {
    if (!S->field) {
        choose(ordinal(S->sel) + d);
        return;
    }
    int i = S->sel;
    if (enabled(i)) {
        Pulse next = get_row(i), *r = &next;
        if (S->field == 1) {
            r->p = step_power(r->p, d, 100, THIRD);
        } else if (S->field == 2)
            r->n = clamp(r->n + d, 1, 100);
        else if (S->field == 3)
            r->h = clamp(r->h + d, 1, 100);
        else
            r->z = clamp(r->z + d, 0, ZOOM_MAX);
        r->n = clamp(r->n, 1, max_count(r->p, r->h));
        write_row(i, r->p, r->n, r->h, r->z);
    }
}
static void back(void) {
    if (S->page == LINK || S->page == SELECT) {
        if (S->page == LINK) {
            undo_edits();
            unsigned ctx = LINK_CTX;
            if (ctx && WORD(ctx) == MULTI_TAG) WORD(ctx) = LINK_MASK(ctx) = 0;
        }
        unsigned old = S->selected;
        S->selected = S->saved_selection;
        if (old != S->selected) route_test(old, 0);
        U(LOCAL_TEST) = S->saved_test;
        S->menu_exit = S->owner = S->down = S->key = 0;
        TRAVEL->ring_init = TRAVEL->clip_top = 0;
    }
    S->page = S->field = 0;
}
static __attribute__((noinline)) void confirm(void) {
    if (S->page || S->field)
        back();
    else
        toggle();
}
static __attribute__((noinline)) void long_key(void) {
    if (S->page == PAIR)
        S->field = 5 - S->field;
    else if (!S->page && enabled(S->sel)) {
        if (S->field == 1) {
            S->page = PAIR;
            S->field = 2;
        } else
            S->field = 1;
    }
}
/* Keep the native Gr zoom widget tree and its event dispatch. Never claim a
 * release from another screen, or enter a list during a transition. */
extern void switch_zoom(unsigned, unsigned), focus_row(unsigned);
extern int gr_set(unsigned, unsigned), gr_get(unsigned);
static __attribute__((noinline)) int in_zoom(void) {
    unsigned root = WORD(SCREEN + 0x68);
    return U(SCREEN + 7) == 1 && root && (WORD(root + 16) & 0xfe000000u) == 0x5a000000u;
}
// LVGL owns position, inertia and z-order. Substitute only complete Multi
// children, retaining the native Gr badge masks and Zoom control.
static void paint_multi(uint16_t *p, int buttons);
static int full_frame(const int16_t *a) { return !a[0] && !a[1] && a[2] == 479 && a[3] == 359; }
extern unsigned native_display(void);
static void local_power(int, int, int);
// Both local scenes keep the original labels alive under a full-screen Zoom
// sibling. Only the closed drawer may sit above the main controls here.
static __attribute__((noinline)) unsigned local_root(void) {
    unsigned mode = U(SCREEN + 7), rx = mode == 2;
    if ((mode != 0 && !rx) || U(ROLE) != 4 * rx || (U(CTRL) & 3) != 2 ||
        U(SETTINGS) || U(LOCKED) || U(SCREEN + 2))
        return 0;
    unsigned root = WORD(SCREEN + (rx ? 0x6c : 0x40));
    if (!root || WORD(native_display() + 16) != root || (U(root + 28) & 1))
        return 0;
    unsigned top = child(root, -1), attr = top ? WORD(top + 8) : 0;
    if (!attr || WORD(attr + 4) != 3 || *(volatile int16_t *)(attr + 18) != -360)
        return 0;
    unsigned label = child(root, 16 + rx);
    return label && !(U(label + 28) & 1) ? root : 0;
}
// Replace just the four sibling labels (denominator, slash, numerator,
// decimal) in native paint order. Buttons, slider and overlays draw normally.
static __attribute__((noinline)) int power_label(void *ctx, unsigned obj) {
    unsigned root = local_root();
    if (!root || WORD(obj + 4) != root || !full_frame(((const int16_t **)ctx)[1]) ||
        !full_frame(((const int16_t **)ctx)[2]))
        return 0;
    int rx = U(SCREEN + 7) == 2;
    unsigned idx = rx ? U(SLOT) : 0;
    int v = idx <= 6 ? U(POWER + idx) : 255;
    if (v < 20 || v > 100)
        return 0;
    for (int i = 0; i < 4; i++) {
        if (child(root, 16 + rx + i) != obj)
            continue;
        if (!i) {
            S->lcd = *(uint16_t **)ctx;
            S->clip = 0;
            TRAVEL->clip_top = 0;
            local_power(rx ? 271 : 240, 82, v);
        }
        return 1;
    }
    return 0;
}
static __attribute__((noinline)) int multi_surface(unsigned root) {
    if (!master() || !multi() || in_zoom() || S->page > PAIR ||
        WORD(native_display() + 16) != root || WORD(root + 20) || (U(root + 28) & 1))
        return 0;
    unsigned list = WORD(GR_LIST), buttons = child(root, 17);
    return list && child(root, 13) == list && buttons &&
           !((U(list + 28) | U(buttons + 28)) & 1) && drawer_y() < 0;
}
extern void native_child_draw(void *, unsigned);
void multi_child_draw(void *ctx, unsigned obj) {
    unsigned root = WORD(SCREEN + 0x68);
    if (obj && U(ROLE) != 3 && lv_parent(obj) == WORD(SCREEN + (U(SCREEN + 7) == 2 ? 0x6c : 0x40)) &&
        power_label(ctx, obj))
        return;
    if (obj && root && lv_parent(obj) == root) {
        if (obj == WORD(GR_LIST) && !multi() && S->page != LINK) {
            if (TRAVEL->ring_init) {
                unsigned a = lv_attr(obj);
                int sy = a ? lv_scroll_y(a) : 0;
                if (sy)
                    scroll_by(obj, 0, -sy, 0);
                TRAVEL->ring_init = 0;
            }
            if (in_zoom()) {
                S->gr_zoom = 1;
                gr_place_rows(obj, 0);
                unsigned attr = lv_attr(obj);
                if (attr && lv_child_cnt(attr) == 16 + SHIFT) {
                    int sy = lv_scroll_y(attr);
                    int dy = clamp(sy, -(13 + SHIFT) * ROW_STEP, 0) - sy;
                    if (dy)
                        scroll_by(obj, 0, dy, 0);
                }
            } else if (master() && drawer_y() < 0) {
                unsigned attr = lv_attr(obj);
                if (attr) {
                    // Native Zoom uses a finite list and can move the focus to
                    // either end. Restore the Gr ring before drawing any badge.
                    if (S->gr_zoom) {
                        S->gr_zoom = 0;
                        restore_y(obj, -TRAVEL->last_sy, 0);
                    }
                    gr_place_rows(obj, 1);
                    TRAVEL->last_sy = lv_scroll_y(attr);
                }
            }
        }
        // Replace each child synchronously in LVGL paint order. A partial
        // context or an outgoing/moved tree always uses the native renderer.
        // Zoom (16), the drawer and the lock layer retain native z-order.
        if (multi() && S->started && (obj == WORD(GR_LIST) || obj == child(root, 17)) &&
            multi_surface(root) && *(uint16_t **)ctx && full_frame(((const int16_t **)ctx)[1]) &&
            full_frame(((const int16_t **)ctx)[2])) {
            paint_multi(*(uint16_t **)ctx, obj != WORD(GR_LIST));
            return;
        }
    }
    native_child_draw(ctx, obj);
}
int zoom_read(unsigned group) {
    if (!multi() || !S->started || group >= 16)
        return gr_get(group);
    return zoom_index(S->row[group].z);
}
int zoom_write(unsigned group, unsigned z) {
    if (!multi())
        return gr_set(group, z);
    if (group >= 16 || (z > ZOOM_MAX && z != 255))
        return -1;
    init();
    if (z == 255)
        z = 0;
    if (S->row[group].z == z)
        return 0;
    S->row[group].z = z;
    mark_group(1u << group);
    S->rev++;
    return 1;
}
/* The OEM Gr list and the Multi controls share a parent. Only switch the
 * two content panes. The bottom controls are still provided by the master. */
static __attribute__((noinline)) int show_zoom(unsigned root, unsigned list, int enable) {
    unsigned body = child(root, 15);
    if (!body || child(root, 13) != list || WORD(body + 20) != (32u << 16) ||
        WORD(body + 24) != (479u | 303u << 16))
        return 0;
    U(list + 28) = (U(list + 28) & 254) | !enable;
    U(body + 28) = (U(body + 28) & 254) | enable;
    return 1;
}
// LVGL's group focus is a pointer to a list node containing the object.
// Remember the last real row before a footer/drawer button takes focus.
static void zoom_focus(unsigned list) {
    unsigned g = WORD(GROUP), node = g ? WORD(g + 12) : 0;
    unsigned obj = node ? WORD(node) : 0;
    if (obj && WORD(obj + 4) == list)
        for (int i = 0; i < 16 + SHIFT; i++)
            if (child(list, i) == obj) {
                TRAVEL->zoom_row = i;
                break;
            }
}
static __attribute__((noinline)) void leave_zoom(void) {
    unsigned root = WORD(SCREEN + 0x68), list = WORD(GR_LIST);
    int capture = S->zoom_owned && S->owner != 4;
    S->zoom_pending = 0;
    S->zoom_owned = S->owner = S->down = S->key = 0;
    if (!master() || U(SCREEN + 2) || !list || WORD(list + 4) != root || !show_zoom(root, list, 1))
        return;

    // A hardware cancel can arrive between a row edit and the next touch.
    if (capture)
        zoom_focus(list);
    if (in_zoom())
        switch_zoom(root, 0);
    // The native drawer rebuilds its focus group on close. Restore the
    // ordinal then, without retaining a pointer to a discarded list node.
    if (!closed())
        S->zoom_pending = 1;
    else if (TRAVEL->zoom_row < 16 + SHIFT) {
        unsigned row = child(list, TRAVEL->zoom_row);
        if (multi()) {
            init();
            choose(TRAVEL->zoom_row);
        }
        if (row)
            focus_row(row);
    }
    native_anim_del(list, SCROLL_Y_CB);
    TRAVEL->ring_init = 0;
    invalid(root);
}
extern int zoom_hook2(unsigned, int, unsigned);
extern int lv_event_orig(unsigned, int, unsigned);
int zoom_event_gate(unsigned obj, int code, unsigned param) {
    if (master() && in_zoom() && !closed()) {
        unsigned before = U(CTRL) & 3;
        int res = lv_event_orig(obj, code, param);
        if (code == 4 && (U(CTRL) & 3) != before)
            leave_zoom();
        return res;
    }
    int result = zoom_hook2(obj, code, param);
    if (S->zoom_owned && !in_zoom())
        leave_zoom();
    return result;
}
static __attribute__((noinline)) void enter_zoom(void) {
    unsigned root = WORD(SCREEN + 0x68), list = WORD(GR_LIST);
    if (!visible() || !root || WORD(root + 16) || !list || WORD(list + 4) != root)
        return;
    unsigned spec = WORD(list + 8), events = spec ? WORD(spec + 12) : 0;
    if (!events || WORD(events) != GR_PAINT || !show_zoom(root, list, 1))
        return;
    S->field = S->page = S->key = 0;
    S->zoom_owned = 1;
    int selected = ordinal(S->sel);
    TRAVEL->zoom_row = selected;
    native_anim_del(list, SCROLL_Y_CB);
    gr_place_rows(list, 0);
    switch_zoom(root, 1);
    TRAVEL->ring_init = 0;
    int ztop = clamp(selected > 2 ? selected - 2 : 0, 0, 13 + SHIFT);
    scroll_by(list, 0, -ROW_STEP * ztop - *(volatile int16_t *)(spec + 18), 0);
    unsigned row = child(list, selected);
    if (row)
        focus_row(row);
    scroll_by(list, 0, -ROW_STEP * ztop - *(volatile int16_t *)(spec + 18), 0);
    invalid(root);
}
