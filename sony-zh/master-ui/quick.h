/* The native Gr child array is canonical and is never permuted. Only its
 * projection changes. Keep group 0 (local M) separate from remote A. */
typedef struct {
    uint32_t hidden;
    uint8_t directRx[4]; // FIFO transaction state in ttl10.c
    uint8_t quick, cursor, reservedTap, origin, grPress, grMoved, saved[2];
    int16_t carry, prev, gx, gy;
    union {
        uint32_t sample, draft;
    };
    void *root;
} Quick;
_Static_assert(__builtin_offsetof(Quick, directRx) == 4, "Direct EV state");
#define Q ((Quick *)0x1000f530)
_Static_assert(sizeof(Quick) <= 32, "selection state");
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
static __attribute__((noinline)) int master_ready(void) {
    return B10 <= 1 && MEM8(0x20000be3) == 1 && MEM8(0x20000828) == 3 && !MEM8(0x20000db4) &&
           !MEM8(0x20000bdd) && !MEM8(0x20000bde) && !MEM8(0x20000b86) && !MEM8(0x20000b70) &&
           !MEM8(0x20000ab7) && !PTR(0x1000ffbc) && !PTR(0x1000fa78);
}
static int wheel_live(void) {
    return M10 && !STATE->page && master_ready();
}
static __attribute__((noinline)) int gr_live(void) {
    return !M10 && STATE->page <= 1 && master_ready();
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
static void gr_layout(int reset) {
    void *root = PTR(0x200019e8);
    if (!gr_live() || !root || !NATIVE(int (*)(void *), 0x804e4b4)(root))
        return;
    uint8_t *attr = *(uint8_t **)((uint8_t *)root + 8);
    if (!attr || *(unsigned *)(attr + 4) != 16 + B10)
        return;
    if (!reset && Q->root == root)
        return;
    Q->root = root;
    attr[24] &= ~3u; // LV_SCROLLBAR_MODE_OFF on Gr master list
    void **rows = *(void ***)attr;
    unsigned mask = visible_mask();
    for (unsigned i = 0; i < 16 + B10; i++) {
        unsigned g = i + 1 - B10;
        void *row = rows[i];
        if (mask >> g & 1)
            NATIVE(void (*)(void *, unsigned), 0x804c0be)(row, 1);
        else
            NATIVE(void (*)(void *, unsigned), 0x804b792)(row, 1);
    }
    if (reset || Q->hidden) {
        if (Q->hidden)
            mute_hidden();
        int span = ringHeight();
        *(int16_t *)(attr + 18) = -span;
        placeRows(root, span);
        if (mask) {
            unsigned first = first_group(mask);
            if (STATE->page == 1 && (mask & ~1u))
                first = first_group(mask & ~1u);
            NATIVE(void (*)(void *), 0x804842c)(rows[first + B10 - 1]);
        }
        invalidate(root);
    }
}
#define HIDE_BASE  0x0800A800u
#define HIDE_SLOTS 512u
#define HIDE_MAGIC 0xA5000000u

static __attribute__((noinline)) unsigned hidden_flash(int write) {
    const volatile uint32_t *p = (const volatile uint32_t *)HIDE_BASE;
    unsigned cur = 0, idx = 0;
    for (; idx < HIDE_SLOTS; idx++) {
        uint32_t w = p[idx];
        if (!~w)
            break;
        if ((w >> 17) == (HIDE_MAGIC >> 17))
            cur = w & 0x1FFFFu;
    }
    unsigned val = Q->hidden & 0x1FFFFu;
    if (!write || cur == val || idx >= HIDE_SLOTS)
        return cur;
    uint32_t pm, fb = IS_R ? 0x08019CF0u : 0x08019DA8u;
    __asm__ volatile("mrs %0, primask\n\tcpsid i" : "=r"(pm)::"memory");
    if (!NATIVE(int (*)(void), fb + 216)()) {
        *(volatile uint32_t *)0x40023C0C = 0xF3;
        NATIVE(int (*)(uint32_t, uint32_t, uint32_t, uint32_t), fb + 20)(
            2, (uint32_t)(p + idx), HIDE_MAGIC | val, 0);
        NATIVE(void (*)(void), fb)();
    }
    __asm__ volatile("msr primask, %0" ::"r"(pm) : "memory");
    return val;
}

int preserve_hidden(void) {
    int rc = NATIVE(int (*)(void), IS_R ? 0x80aa1d0 : 0x80a85d8)();
    hidden_flash(1);
    return rc;
}

static __attribute__((noinline)) void mute_hidden(void) {
    for (unsigned g = 1 - B10; g < 17; g++)
        if (Q->hidden >> g & 1) {
            if (W->ready) {
                W->p[g].power |= 128;
                if (g)
                    W->dirty |= 1u << (g - 1);
            }
            if (g <= 4) {
                unsigned j = g + B10 - 1;
                MEM8(0x20000afa + j) = MEM8(0x1000ffc0 + j * 6) = 2;
            } else {
                MEM8(0x1000ffa0 + 2 * (g - 5)) = 2;
                MEM16(0x1000ff90) |= 1u << (g - 5);
            }
        }
}

static void hide_groups(unsigned hidden) {
    Q->hidden = hidden & available();
    hidden_flash(1);
    Q->root = 0;
    mute_hidden();
    W->sel = next_group(W->sel, 0, visible_mask());
    W->top = first_group(visible_mask() & ~1u);
    if (M10 && W->ready)
        mirror10();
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
            hide_groups(~Q->draft);
            if (W->panel == 2 && (visible_mask() & ~1u)) {
                W->sel = W->top;
                W->focus = 0;
                zoom_window();
            } else
                W->panel = W->focus = 0;
            gr_layout(1);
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
static int quick_hit(int x, int y) {
    return y >= 130 ? (x < 64 ? CANCEL : ACCEPT)
                    : bound((y - 2) / 43, 0, 2) * 6 + bound(x / 52, 0, 5);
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
        if (!down || y < 30 || (x >= 48 && visible_mask()) || STATE->pressed)
            return 0;
        Q->gx = x;
        Q->gy = y;
        Q->grPress = 1;
        Q->grMoved = 0;
    } else {
        int dx = x - Q->gx, dy = y - Q->gy, ady = magnitude(dy);
        if (STATE->page == 0 && Q->gx < 48 && dx >= 26 && dx >= ady + 12 && dx * 2 >= ady * 3) {
            Q->grPress = 0;
            open_quick();
            return 1;
        }
        if (magnitude(dx) > 15 || ady > 15)
            Q->grMoved = 1;
    }
    // Preserve the original zoom page's edge return and vertical scroll.
    if (STATE->page == 1 && (down || Q->grMoved)) {
        if (!down)
            Q->grPress = 0;
        return 0;
    }
    if (!down) {
        Q->grPress = 0;
        if (!Q->grMoved) {
            if (STATE->page == 1)
                STATE->pressed = STATE->lock = 0;
            open_quick();
        }
    }
    return 1;
}
