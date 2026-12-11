#include <stdint.h>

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

#define SLOT(addr) (*(Obj *volatile *)(addr))
#define BYTE(addr) (*(volatile uint8_t *)(addr))
#define GR SLOT(0x20000610)
#define LIST SLOT(0x200015c4)
#define TILE SLOT(0x20001768)
#define DRAWER SLOT(0x20000634)
#define SCENE BYTE(0x200005af)
#define HEAD BYTE(0x200004da)
#define AUTO_CODE BYTE(0x200004dc)
#define TAG 0x5a000000u
#define TAG_MASK 0xfe000000u
#define CONTACT (1u << 22)
#define DRAG (1u << 23)
#define VERTICAL (1u << 24)
#define EDIT (1u << 18)

extern Obj *child(Obj *, int), *group(void), *focused(Obj *);
extern void editing(Obj *, int), focus(Obj *), tile_caption(int), invalidate(Obj *);
extern int eligible_gr(void);
extern int set_zoom(unsigned, unsigned), get_zoom(unsigned), original_event(Obj *, unsigned, void *);
static void (**list_callback(void))(Event *) {
    return *(void (***)(Event *))((char *)LIST->spec + 12);
}

extern void zoom_paint(Event *event);

static __attribute__((noinline)) void switch_zoom(Obj *root, unsigned enabled) {
    *list_callback() = enabled ? zoom_paint : (void (*)(Event *))0x0807ea75;
    root->data = enabled ? TAG : 0;
    editing(group(), 0);
    if (enabled) focus(child(LIST, 0));
    tile_caption(enabled);
    invalidate(LIST);
}

int zoom_enter(void) {
    Obj *root = GR;
    Obj *list = LIST;
    if (SCENE != 1 || BYTE(0x200005aa) || !root || root->data || !list ||
        SLOT(0x20001bbc) || !eligible_gr()) return 0;
    if (*list_callback() != (void (*)(Event *))0x0807ea75) return 0;
    switch_zoom(root, 1);
    return 1;
}

void zoom_leave(void) {
    switch_zoom(GR, 0);
}

Obj *zoom_list_row(Obj *row) {
    Obj *list = LIST;
    while (row && row->parent != list) row = row->parent;
    return row;
}

unsigned zoom_row_index(Obj *row) {
    Obj **rows = *(Obj ***)LIST->spec;
    unsigned idx = 0;
    while (rows[idx] != row) ++idx;
    return idx;
}

extern int zoom_touch(Obj *, unsigned, Obj *, Obj *), zoom_encoder(Obj *, unsigned, void *, Obj *);
extern int drawer_back(void);

static __attribute__((noinline)) int drawer_touch(Obj *target, unsigned event, Touch *device) {
    Obj *drawer = DRAWER;
    if (!drawer || (target != drawer && target->parent != drawer)) return 0;
    if (event == 1) {
        unsigned x = device->x;
        drawer->data = (x < 32 || (x >= 456 && x < 480)) ? CONTACT | ((unsigned)device->y << 9) | x : 0;
    } else if (event == 3 || event == 8) {
        unsigned entry = drawer->data;
        drawer->data = 0;
        if (event == 8 && entry & CONTACT) {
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
    Obj *root = GR;
    if (target && root && SCENE == 1) {
        Obj *device = SLOT(0x200009ec);
        if ((root->data & TAG_MASK) == TAG) {
            if (event == 28) return 1;
            if (event <= 8 || event == 13) {
                if (device && device == SLOT(0x20000a10)) return zoom_touch(target, event, device, root);
                return zoom_encoder(target, event, param, root);
            }
        } else if (event <= 8 && device == param && target->parent == root && target->box.x2 == 31) {
            target = root;
        }
    } else if (target && SCENE == 5 && (event == 1 || event == 3 || event == 8)) {
        Obj *device = SLOT(0x200009ec);
        if (device && device == SLOT(0x20000a10) && drawer_touch(target, event, (Touch *)device)) return 1;
    }
    return original_event(target, event, param);
}
