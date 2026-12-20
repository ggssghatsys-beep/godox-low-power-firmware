/* The native Gr child array is canonical and is never permuted. Only its
 * projection changes. Keep group 0 (local M) separate from remote A. */
typedef struct {
    uint32_t hidden;
    uint8_t directRx[4]; // FIFO transaction state in ttl10.c
    uint8_t quick, cursor, reservedTap, origin : 1, grPress : 1, grMoved : 1;
    volatile uint16_t masked_off; // Radio writes survive overlay resets until the row drains.
    uint8_t saved[2];
    int16_t carry, prev, gx, gy;
    union {
        uint32_t sample, draft;
    };
    void *root;
} Quick;
_Static_assert(__builtin_offsetof(Quick, directRx) == 4, "Direct EV state");
#define QUICK_BASE 0x1000f530
#define Q ((Quick *)QUICK_BASE)
_Static_assert(sizeof(Quick) == 32 && offsetof(Quick, masked_off) == 12 && offsetof(Quick, saved) == 14, "selection state");
// Heap ends below this block. Hidden (f520), Quick (f530), LinkEdits (f670
// before relocation), Wheel and glyph scratch sit in this reserved CCM tail.
typedef struct {
    uint32_t gr_saved_mode;
    // Keep the pre-hide focus until the user moves off the fallback row.
    uint8_t mode16, gr_top, fallback, held_card;
    uint32_t multi_saved_on;
    uint8_t gr_last_focus, multi_last_sel, cold, latch;
} Hidden;
#define HIDDEN_BASE 0x1000f520
#define HIDDEN ((Hidden *)HIDDEN_BASE)
_Static_assert(sizeof(Hidden) == 16, "CCM shadow");
static void start10(void);
static void open_pick(void);
static void *drawer_focus(void);
static __attribute__((noinline)) unsigned available(void) {
    return 0x1fffeu | (B10 == 1);
}
static __attribute__((noinline)) unsigned visible_mask(void) {
    return available() & ~Q->hidden;
}
static __attribute__((noinline)) unsigned next_group(int g, int step, unsigned mask) {
    if (!mask)
        return 1;
    int d = step < 0 ? -1 : 1;
    if (!step && !(mask >> g & 1))
        step = 1;
    for (int n = magnitude(step); n; n--) {
        do {
            g = (g + d + 17) % 17;
        } while (!(mask >> g & 1));
    }
    return g;
}
static __attribute__((noinline)) unsigned first_group(unsigned mask) {
    return mask ? __builtin_ctz(mask) : 1;
}
static __attribute__((noinline)) unsigned count_bits(unsigned m) {
    unsigned n = 0;
    while (m) {
        m &= m - 1;
        n++;
    }
    return n;
}
// The R build substitutes its popup byte for the original popup pointer.
static __attribute__((noinline)) int popups_clear(void) {
    return !PTR(0x1000fa78) && !PTR(0x1000ffbc);
}
static __attribute__((noinline)) int input_clear(void) {
    return popups_clear() && !MEM8(0x20000bdd) && !MEM8(0x20000bde) &&
           !MEM8(0x20000b86) && !MEM8(0x20000b70) && !MEM8(0x20000ab7);
}
// Drawer and page eligibility depend on the caller (Gr also allows zoom).
static __attribute__((noinline)) int tx_ready(void) {
    return B10 <= 1 && MEM8(0x20000be3) == 1 && MEM8(0x20000828) == 3 && input_clear();
}
static __attribute__((noinline)) int master_ready(void) {
    return !MEM8(0x20000db4) && tx_ready();
}
static int wheel_live(void) {
    return M10 && !STATE->page && master_ready();
}
static __attribute__((noinline)) int gr_live(void) {
    return !M10 && STATE->page <= 1 && master_ready();
}
static __attribute__((noinline)) void **gr_rows(void) {
    uint8_t *root = PTR(0x200019e8);
    if (!root || B10 > 1 || !it_valid(root)) return 0;
    uint8_t *attr = PTR(root + 8);
    return attr && *(unsigned *)(attr + 4) == 16 + B10 ? *(void ***)attr : 0;
}
static int selected_row(void *root, void *row, int *total) {
    uint8_t *attr = *(uint8_t **)((uint8_t *)root + 8);
    if (!attr)
        return -1;
    unsigned n = *(unsigned *)(attr + 4);
    if (n != 16 + B10)
        return -1;
    void **list = *(void ***)attr;
    unsigned mask = visible_mask();
    *total = count_bits(mask);
    for (unsigned i = 0; i < n; i++)
        if (list[i] == row) {
            unsigned bit = 1u << (i + 1 - B10);
            return (bit & mask) ? (int)count_bits(mask & (bit - 1)) : -1;
        }
    return -1;
}
static int row_y(void *root, int rank, int count) {
    if (rank < 0)
        return -220;
    int y = *(int16_t *)((uint8_t *)root + 22);
    if (count < 3)
        return y + rank * 71;
    int pos = *(int16_t *)(*(uint8_t **)((uint8_t *)root + 8) + 18);
    int span = count * 71;
    int off = (pos + rank * 71 + 70) % span;
    if (off < 0)
        off += span;
    return y + off - 70;
}
int ringHeight(void) {
    return 71 * bound(count_bits(visible_mask()), 1, 17);
}
int refreshY(void *root, void *row, int proposed) {
    if (!root || root != PTR(0x200019e8) || MEM8(0x20000be3) != 1 || M10)
        return proposed;
    int n = -1, k = selected_row(root, row, &n);
    return n >= 0 ? row_y(root, k, n) : proposed;
}
void placeRows(void *root, int span) {
    uint8_t *attr = *(uint8_t **)((uint8_t *)root + 8);
    if (!attr || span < 1)
        return;
    int16_t *y = (int16_t *)(attr + 18);
    int phase = *y % span;
    *y = phase - (phase > 0 ? 2 : 1) * span;
    void **rows = *(void ***)attr;
    unsigned count = *(unsigned *)(attr + 4);
    if (count != 16 + B10)
        return;
    unsigned mask = visible_mask();
    int n = count_bits(mask), rank = 0;
    for (unsigned i = 0; i < count; i++) {
        int yes = mask >> (i + 1 - B10) & 1;
        uint8_t *row = rows[i];
        if (!row)
            continue;
        Area *a = (Area *)(row + 20);
        int dy = row_y(root, yes ? rank++ : -1, n) - a->y1;
        if (!dy)
            continue;
        a->y1 += dy;
        a->y2 += dy;
        NATIVE(void (*)(void *, int, int, int), 0x804e5a4)(row, 0, dy, 0);
    }
}
static __attribute__((noinline)) void mute_hidden(void);
static __attribute__((noinline)) void gr_layout(int behind_drawer) {
    void *root = PTR(0x200019e8);
    // A subpage can rebuild Gr while the drawer still owns encoder focus.
    // Position its rows before the first strip of the list is exposed.
    if (behind_drawer) {
        if (M10 || B10 > 1 || MEM8(0x20000be3) != 1 || STATE->page || MEM8(0x20000bde)) return;
    } else if (!gr_live() || Q->root == root) return;
    void **rows = gr_rows();
    if (!rows) return;
    uint8_t *attr = PTR((uint8_t *)root + 8);
    Q->root = behind_drawer ? 0 : root;
    attr[24] &= ~3u; // LV_SCROLLBAR_MODE_OFF on Gr master list
    unsigned mask = visible_mask();
    for (unsigned i = 0; i < 16 + B10; i++) {
        unsigned g = i + 1 - B10;
        void *row = rows[i];
        if (mask >> g & 1)
            it_clear_flag(row, 1);
        else
            it_add_flag(row, 1);
    }
    if (Q->hidden)
        mute_hidden();
    if (STATE->page == 1 && (mask & ~1u))
        mask &= ~1u;
    unsigned g = HIDDEN->gr_last_focus;
    if (g >= 17 || !(mask >> g & 1))
        g = first_group(mask);
    HIDDEN->fallback = g;
    unsigned top = HIDDEN->gr_top;
    if (top >= 17 || !(mask >> top & 1) || (top != g && next_group(top, 1, mask) != g))
        top = g;
    int rank = count_bits(visible_mask() & ((1u << top) - 1));
    int span = ringHeight();
    *(int16_t *)(attr + 18) = -span - rank * 71;
    placeRows(root, span);
    if (!behind_drawer && mask)
        it_focus(rows[g + B10 - 1]);
    invalidate(root);
}
#define HIDE_BASE  0x0800A800u
#define HIDE_SLOTS 512u
#define HIDE_MASK  0x1ffffu
#define HIDE_V2    0xa6000000u
#define FLASH_API (IS_R ? 0x08019CF0u : 0x08019DA8u)
// Test7 link_group_can_ttl: the four TTL slots are M/A/B/C or A/B/C/D.
enum { GR_TTL, GR_MANUAL, GR_OFF };
static int gr_can_ttl(unsigned g) {
    return g == 0 ? B10 == 1 : g <= 3 || (g == 4 && !B10);
}
static __attribute__((noinline)) volatile uint8_t *gr_mode(unsigned g) {
    return (volatile uint8_t *)(g < 5 ? 0x20000afa + g + B10 - 1 : 0x1000ffa0 + 2 * (g - 5));
}
static __attribute__((noinline)) void set_mode(unsigned g, unsigned mode) {
    // Hide/restore may replay a mode saved with a different mount.
    if (mode == GR_TTL && !gr_can_ttl(g)) mode = GR_MANUAL;
    *gr_mode(g) = mode;
    if (g < 5)
        MEM8(0x1000ffc0 + (g + B10 - 1) * 6) = mode;
    else
        MEM16(0x1000ff90) |= 1u << (g - 5);
}
static void clear_shadow(void) {
    HIDDEN->gr_saved_mode = ~0u;
    HIDDEN->mode16 = 3;
    HIDDEN->multi_saved_on = HIDDEN->cold = 0;
}
static unsigned saved_mode(unsigned g) {
    return g == 16 ? HIDDEN->mode16 : HIDDEN->gr_saved_mode >> (2*g) & 3;
}
static __attribute__((noinline)) int program(const volatile uint32_t *p, unsigned v) {
    return v != ~0u && NATIVE(int (*)(unsigned, const volatile void *, unsigned, unsigned), FLASH_API + 20)(2, p, v, 0);
}
// A6 header = mask + Gr focus + upper two mode bits. Word 1 = modes
// 0..15 (can be erased). Word 2 = Multi ON + selection, written last.
// Separate C0..D0 pairs hold native parameters for newly hidden groups.
// They share the same bounded log, never the preset continuation area.
static __attribute__((noinline)) void hidden_flash(int write, unsigned added) {
    const volatile uint32_t *p = (const volatile uint32_t *)HIDE_BASE, *end = p + HIDE_SLOTS, *last = 0;
    Hidden *h = HIDDEN;
    while (p < end && *p != ~0u) {
        unsigned w = *p, tag = w >> 24;
        if (tag == 0xa6) {
            if (end - p < 3) { p = end; break; }
            if (p[2] != ~0u) last = p;
            p += 3;
        } else if (tag >= 0xc0 && tag <= 0xd0) {
            if (end - p < 2) { p = end; break; }
            p += 2;
        } else {
            if ((w >> 17) == (0xa5000000u >> 17)) last = p;
            p++;
        }
    }
    if (!write) {
        if (!last) return;
        Q->hidden = *last & HIDE_MASK;
        if (*last >> 24 == 0xa6) {
            h->gr_saved_mode = last[1];
            h->mode16 = *last >> 22 & 3;
            h->gr_last_focus = *last >> 17 & 31;
            if (h->gr_last_focus > 16) h->gr_last_focus = 255;
            h->multi_saved_on = last[2] & HIDE_MASK;
            h->multi_last_sel = last[2] >> 17 & 31;
            if (h->multi_last_sel > 16) h->multi_last_sel = 255;
            h->gr_top = last[2] >> 22 & 31;
            h->cold = !!Q->hidden;
        }
        return;
    }
    unsigned head = HIDE_V2 | Q->hidden | ((h->gr_last_focus & 31) << 17) |
                    ((h->mode16 & 3) << 22);
    unsigned tail = h->multi_saved_on | ((h->multi_last_sel & 31) << 17) |
                    ((h->gr_top & 31) << 22);
    if (!added && last && *last == head && last[1] == h->gr_saved_mode && last[2] == tail)
        return;
    if (end - p < 3 + 2 * count_bits(added)) {
        // Match the native settings rollover at 0x801ff36 / 0x801ff56.
        // Its preset-aware erase leaves the settings write to its caller.
        if (write != 1) return;
        NATIVE(int (*)(void), IS_R ? 0x80aa1d0 : 0x80a85d8)();
        p = (const volatile uint32_t *)HIDE_BASE;
        if (*p != ~0u) return;
        MEM8(0x2000081e) = 0;
        NATIVE(void (*)(unsigned), IS_R ? 0x802a1b0 : 0x802a204)(0);
        added = Q->hidden;
    }
    added &= available();
    uint32_t pm;
    __asm__ volatile("mrs %0, primask\n\tcpsid i" : "=r"(pm)::"memory");
    if (!NATIVE(int (*)(void), FLASH_API + 216)()) {
        *(volatile uint32_t *)0x40023C0C = 0xF3;
        while (added) {
            unsigned g = first_group(added), j = g + B10 - 1;
            Pulse v = W->p[g];
            unsigned power = g < 5 ? MEM8(0x1000ff20 + j) | MEM8(0x20000b26 + j) << 8 : gr_mode(g)[1];
            if (g && (STATE->managed >> (g - 1) & 1)) power |= (STATE->zoom[g-1] + 1) << 16;
            if (program(p, ((0xc0u + g) << 24) | v.power | v.count << 8 | v.hz << 16) ||
                program(p+1, power)) goto done;
            added &= added - 1;
            p += 2;
        }
        if (!program(p, head) && !program(p+1, h->gr_saved_mode)) program(p+2, tail);
    done:
        NATIVE(void (*)(void), FLASH_API)();
    }
    __asm__ volatile("msr primask, %0" ::"r"(pm) : "memory");
}
static __attribute__((noinline)) void load_parameters(void) {
    HIDDEN->cold = 0;
    const volatile uint32_t *p = (const volatile uint32_t *)HIDE_BASE, *end = p + HIDE_SLOTS;
    while (end - p >= 2 && *p != ~0u) {
        unsigned w = *p++, tag = w >> 24, g = tag - 0xc0;
        if (tag == 0xa6) {
            if (end - p < 2) break;
            p += 2;
        } else if (g < 17) {
            unsigned v = *p++, j = g + B10 - 1;
            if (v == ~0u || !(Q->hidden >> g & 1) || (!g && !B10) || saved_mode(g) == 3) continue;
            W->p[g] = (Pulse){w | 128, w >> 8, w >> 16};
            if (g < 5) {
                MEM8(0x1000ff20+j) = MEM8(0x1000ffc1+6*j) = v;
                MEM8(0x20000b26+j) = MEM8(0x1000ffc2+6*j) = v >> 8;
            } else gr_mode(g)[1] = v;
            if (g) STATE->managed &= ~(1u << (g-1));
            if (g && (v >> 16)) {
                STATE->zoom[g-1] = (v >> 16) - 1;
                STATE->managed |= 1u << (g-1);
            }
        }
    }
}
int preserve_hidden(void) {
    if (HIDDEN->cold && B10 <= 1) start10();
    int rc = NATIVE(int (*)(void), IS_R ? 0x80aa1d0 : 0x80a85d8)();
    hidden_flash(2, Q->hidden);
    return rc;
}
static __attribute__((noinline)) void mute_hidden(void) {
    for (unsigned g = 1 - B10; g < 17; g++)
        if (Q->hidden >> g & 1) {
            if (W->ready) W->p[g].power |= 128;
            set_mode(g, 2);
        }
}
static __attribute__((noinline)) void hide_groups(unsigned hidden, int preset) {
    Hidden *h = HIDDEN;
    hidden &= available();
    unsigned added = hidden & ~Q->hidden;
    unsigned changed = added;
    if (preset) {
        clear_shadow();
        added = 0;
    } else {
        start10();
        if (h->multi_last_sel >= 17) h->multi_last_sel = W->sel;
        unsigned restored = Q->hidden & ~hidden;
        if (restored) {
            if (h->gr_last_focus >= 17 || (hidden >> h->gr_last_focus & 1))
                h->gr_last_focus = first_group(restored);
            if (hidden >> h->multi_last_sel & 1)
                h->multi_last_sel = first_group(restored);
        }
        for (unsigned g = 1 - B10; g < 17; g++) {
            unsigned bit = 1u << g, shift = (g & 15) * 2;
            if (added & bit) {
                unsigned mode = *gr_mode(g) & 3;
                if (g == 16) h->mode16 = mode;
                else h->gr_saved_mode = (h->gr_saved_mode & ~(3u << shift)) | (mode << shift);
                if (!(W->p[g].power & 128)) h->multi_saved_on |= bit;
            } else if ((Q->hidden & ~hidden) & bit) {
                unsigned mode = saved_mode(g);
                if (mode < 2) set_mode(g, mode);
                if (g == 16) h->mode16 = 3;
                else h->gr_saved_mode |= 3u << shift;
                if (h->multi_saved_on & bit) {
                    W->p[g].power &= 127;
                    changed |= bit;
                    h->multi_saved_on &= ~bit;
                }
            }
        }
    }
    // Only live Multi edits queue radio writes. Layout and cold reload
    // may reapply the same mask many times without a user action.
    if (M10 && !preset) W->dirty |= changed >> 1;
    Q->hidden = hidden;
    hidden_flash(1, added);
    Q->root = 0;
    mute_hidden();
    unsigned sel = h->multi_last_sel;
    W->sel = next_group(sel < 17 ? sel : W->sel, 0, visible_mask());
    W->top = first_group(visible_mask() & ~1u);
    if (M10 && W->ready) mirror10();
    if (!M10 && !preset) {
        NATIVE(void (*)(void), IS_R ? 0x80a6764 : 0x80a429a)(); // native power widgets
        MEM8(0x1000fdc2) = !NATIVE(int (*)(void), 0x809f5fc)(); // same RF retry as presets
    }
    refresh();
}
enum { ALL_GROUPS = 17, CANCEL = 18, ACCEPT = 19 };
static __attribute__((noinline)) void open_quick(void) {
    STATE->pressed = STATE->lock = 0;
    Q->draft = visible_mask();
    Q->quick = 1;
    Q->cursor = bound(W->sel, 1 - B10, 16);
    W->key = W->press = 0;
    refresh();
}
static __attribute__((noinline)) void zoom_window(void);
static void pick_group(int i) {
    if (i == ACCEPT || i == CANCEL) {
        Q->quick = W->key = W->press = 0;
        if (i == ACCEPT) {
            hide_groups(~Q->draft, 0);
            if (W->panel == 2 && (visible_mask() & ~1u)) {
                W->sel = next_group(W->sel, 0, visible_mask() & ~1u);
                W->focus = 0;
                zoom_window();
            } else
                W->panel = W->focus = 0;
            gr_layout(0);
            return;
        }
    } else if (i == ALL_GROUPS)
        Q->draft = Q->draft == available() ? 0 : available();
    else if (i >= 1 - B10 && i < 17)
        Q->draft ^= 1u << i;
    refresh();
}
static void quick_key(int d, int click) {
    int begin = 1 - B10, n = 20 - begin;
    if (d)
        Q->cursor = begin + (Q->cursor - begin + n + bound(d, -3, 3)) % n;
    if (click)
        pick_group(Q->cursor);
    else if (d)
        refresh();
}
enum { GRID_COLS = 6, GRID_ROWS = 3, CELL_X = 52, CELL_W = 50,
       QUICK_TOP = 2, QUICK_STEP = 43, PICK_TOP = 4, PICK_STEP = 42 };
