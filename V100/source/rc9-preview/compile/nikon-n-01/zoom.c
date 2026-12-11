typedef long long int int64_t;
typedef long long unsigned int uint64_t;
typedef int64_t int_least64_t;
typedef uint64_t uint_least64_t;
typedef int64_t int_fast64_t;
typedef uint64_t uint_fast64_t;
typedef int int32_t;
typedef unsigned int uint32_t;
typedef int32_t int_least32_t;
typedef uint32_t uint_least32_t;
typedef int32_t int_fast32_t;
typedef uint32_t uint_fast32_t;
typedef short int16_t;
typedef unsigned short uint16_t;
typedef int16_t int_least16_t;
typedef uint16_t uint_least16_t;
typedef int16_t int_fast16_t;
typedef uint16_t uint_fast16_t;
typedef signed char int8_t;
typedef unsigned char uint8_t;
typedef int8_t int_least8_t;
typedef uint8_t uint_least8_t;
typedef int8_t int_fast8_t;
typedef uint8_t uint_fast8_t;
typedef int intptr_t;
typedef unsigned int uintptr_t;
typedef long long int intmax_t;
typedef long long unsigned int uintmax_t;

typedef struct { int16_t x1, y1, x2, y2; } Area;
typedef struct Obj {
    void *cls;
    struct Obj *parent;
    void *spec, *styles;
    uint32_t data;
    Area box;
} Obj;
typedef struct { const uint8_t *type; uint8_t state, flags; uint16_t reserved; int16_t x, y; } Touch;
typedef struct { Obj *target, *current; unsigned code; void *user, *param; } Event;
extern Obj *child(Obj *, int), *group(void), *focused(Obj *);
extern void editing(Obj *, int), focus(Obj *), tile_caption(int), invalidate(Obj *);
extern int eligible_gr(void);
extern int set_zoom(unsigned, unsigned), get_zoom(unsigned), original_event(Obj *, unsigned, void *);
static void (**list_callback(void))(Event *) {
    return *(void (***)(Event *))((char *)(*(Obj *volatile *)(0x200015c4))->spec + 12);
}
extern void zoom_paint(Event *event);
static __attribute__((noinline)) void switch_zoom(Obj *root, unsigned enabled) {
    *list_callback() = enabled ? zoom_paint : (void (*)(Event *))0x0807ea75;
    root->data = enabled ? 0x5a000000u : 0;
    editing(group(), 0);
    if (enabled) focus(child((*(Obj *volatile *)(0x200015c4)), 0));
    tile_caption(enabled);
    invalidate((*(Obj *volatile *)(0x200015c4)));
}
int zoom_enter(void) {
    Obj *root = (*(Obj *volatile *)(0x20000610));
    Obj *list = (*(Obj *volatile *)(0x200015c4));
    if ((*(volatile uint8_t *)(0x200005af)) != 1 || (*(volatile uint8_t *)(0x200005aa)) || !root || root->data || !list ||
        (*(Obj *volatile *)(0x20001bbc)) || !eligible_gr()) return 0;
    if (*list_callback() != (void (*)(Event *))0x0807ea75) return 0;
    switch_zoom(root, 1);
    return 1;
}
void zoom_leave(void) {
    switch_zoom((*(Obj *volatile *)(0x20000610)), 0);
}
Obj *zoom_list_row(Obj *row) {
    Obj *list = (*(Obj *volatile *)(0x200015c4));
    while (row && row->parent != list) row = row->parent;
    return row;
}
unsigned zoom_row_index(Obj *row) {
    Obj **rows = *(Obj ***)(*(Obj *volatile *)(0x200015c4))->spec;
    unsigned idx = 0;
    while (rows[idx] != row) ++idx;
    return idx;
}
extern int zoom_touch(Obj *, unsigned, Obj *, Obj *), zoom_encoder(Obj *, unsigned, void *, Obj *);
extern int drawer_back(void);
static __attribute__((noinline)) int drawer_touch(Obj *target, unsigned event, Touch *device) {
    Obj *drawer = (*(Obj *volatile *)(0x20000634));
    if (!drawer || (target != drawer && target->parent != drawer)) return 0;
    if (event == 1) {
        unsigned x = device->x;
        drawer->data = (x < 32 || (x >= 456 && x < 480)) ? (1u << 22) | ((unsigned)device->y << 9) | x : 0;
    } else if (event == 3 || event == 8) {
        unsigned entry = drawer->data;
        drawer->data = 0;
        if (event == 8 && entry & (1u << 22)) {
            int x = entry & 511;
            int dx = device->x - x;
            int dy = device->y - (int)((entry >> 9) & 511);
            int across = x < 32 ? dx : -dx;
            if (across > 48 && across > 2 * (dy < 0 ? -dy : dy)) {
                device->flags |= 2;
                return drawer_back();
            }
        }
    }
    return 0;
}
int zoom_dispatch(Obj *target, unsigned event, void *param) {
    Obj *root = (*(Obj *volatile *)(0x20000610));
    if (target && root && (*(volatile uint8_t *)(0x200005af)) == 1) {
        Obj *device = (*(Obj *volatile *)(0x200009ec));
        if ((root->data & 0xfe000000u) == 0x5a000000u) {
            if (event == 28) return 1;
            if (event <= 8 || event == 13) {
                if (device && device == (*(Obj *volatile *)(0x20000a10))) return zoom_touch(target, event, device, root);
                return zoom_encoder(target, event, param, root);
            }
        } else if (event <= 8 && device == param && target->parent == root && target->box.x2 == 31) {
            target = root;
        }
    } else if (target && (*(volatile uint8_t *)(0x200005af)) == 5 && (event == 1 || event == 3 || event == 8)) {
        Obj *device = (*(Obj *volatile *)(0x200009ec));
        if (device && device == (*(Obj *volatile *)(0x20000a10)) && drawer_touch(target, event, (Touch *)device)) return 1;
    }
    return original_event(target, event, param);
}
