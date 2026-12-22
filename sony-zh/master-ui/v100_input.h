/* V100 touch/encoder input state machine and read_input hook. */
static __attribute__((noinline)) int hit_row(int y) {
    int n = 16 + SHIFT;
    int raw = ((int)S->top * ROW_STEP + S->offset + clamp(y - LIST_TOP, 0, LAST_PIXEL)) / ROW_STEP;
    return row_id(raw % n);
}
static void tap(int x, int y) {
    if (S->page == PAIR && y >= FOOTER_TOP) {
        back();
        return;
    }
    if (y < LIST_TOP) {
        if (!S->page && x >= HDR_LINK_X0 && x < HDR_LINK_X1) {
            navigate(5, 1);
            S->shortcut = 1;
        }
        else if (!S->page && x >= HDR_STEP_X0 && x < HDR_STEP_X1)
            THIRD ^= 1;
        return;
    }
    if (y >= FOOTER_TOP) {
        if (x < FTR_ZOOM_X1)
            enter_zoom();
        else if (x < 266 || x >= 374)
            change(x < 266 ? -1 : 1);
        else
            confirm();
        return;
    }
    if (S->page == PAIR) {
        S->field = 2 + (x >= 240);
        if (y < 129 || y >= 215)
            change(y < 129 ? -1 : 1);
        return;
    }
    if (!in_list(y)) return; // black separator before footer
    int i = hit_row(y);
    choose(ordinal(i));
    S->field = 0;
    S->badge_focus = x < 48;
    if (x < 48 || (x >= 100 && x < 315)) {
        toggle();
        return;
    }
    if (x >= 48 && enabled(i)) {
        if (x < 372) {
            S->field = 1;
            if (x < ROW_MINUS_X1 || x >= ROW_PLUS_X0)
                change(x < ROW_MINUS_X1 ? -1 : 1);
        } else {
            S->page = PAIR;
            S->field = 2 + (x >= ROW_PAIR_SPLIT);
        }
    }
}
/* The touch timer is independent of LCD refresh. Accumulate relative travel
 * below one detent, drop the remainder at reversal, and never accelerate SET. */