static int cell_x(int i) { return 2 + i % GRID_COLS * CELL_X; }
static int cell_y(int i, int top, int pitch) { return top + i / GRID_COLS * pitch; }
static int grid_hit(int x, int y, int top, int pitch, int strict) {
    y -= top;
    if (strict) {
        x -= 2;
        if (x < 0 || y < 0 || x >= GRID_COLS * CELL_X || y >= GRID_ROWS * pitch ||
            x % CELL_X >= CELL_W || y % pitch >= pitch - 2) return -1;
        return y / pitch * GRID_COLS + x / CELL_X;
    }
    return bound(y / pitch, 0, GRID_ROWS - 1) * GRID_COLS + bound(x / CELL_X, 0, GRID_COLS - 1);
}
static int quick_hit(int x, int y) {
    return y >= 130 ? (x < 64 ? CANCEL : ACCEPT)
                    : grid_hit(x, y, QUICK_TOP, QUICK_STEP, 0);
}
static int quick_touch(int x, int y, int down) {
    if (!Q->quick)
        return 0;
    if (!W->press) {
        if (down) {
            W->x = x;
            W->y = y;
            W->press = 1;
            W->moved = 0;
        }
    } else {
        if (magnitude(x - W->x) > 16 || magnitude(y - W->y) > 16)
            W->moved = 1;
        if (!down) {
            W->press = 0;
            int i = quick_hit(x, y);
            if (!W->moved && quick_hit(W->x, W->y) == i && i >= 1 - B10) {
                Q->cursor = i;
                pick_group(i);
            }
        }
    }
    return 1;
}
static int badge_touch(int x, int y, int down) {
    if (!gr_live()) {
        Q->grPress = 0;
        return 0;
    }
    gr_layout(0);
    if (!Q->grPress) {
        if (!down || y < 30 || (x >= 56 && visible_mask()) || STATE->pressed)
            return 0;
        Q->gx = x;
        Q->gy = y;
        Q->grPress = 1;
        Q->grMoved = 0;
    }
    int dx = x - Q->gx, ay = magnitude(y - Q->gy);
    if (Q->gx < 48 && dx >= 32 && dx >= 2 * ay) {
        if (STATE->page == 1) {
            Q->grPress = 0;
            return 0;
        }
        open_pick();
        HIDDEN->latch = down;
        return 1;
    }
    if (ay > 24 && ay > magnitude(dx)) {
        Q->grPress = 0;
        return 0; // Hand a deliberate vertical drag back to LVGL.
    }
    if (magnitude(dx) > 24 || ay > 24) Q->grMoved = 1;
    if (!down) {
        Q->grPress = 0;
        STATE->pressed = STATE->lock = 0;
        if (!Q->grMoved) open_quick();
        return 1;
    }
    return STATE->page == 0;
}
