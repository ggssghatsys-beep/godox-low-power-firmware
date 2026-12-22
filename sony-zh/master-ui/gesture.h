static void zoom_window(void) {
    unsigned mask = visible_mask();
    W->top = first_group(mask);
    if (count_bits(mask) > 2 && next_group(W->top, 1, mask) != W->sel)
        W->top = W->sel;
}
static __attribute__((noinline)) void open_zoom(void) {
    unsigned mask = visible_mask() & ~1u;
    if (!mask)
        return;
    W->panel = 2;
    W->origin = W->sel;
    W->sel = next_group(W->sel, 0, mask);
    W->focus = 0;
    zoom_window();
    refresh();
}
static void zoom_move(int d) {
    unsigned vm = visible_mask(), mask = vm & ~1u;
    if (!mask)
        return;
    W->sel = next_group(W->sel, d, mask);
    W->focus = 0;
    if (count_bits(vm) <= 2)
        zoom_window();
    else if (W->sel != W->top && next_group(W->top, 1, vm) != W->sel)
        W->top = d > 0 ? next_group(W->sel, -1, vm) : W->sel;
    refresh();
}
static unsigned zoom_hit(int y) {
    unsigned m = visible_mask();
    if (y < 30 || (y >= 101 && !(m & (m - 1))))
        return 0;
    return next_group(W->top, y >= 101, m);
}
static __attribute__((noinline)) int zoom_rel(int x, int cur) {
    int sum = x - Q->prev + Q->carry, step = sum / 15, raw = cur + step, next = bound(raw, 0, ZOOM_MAX);
    Q->prev = x;
    Q->carry = raw == next ? sum - step * 15 : 0;
    return next - cur;
}
int gr_zoom_drag(unsigned group, int x) {
    int cur = (int)zoom_choice(group);
    int delta = zoom_rel(x, cur);
    return delta ? NATIVE(int (*)(unsigned, unsigned), 0x80aac5c)(
                       group, (unsigned)(cur + delta))
                 : 0;
}
static __attribute__((noinline)) int edge_ok(int forward, int dy) {
    int ady = magnitude(dy);
    if (forward < 26 || forward < ady + 12 || forward * 2 < ady * 3)
        return 0;
    return forward >= 36 || (uint16_t)(lv_tick_get() - Q->sample) <= 180;
}
static __attribute__((noinline)) int detail11(void *data, int x, int y, int down) {
    int zoom = W->panel == 2;
    if (!W->press) {
        if (!down)
            return 1;
        W->press = 1;
        W->moved = 0;
        W->x = Q->prev = x;
        W->y = y;
        Q->carry = 0;
        Q->sample = lv_tick_get();
        if (!zoom && y >= 40) {
            W->focus = x < 160 ? 2 : 3;
            refresh();
        } else if (zoom && y >= 30 && ((x >= 50 && x < 96) || x >= 268))
            refresh_area(48, 30, 319, 171);
    }
    if (W->moved == 4) {
        if (!down)
            W->press = W->moved = 0;
        return 0;
    }
    int dy = W->y - y, dx = x - W->x;
    if (down && !W->moved && W->y < 30 && -dy >= 7 && -dy > magnitude(dx)) {
        W->moved = 4;
        ((int16_t *)data)[0] = W->x;
        ((int16_t *)data)[1] = W->y;
        return 0;
    }
    if (!W->moved && W->x < 48 && edge_ok(dx, dy))
        W->moved = 3;
    if (zoom) {
        unsigned mask = visible_mask() & ~1u;
        if (!mask) {
            close11();
            return 1;
        }
        if (!W->moved && W->x >= 54 && magnitude(dx) >= 5 && magnitude(dx) >= magnitude(dy) + 3) {
            unsigned g = zoom_hit(W->y);
            if (g) {
                W->sel = g;
                W->focus = 4;
                W->moved = 2;
                refresh();
            }
        }
        if (W->moved == 2) {
            int delta = zoom_rel(x, (int)zoom_choice(W->sel - 1));
            if (delta)
                change10(delta, 0);
        } else if (W->moved != 3 && magnitude(dy) >= 35 && magnitude(dy) > magnitude(dx)) {
            zoom_move(dy > 0 ? 1 : -1);
            W->y = y;
            W->moved = 1;
        }
    } else if (W->moved != 3) {
        if (magnitude(dy) >= 16 && W->y >= 40) {
            change10(dy / 16, 0);
            W->y = y;
            W->moved = 1;
        } else if (!W->moved && W->x >= 48 && magnitude(dx) >= 16)
            W->moved = 1;
    }
    if (!down) {
        W->press = 0;
        if (W->moved == 3)
            close11();
        else if (!W->moved && magnitude(dx) < 15 && magnitude(dy) < 15) {
            if (W->y < (zoom ? 30 : 40)) {
                if (zoom ? (W->x >= 177 && W->x <= 223) : W->x > 251)
                    close11();
                return 1;
            }
            if (zoom) {
                if (W->x < 48) {
                    open_quick();
                    return 1;
                }
                unsigned g = zoom_hit(W->y);
                if (!g)
                    return 1;
                W->sel = g;
                W->focus = 4;
                if (W->x < 96 || W->x >= 268)
                    change10(W->x < 96 ? -1 : 1, 0);
                else
                    refresh();
            } else if (W->y < 81 || W->y > 131)
                change10(W->y < 81 ? 1 : -1, 0);
        } else
            refresh();
    }
    return 1;
}
static void power_drag(int x) {
    int dx = x - Q->prev;
    if (!dx)
        return;
    unsigned now = lv_tick_get(), dt = now - Q->sample;
    Q->sample = now;
    Q->prev = x;
    int speed = dt && magnitude(dx) * 2 >= (int)dt ? (magnitude(dx) >= (int)dt ? 5 : 3) : 1;
    // Feed relative, speed-weighted travel to the Gr slider. Its anchor and
    // end-stop handling operate on the Multi range 1/4 through 1/1024.
    int raw = W->p[W->sel].power & 127;
    int span = THIRDS ? 12 : 8;
    int sum = dx * speed + Q->carry;
    STATE->drag_x = 0;
    STATE->drag_carry = units12(100 - raw);
    int next = 20 + adaptive_drag_power(sum, 80, units12(80) * span);
    int delta = units12(raw) - units12(next);
    Q->carry = (next == 20 && sum > 0) || (next == 100 && sum < 0) ? 0 : sum - delta * span;
    if (delta)
        change10(delta, 0);
}
static void open_link(void);
#if !IS_R
__attribute__((noinline))
#endif
static int wheel_touch(void *data, int x, int y, int down) {
    if (!wheel_live()) {
        W->press = 0;
        return 0;
    }
    start10();
    if (W->panel)
        return detail11(data, x, y, down);
    if (!W->press) {
        if (!down || y < 30 || STATE->pressed)
            return 0;
        W->press = 1;
        W->x = Q->prev = x;
        W->y = y;
        W->moved = Q->carry = 0;
        Q->sample = lv_tick_get();
        if (y >= 76 && y < 132 && x >= 56 && (x < 114 || x >= 269))
            refresh_area(62, 76, 319, 132);
        return 1;
    }
    int dx = x - W->x, dy = W->y - y, ax = magnitude(dx), ay = magnitude(dy);
    if (W->x < 56 && W->moved != 1) {
        if (W->x < 48 && dx >= 32 && dx >= 2 * ay) {
            open_pick();
            HIDDEN->latch = down;
            return 1;
        }
        if (ay > 24 && ay > ax) {
            W->focus = 0;
            W->moved = 1;
        } else if (ax > 24 || ay > 24) W->moved = 4;
    } else if (!W->moved && ((ax >= 6 && ax >= ay + 4) || ax >= 9 || ay >= 9)) {
        if (ax > ay && W->x >= 280 && W->y < 140 && dx < 0)
            W->moved = 3;
        else if (ay > ax) {
            W->moved = 1;
            W->focus = 0;
        } else if (ax >= ay + 4 && W->x >= 56 && W->y >= 76) {
            int old_focus = W->focus;
            W->moved = 2;
            W->focus = 1;
            if (old_focus == 1)
                refresh_area(62, 76, 319, 132);
            else
                refresh();
        } else
            W->moved = 4;
    }
    if (W->moved == 1 && ay >= 28) {
        int steps = dy / 28;
        change10(steps, 0);
        W->y -= steps * 28;
    }
    if (W->moved == 2)
        power_drag(x);
    if (!down) {
        W->press = 0;
        if (W->moved == 3 && edge_ok(-dx, dy))
            open_zoom();
        else if (W->moved && W->y >= 76 && W->y < 132 && W->x >= 56 && (W->x < 114 || W->x >= 269))
            refresh_area(62, 76, 319, 132);
        if (!W->moved) {
            if (W->x < 56 || !visible_mask()) {
                open_quick();
                return 1;
            }
            if (W->y < 76) {
                if (W->x < 230) {
                    W->panel = 1;
                    W->focus = W->x < 150 ? 2 : 3;
                    refresh();
                } else
                    open_zoom();
            } else {
                int old_focus = W->focus;
                W->focus = 1;
                if (W->y < 132 && (W->x < 114 || W->x >= 269)) {
                    change10(W->x < 114 ? -1 : 1, 0);
                } else {
                    change10(0, 1);
                }
                if (old_focus != 1)
                    refresh();
            }
        }
    }
    return 1;
}
static void wheel_key(int d, int down) {
    start10();
    if (Q->origin) {
        Q->origin = 0;
        W->panel = 2;
        refresh();
    }
    int click = !down && W->key == 1;
    if (down && !W->key) {
        STATE->set_tick = (uint16_t)lv_tick_get();
        W->key = 1;
    } else if (!down) {
        W->key = 0;
    } else if (W->key == 1 && (uint16_t)((uint16_t)lv_tick_get() - STATE->set_tick) >= 450) {
        W->key = 2;
        if (W->panel)
            close11();
        else if (visible_mask())
            change10(0, 1);
        return;
    }
    if (!visible_mask()) {
        if (click)
            open_quick();
        return;
    }
    if (W->panel == 2) {
        if (d) {
            if (W->focus == 4)
                change10(-bound(d, -3, 3), 0);
            else
                zoom_move(bound(d, -3, 3));
        }
        if (click) {
            W->focus = W->focus ? 0 : 4;
            refresh();
        }
        return;
    }
    if (d) {
        // First detent on a focused OFF restores the remembered power exactly.
        if (W->focus == 1 && (W->p[W->sel].power & 128)) {
            DIAL_TAG = 0;
            change10(0, 1);
        } else
            change10(dial_delta(-bound(d, -3, 3), W->focus, 0), 0);
    }
    if (click) {
        if (W->panel == 1) {
            if (W->focus == 3)
                close11();
            else
                W->focus = 3;
        } else
            W->focus = (W->focus + 1) % 4;
        refresh();
    }
}