static __attribute__((noinline)) int accelerated_dx(int dx, int gain, int limit) {
    int fine = TRAVEL->fine;
    if ((dx < 0) != (fine < 0)) fine = 0;
    TRAVEL->fine = gain == 1 ? clamp(fine + dx, -limit, limit) : 0;
    return gain * dx + (gain - 1) * fine;
}
static void slide_power(int x) {
    int dx = x - S->x;
    if (!dx)
        return;
    unsigned t = now(), dt = (uint16_t)(t - S->tick);
    int rem = (int16_t)(S->tick >> 16);
    if ((dx < 0) != (rem < 0))
        rem = 0;
    int span = THIRD ? 14 : 9, dist = abs1(dx);
    int gain = dt && dt <= 100 && dist * 2 >= (int)dt ? (dist >= (int)dt ? 5 : 3) : 1;
    int v = accelerated_dx(dx, gain, 64) + rem;
    int edge = dx < 0 ? x - 46 : 368 - x;
    if (gain > 1 && edge <= 32)
        v = (dx < 0 ? -100 : 100) * span;
    S->tick = (uint16_t)t | ((unsigned)(v % span) << 16);
    S->x = x;
    if (v / span)
        change(v / span);
}
static void touch(int x, int y, int down) {
    if (!S->down) {
        if (!down)
            return;
        S->down = 1;
        S->badge_focus = 0;
        S->drag = DRAG_NONE;
        S->x = x;
        S->y = y;
        S->tick = (uint16_t)now();
        if (!S->page)
            TRAVEL->fine = 0;
        return;
    }
    int dx = x - S->x, dy = S->y - y;
    if (!S->drag && (S->page || in_list(S->y))) {
        if (S->page == PAIR) {
            if (S->x < 32 || S->x >= 448) {
                if (abs1(dx) > 32)
                    S->drag = DRAG_PAIR_EDGE;
            } else if (S->y >= LIST_TOP && S->y < FOOTER_TOP && abs1(dy) >= 12) {
                S->drag = DRAG_PAIR_Y;
                S->field = 2 + (S->x >= 240);
            }
        } else if (abs1(dy) >= 6 && abs1(dy) > abs1(dx)) {
            S->drag = DRAG_SCROLL_Y;
            S->field = 0;
        } else if (S->x >= 372 && dx <= -14 && -dx >= 2 * abs1(dy))
            S->drag = DRAG_ENTER_ZOOM;
        else if (S->x < 44 && dx >= 14 && dx >= 2 * abs1(dy))
            S->drag = DRAG_OPEN_MENU;
        else if (S->x >= 48 && S->x < 372 && abs1(dx) >= 6 && abs1(dx) >= abs1(dy)) {
            int i = hit_row(S->y);
            if (enabled(i)) {
                choose(ordinal(i));
                S->field = 1;
                S->drag = DRAG_POWER_X;
            }
        }
    }
    if (S->drag == DRAG_SCROLL_Y) {
        S->y = y;
    } else if (S->drag == DRAG_POWER_X && !S->page)
        slide_power(x);
    else if (S->drag == DRAG_POWER_X || S->drag == DRAG_PAIR_Y) {
        int v = S->drag == DRAG_POWER_X ? dx / 12 : dy / 12;
        if (v) {
            change(v);
            S->x = x;
            S->y = y;
        }
    }
    if (!down) {
        if (S->drag == DRAG_ENTER_ZOOM && dx <= -28 && -dx >= 2 * abs1(dy))
            enter_zoom();
        else if (S->drag == DRAG_OPEN_MENU && dx >= 28 && dx >= 2 * abs1(dy))
            navigate(5, 1);
        if (S->page == PAIR && S->drag == DRAG_PAIR_EDGE && abs1(dx) > 2 * abs1(dy) &&
            ((S->x >= 448 && dx < -48) || (S->x < 32 && dx > 48))) back();
        if (!S->drag && abs1(dx) < 18 && abs1(dy) < 20 &&
            (S->page || !in_list(S->y) || in_list(y)))
            tap(S->x, S->y);
        S->down = 0;
    }
}
typedef struct {
    int16_t x, y;
    uint32_t key, button;
    int16_t diff;
    uint8_t down, more;
} Data;
extern unsigned old_read(unsigned, Data *);
// A rebuilt list starts with a fresh native scroll origin. LINK owns this memory.
static void check_list(void) {
    unsigned scr = U(SCREEN + 7), busy = U(SCREEN + 2);
    int m = multi();
    if (S->restore_step && !busy && scr != 5) {
        if (m && master()) {
            THIRD = S->saved_step;
            TRAVEL->ring_init = 2; // Rebase a rebuilt native list before the next draw.
        }
        S->restore_step = 0;
    }
    if (m || scr != 1) S->gr_zoom = 0;
    if (S->page == LINK || S->page == SELECT) {
        if (!m || scr != 5 || busy) {
            back();
            S->menu_exit = S->menu = 0;
        }
    } else if (m && (scr != 1 || busy))
        TRAVEL->ring_init = 0;
}
// Track only commands from the native Multi lamp panel. A quick return can
// otherwise leave both the switch and level packets queued for the next page.
static int lamp_open(void) {
    if (!multi() || U(SCREEN + 7) != 5)
        return 0;
    unsigned parent = WORD(SCREEN + 0x64), a = parent ? lv_attr(parent) : 0;
    if (!a || lv_child_cnt(a) != 2 || !WORD(a))
        return 0;
    unsigned root = WORD(WORD(a) + 4), attr = root ? lv_attr(root) : 0;
    return attr && lv_child_cnt(attr) == 32;
}
extern void lamp_refresh(void);
void lamp_check(void) {
    lamp_refresh(); // Original role/channel reset, still under native PRIMASK.
    if (S->lamp_touch && !lamp_open()) {
        WORD(LAMP_PENDING_ADDR) = 0; // Pending groups and level-only groups, not levels.
        U(LAMP_FLAG_ADDR) = 0;
        S->lamp_touch = 0;
    }
}
static unsigned link_children(unsigned g) {
    unsigned attr = g ? lv_attr(g) : 0;
    return attr ? lv_child_cnt(attr) : 0;
}
// Gr owns all ordinary button presses and edge gestures. The native value
// pane has no field selector or relative drag for Multi parameters.
static void link_input(unsigned device, Data *d) {
    unsigned ctx = LINK_CTX, page = ctx ? LINK_OBJ(ctx) : 0;
    if (!page || LINK_PANE(ctx) != 2) {
        if (device == WORD(GROUP - 12) && !d->down) S->owner = OWN_NONE;
        return;
    }
    if (device == WORD(GROUP - 8) && E->pane == VALUE && d->diff) {
        offset_edit(clamp(d->diff, -100, 100));
        d->diff = 0;
        link_readout(ctx);
    }
    if (device != WORD(GROUP - 12)) return;
    if (!S->owner && d->down) {
        S->x = d->x;
        S->y = d->y;
        S->drag = DRAG_NONE;
        int label = d->y < 80 && d->x >= 100 && d->x < 325;
        int value = d->y >= 155 && d->y < 252 && d->x < 325;
        S->owner = E->pane == PARAM || label || value ? OWN_LINK : OWN_NATIVE;
    }
    if (S->owner == OWN_LINK) {
        int dx = d->x - S->x, dy = d->y - S->y;
        // PARAM and VALUE share the native tap threshold. Once either axis
        // reaches it, preserve cancellation through the release sample.
        if (abs1(dx) >= LINK_TAP_LIMIT || abs1(dy) >= LINK_TAP_LIMIT)
            S->drag = DRAG_SCROLL_Y;
        if (E->pane == VALUE && S->y >= 155 && abs1(dx) >= 12 && abs1(dx) > abs1(dy)) {
            S->drag = DRAG_SCROLL_Y;
            offset_edit(dx / 12);
            S->x = d->x;
            link_readout(ctx);
        }
        if (!d->down && !S->drag) {
            if (E->pane == PARAM) {
                S->field = 1 + (S->x >= 240) + 2 * (S->y >= 180);
                E->pane = VALUE;
                link_readout(ctx);
            } else E->pane = PARAM;
            invalid(page);
        }
        if (!d->down) S->owner = OWN_NONE;
        d->down = 0;
    } else if (!d->down) S->owner = OWN_NONE;
}
static __attribute__((noinline)) void exit_selection(unsigned g, int link, int shortcut) {
    if (link && link_children(g) == 8) {
        event_send(child(g, 0), 4, 0);
        g = child(WORD(SCREEN + 0x64), -1);
    }
    if (link_children(g) == 20) {
        if (shortcut) S->gr_shortcut = 1;
        event_send(child(g, link ? 17 : 19), 4, 0);
    }
}
static void close_selection(void) {
    exit_selection(child(WORD(SCREEN + 0x64), -1), S->page == LINK, 0);
    back();
}
void selection_depart(unsigned next) {
    if (next != 5 && U(SCREEN + 7) == 5 && !U(SCREEN + 1) &&
        (S->page == LINK || S->page == SELECT)) {
        close_selection();
        S->menu = S->gr_shortcut = 0;
    }
}
// The key scanner can run outside LVGL. Defer native return events to the
// next input poll, including the two-step VALUE -> PICK -> menu sequence.
extern void gr_menu_key(void);
void menu_key(void) {
    if (multi() && (S->page == LINK || S->page == SELECT)) S->menu_exit = 1;
    else gr_menu_key();
}
static inline __attribute__((always_inline)) int local_slider_input(Data *d) {
    // Keep the native slider as the writer. Accumulate motion from the
    // first sample, including slow travel when a swipe accelerates.
    int local = local_root() != 0;
    if (S->owner == LOCAL_SLIDER && !local)
        S->owner = OWN_NONE;
    if (S->owner == LOCAL_SLIDER) {
        int dx = d->x - S->x, dy = d->y - S->y, dt = now() - S->tick;
        if (!d->down) {
            d->x = TRAVEL->native_x;
            S->owner = OWN_NONE;
        } else if (abs1(dy) > abs1(dx) && abs1(dy) >= 6)
            S->owner = OWN_NATIVE;
        else if (dx) {
            int gain = dt > 0 && abs1(dx) * 2 >= dt ? 2 : 1;
            S->tick = now();
            S->x = d->x;
            S->y = d->y;
            int target = TRAVEL->native_x + accelerated_dx(dx, gain, 60);
            // Limit virtual travel to the bar so reversing never has to cross a dead zone.
            TRAVEL->native_x = clamp(target, 112, 406);
            d->x = TRAVEL->native_x;
        } else
            d->x = TRAVEL->native_x;
        return 1;
    }
    if (!S->owner && d->down && d->x >= 120 && d->x < 402 && d->y >= LIST_TOP &&
        (local && d->y < 125)) {
        S->owner = LOCAL_SLIDER;
        S->tick = now();
        S->x = d->x;
        S->y = d->y;
        TRAVEL->native_x = d->x;
        TRAVEL->fine = 0;
        return 1;
    }
    return 0;
}
// Native Gr LINK interprets a left swipe as PICK -> VALUE. Reserve
// the right edge and dispatch the native buttons on release so the
// original close path also clears the selected groups and restores Gr.
static inline __attribute__((always_inline)) int link_edge_input(unsigned device, Data *d) {
    unsigned root = WORD(SCREEN + 0x64), g = root ? child(root, -1) : 0;
    unsigned n = link_children(g);
    if (!S->owner && d->down) {
        // A menu entry has no shortcut flag. Identify the native LINK
        // layout before taking a gesture from any other menu page.
        unsigned tile = (n == 8 || n == 20) && d->x >= 448 ? child(g, 0) : 0;
        S->owner = tile && WORD(tile + 20) == (20u | 20u << 16) &&
                           WORD(tile + 24) == (89u | (n == 8 ? 73u : 85u) << 16) ? LINK_EDGE : OWN_NATIVE;
        if (S->owner == LINK_EDGE) S->drag = DRAG_NONE;
        S->x = d->x;
        S->y = d->y;
    }
    if (S->owner == LINK_EDGE) {
        int dx = S->x - d->x, dy = abs1(S->y - d->y);
        if (abs1(dx) >= LINK_TAP_LIMIT || dy >= LINK_TAP_LIMIT) S->drag = DRAG_SCROLL_Y;
        if (!d->down) {
            S->owner = OWN_NONE;
            if (dx > 48 && dx > 2 * dy) {
                exit_selection(g, 1, 1);
            } else if (!S->drag && multi() && S->page == LINK && E->pane == PARAM && S->x < 465) {
                // Replay the captured contact through the same PARAM hit
                // test as an interior tap. Never click a covered VALUE tile.
                S->owner = OWN_LINK;
                link_input(device, d);
            } else if (!S->drag && (n == 8 || n == 20) && S->x < 465) {
                for (unsigned i = 0; i < n; ++i) {
                    unsigned o = child(g, i);
                    int16_t *a = (int16_t *)(o + 20);
                    if (o && !(U(o + 28) & 1) && S->x >= a[0] && S->x <= a[2] &&
                        S->y >= a[1] && S->y <= a[3]) {
                        event_send(o, 4, 0);
                        break;
                    }
                }
            }
        }
        d->down = 0;
        return 1;
    }
    return 0;
}
static inline __attribute__((always_inline)) int gr_header_input(Data *d) {
    if (d->down && !S->owner) {
        S->x = d->x;
        S->y = d->y;
        S->owner = (d->y >= 14 && d->y < LIST_TOP && d->x >= 58 && d->x < 392 &&
                    (d->x < 178 || d->x >= 267)) ? (d->x < 178 ? OWN_HDR_STEP : OWN_HDR_LINK) : OWN_NATIVE;
    }
    // Disabled rows consume the right-edge gesture. Let native handlers
    // run first and only complete a missed horizontal swipe on release.
    if (S->owner == OWN_NATIVE && S->x >= 450 && in_list(S->y)) {
        int dx = S->x - d->x, dy = abs1(d->y - S->y);
        if (dy >= 24 && dy >= dx)
            S->x = 0;
        else if (!d->down && dx > 40 && 2 * dx > 3 * dy)
            switch_zoom(WORD(SCREEN + 0x68), 1);
    }
    if (S->owner >= OWN_HDR_STEP) {
        int dy = abs1(d->y - S->y), dx = abs1(d->x - S->x);
        // Release to native drawer immediately on pull-down or swipe.
        if (dy >= 8 || dx >= 16) {
            S->owner = OWN_NATIVE;
        } else {
            if (!d->down && d->y < LIST_TOP &&
                (S->owner == OWN_HDR_STEP ? d->x >= 58 && d->x < 178 : d->x >= 267 && d->x < 392)) {
                if (S->owner == OWN_HDR_STEP) {
                    THIRD ^= 1;
                    invalid(WORD(SCREEN + 0x68));
                } else {
                    navigate(5, 1);
                    S->shortcut = 1;
                }
            }
            S->owner = d->down ? S->owner : OWN_NONE;
            d->down = 0;
            return 1;
        }
    }
    return 0;
}
static inline __attribute__((always_inline)) void zoom_input(int is_touch, Data *d) {
    restore_row();
    S->down = S->key = 0;
    if (!closed() || U(SCREEN + 2)) {
        if (is_touch)
            S->owner = OWN_NONE;
        return;
    }
    if (is_touch) {
        if (!S->owner && d->down) {
            S->owner = d->x < 40 && in_list(d->y) ? OWN_ZOOM_ARM : OWN_NATIVE;
            S->x = d->x;
            S->y = d->y;
        }
        // Pass taps, +/- and the entire footer to the native Zoom handler.
        if (S->owner == OWN_ZOOM_ARM) {
            int dx = d->x - S->x, dy = abs1(d->y - S->y);
            if (dy >= 18 && dy >= dx)
                S->owner = OWN_NATIVE;
            else if (dx > 28 && dx * 2 > dy * 3)
                S->owner = OWN_ZOOM_EXIT;
        }
        if (S->owner == OWN_ZOOM_EXIT) {
            // End the native contact before its left-edge menu can open.
            // Keep the focus captured before the finger crossed other rows.
            if (!d->down)
                leave_zoom();
            d->down = 0;
        } else if (!d->down)
            S->owner = OWN_NONE;
    }
}
static inline __attribute__((always_inline)) int multi_encoder_input(Data *d) {
    int page = S->page, field = S->field;
    int dirty = d->diff || d->down != !!S->key;
    if (dirty) S->badge_focus = 0;
    if (d->diff)
        change(clamp(d->diff, -100, 100));
    if (d->down) {
        if (!S->key) {
            S->key = 1;
            TRAVEL->key_tick = now();
        } else if (S->key == 1 && now() - TRAVEL->key_tick >= 500) {
            long_key();
            S->key = 2;
            dirty = 1;
        }
    } else {
        if (S->key == 1) {
            if (now() - TRAVEL->key_tick >= 500)
                long_key();
            else
                confirm();
        }
        S->key = 0;
    }
    // SET can change the meaning of a held contact in either direction.
    if (S->down && (page != S->page || field != S->field)) {
        restore_row();
        S->down = S->drag = 0;
        S->owner = WAIT_RELEASE;
    }
    d->diff = d->down = 0;
    return dirty;
}
static inline __attribute__((always_inline)) int multi_touch_input(Data *d) {
    int dirty = 0;
    if (!S->owner && d->down)
        S->owner = ((d->y < 10 && (!S->page || (d->x >= 32 && d->x < 448))) ||
                    (!S->page && d->x < 13 && d->y < FOOTER_TOP)) ? OWN_NATIVE : OWN_MULTI;
    if (S->owner == OWN_MULTI) {
        int x = clamp(d->x, 0, 479), y = clamp(d->y, 0, 359);
        // Restore the row immediately after LVGL chose the scroll parent.
        restore_row();
        int first = !S->down;
        int body = !S->page && (S->drag == DRAG_SCROLL_Y && !first ||
                                in_list(first ? y : S->y));
        if (!S->page)
            sync_ring(body && d->down && first);

        int prev_drag = S->drag, prev_field = S->field, prev_page = S->page, prev_sel = S->sel;
        Pulse before = get_row(S->sel);
        touch(x, y, d->down);
        Pulse after = get_row(S->sel);
        uint32_t pb, pa;
        _Static_assert(sizeof(Pulse) == 4, "Pulse packed 4 bytes");
        __builtin_memcpy(&pb, &before, 4);
        __builtin_memcpy(&pa, &after, 4);
        dirty = !d->down || (S->drag == DRAG_PAIR_EDGE && !prev_drag) || prev_page != S->page || prev_field != S->field ||
                prev_sel != S->sel || (first && (y < LIST_TOP || y >= FOOTER_TOP)) || pb != pa;
        if (body && d->down && (first || !S->drag || S->drag == DRAG_SCROLL_Y)) {
            unsigned list = WORD(GR_LIST);
            // x=34 is inside the badge column (<46) and >=32 so it never arms
            // the parent left-edge swipe-to-menu detector at 0x808458a.
            d->x = 34;
            if (first) {
                U(list + 28) &= ~32u;
                unsigned la = lv_attr(list);
                int sy = la ? lv_scroll_y(la) : 0;
                int phys = clamp((-sy + y - LIST_TOP) / ROW_STEP, 0, 15 + SHIFT);
                unsigned row = child(list, phys);
                if (row && (U(row + 28) & 2)) {
                    U(row + 28) &= ~2;
                    S->down = 2 + phys;
                }
            }
            if (!S->drag)
                d->y = S->y;
        } else {
            if (body)
                d->x = 34;
            d->down = 0;
        }
        if (!S->down)
            S->owner = OWN_NONE;
    } else if (!d->down)
        S->owner = OWN_NONE;
    return dirty;
}
unsigned read_input(unsigned device, Data *d) {
    unsigned result = old_read(device, d);
    int is_touch = (device == WORD(GROUP - 12));
    check_list();
    if (is_touch && S->owner == WAIT_RELEASE) {
        if (!d->down) S->owner = OWN_NONE;
        d->down = 0;
        return result;
    }
    if ((S->menu_exit || U(LOCKED)) && (S->page == LINK || S->page == SELECT)) {
        S->menu_exit = 0;
        close_selection();
        if (U(SCREEN + 7) == 5 && !U(SCREEN + 2)) {
            S->menu = S->gr_shortcut = 0;
            navigate(1, 0);
        }
    }
    if (U(LOCKED)) {
        S->shortcut = 0;
        restore_row();
        if (is_touch) {
            if (d->down) {
                S->owner = WAIT_RELEASE;
                d->down = 0;
            } else
                S->owner = OWN_NONE;
        }
        S->down = S->key = 0;
        return result; // Preserve the native SET long press.
    }
    if (S->zoom_pending && (!master() || U(SCREEN + 2) || closed()))
        leave_zoom();
    if (d->down && !S->owner && is_touch && master() && in_zoom() && closed())
        zoom_focus(WORD(GR_LIST));
    if ((d->down || d->diff) && lamp_open())
        S->lamp_touch = 1;
    if (!multi() && !S->page && is_touch && !U(SCREEN + 2) && local_slider_input(d))
        return result;
    if (is_touch && !U(SCREEN + 2) && U(SCREEN + 7) == 5 &&
        U(ROLE) == 3 && (!multi() || (S->page == LINK && (S->owner == LINK_EDGE || d->x >= 448))) &&
        !grid() && link_edge_input(device, d))
        return result;
    if (S->shortcut && !U(SCREEN + 2)) {
        S->shortcut = 0;
        if (grid() && !U(LOCKED)) {
            event_send(child(WORD(SCREEN + 0x8c), 11), 4, 0);
            S->gr_shortcut = 1;
        }
    }
    if (!U(SCREEN + 2) && grid()) {
        if (S->gr_shortcut || S->menu) {
            back();
            S->menu = S->gr_shortcut = 0;
            navigate(1, 0);
            check_list();
            return result;
        }
    } else if (U(SCREEN + 7) != 5)
        S->menu = S->gr_shortcut = 0;
    if (multi() && U(SCREEN + 7) == 5 && !U(SCREEN + 2)) {
        if (S->page == LINK) link_input(device, d);
        else S->owner = OWN_NONE;
        return result;
    }
    if (master() && !multi() && !in_zoom() && closed() && !U(SCREEN + 2) && is_touch &&
        gr_header_input(d))
        return result;
    if (multi() && S->owner >= OWN_HDR_STEP)
        S->owner = OWN_NONE;
    if (multi() && in_zoom()) {
        zoom_input(is_touch, d);
        return result;
    }
    if (S->zoom_owned)
        leave_zoom();
    if (!visible() || U(SCREEN + 2)) {
        restore_row();
        if ((is_touch && !d->down) || multi())
            S->owner = OWN_NONE;
        S->down = S->key = 0;
        if (!multi()) {
            abandon();
            unsigned l = WORD(GR_LIST);
            if (master() && !in_zoom() && closed() && l && lv_parent(l) == WORD(SCREEN + 0x68))
                gr_place_rows(l, 1);
        } else if (U(SCREEN + 7) != 1) {
            back();
            TRAVEL->ring_init = 0;
        }
        return result;
    }
    init();

    int dirty = 0;
    if (device == WORD(GROUP - 8))
        dirty = multi_encoder_input(d);
    else if (is_touch)
        dirty = multi_touch_input(d);
    if (dirty)
        invalid(WORD(SCREEN + 0x68));
    return result;
}
/* The original 32 px face still uses its own Unicode lookup and metrics.
 * Outside Multi Link, LinkEdits is idle so unpack can use the remaining space (>= 420 B max 32 px glyph). */
