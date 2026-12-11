#include <stdint.h>

typedef struct Obj {
    void *cls;
    struct Obj *parent;
    void *spec, *styles;
    uint32_t data;
} Obj;

typedef struct { const void *driver; uint8_t state, flags; uint16_t pad; int16_t x, y; } Touch;

#define SLOT(address) (*(Obj *volatile *)(address))
#define BYTE(address) (*(volatile uint8_t *)(address))
#define GR SLOT(RC9_GR_ROOT)
#define LIST SLOT(RC9_GR_LIST)
#define TAG 0x5a000000u
#define TAG_MASK 0xfe000000u
#define EDGE 0x10000000u

extern Obj *child(Obj *, int), *group(void);
extern void focus(Obj *), editing(Obj *, int), invalidate(Obj *);
extern void navigate(unsigned, unsigned);
extern void zoom_paint(void *);
extern int original_event(Obj *, unsigned, void *);
extern int zoom_touch(Obj *, unsigned, Touch *, Obj *), zoom_encoder(Obj *, unsigned, void *, Obj *);

static void (**list_callback(void))(void *) {
    return *(void (***)(void *))((char *)LIST->spec + 12);
}

static __attribute__((noinline)) void switch_zoom(Obj *root, unsigned enabled) {
    *list_callback() = enabled ? zoom_paint : (void (*)(void *))RC9_GR_PAINT;
    root->data = enabled ? TAG : 0;
    editing(group(), 0);
    if (enabled) focus(child(LIST, 0));
    invalidate(LIST);
}

void zoom_leave(void) {
    switch_zoom(GR, 0);
}

static Obj *drawer(void) {
    Obj *root = SLOT(RC9_DRAWER_ROOT);
    Obj *tiles = SLOT(RC9_DRAWER);
    return root && tiles && child(root, -1) == tiles ? tiles : 0;
}

int rollout_back(void) {
    Obj *root = GR;
    if (root && BYTE(RC9_SCENE) == 1 && (root->data & TAG_MASK) == TAG) {
        if (!BYTE(RC9_BUSY)) switch_zoom(root, 0);
        return 1;
    }
    if (BYTE(RC9_SCENE) == 5 && drawer()) {
        if (!BYTE(RC9_BUSY)) navigate(BYTE(RC9_SCENE-1), 6);
        return 1;
    }
    return 0;
}

void rollout_gr_drawer(void) {
    if (BYTE(RC9_SCENE) != 1 || BYTE(RC9_ROLE) != 3) navigate(5, 6);
}

Obj *zoom_list_row(Obj *obj) {
    Obj *list = LIST;
    while (obj && obj->parent != list) obj = obj->parent;
    return obj;
}

unsigned zoom_row_index(Obj *row) {
    Obj **rows = *(Obj ***)LIST->spec;
    unsigned index = 0;
    while (rows[index] != row) ++index;
    return index;
}

static __attribute__((noinline)) int drawer_swipe(Obj *target, unsigned event, Touch *device) {
    Obj *tiles = drawer();
    if (!tiles || (target != tiles && target->parent != tiles)) return 0;
    unsigned x = device->x;
    if (event == 1) {
        tiles->data = x < 32 || (x >= 456 && x < 480) ? EDGE | ((unsigned)device->y << 9) | x : 0;
    } else if (event == 3 || event == 8) {
        uint32_t state = tiles->data;
        tiles->data = 0;
        if (event == 8 && state & EDGE) {
            int start = state & 511;
            int dx = (int)x - start;
            int dy = device->y - (int)((state >> 9) & 511);
            if (start >= 456) dx = -dx;
            if (dx > 48 && dx > 2 * (dy < 0 ? -dy : dy)) {
                device->flags |= 2;
                navigate(BYTE(RC9_SCENE-1), 6);
                return 1;
            }
        }
    }
    return 0;
}

int zoom_dispatch(Obj *target, unsigned event, void *param) {
    Obj *root = GR;
    Touch *device = (Touch *)SLOT(RC9_TOUCH);
    if (target && root && BYTE(RC9_SCENE) == 1) {
        uint32_t state = root->data;
        if ((state & TAG_MASK) == TAG) {
            if (event == 12 || event == 28) return 1;
            if (event <= 8 || event == 13) {
                if (device && device == param) return zoom_touch(target, event, device, root);
                return zoom_encoder(target, event, param, root);
            }
        } else if (event <= 8 && device && device == param && BYTE(RC9_ROLE) == 3 && !BYTE(RC9_BUSY)) {
            if (event == 1) {
                unsigned x = device->x;
                if ((x < 32 || (x >= 456 && x < 480)) && !state && LIST && *list_callback() == (void (*)(void *))RC9_GR_PAINT) {
                    root->data = EDGE | ((unsigned)device->y << 9) | (unsigned)device->x;
                    return 1;
                }
            } else if (state & EDGE) {
                if (event == 3 || event == 8) root->data = 0;
                if (event == 8) {
                    int start = state & 511;
                    int dx = device->x - start;
                    int dy = device->y - (int)((state >> 9) & 511);
                    if (start >= 456) dx = -dx;
                    if (dx > 48 && dx > 2 * (dy < 0 ? -dy : dy)) {
                        device->flags |= 2;
                        if (start < 32) navigate(5, 6);
                        else switch_zoom(root, 1);
                    }
                }
                return 1;
            }
        }
    } else if (target && BYTE(RC9_SCENE) == 5 && device && device == param &&
               (event == 1 || event == 3 || event == 8) && drawer_swipe(target, event, device)) {
        return 1;
    }
    return original_event(target, event, param);
}
