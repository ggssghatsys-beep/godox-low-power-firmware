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

typedef struct Obj {
    void *cls;
    struct Obj *parent;
    void *spec, *styles;
    uint32_t data;
} Obj;
typedef struct { const void *driver; uint8_t state, flags; uint16_t pad; int16_t x, y; } Touch;
extern Obj *child(Obj *, int), *group(void);
extern void focus(Obj *), editing(Obj *, int), invalidate(Obj *);
extern void navigate(unsigned, unsigned);
extern void zoom_paint(void *);
extern int original_event(Obj *, unsigned, void *);
extern int zoom_touch(Obj *, unsigned, Touch *, Obj *), zoom_encoder(Obj *, unsigned, void *, Obj *);
static void (**list_callback(void))(void *) {
    return *(void (***)(void *))((char *)(*(Obj *volatile *)(0x20001600))->spec + 12);
}
static __attribute__((noinline)) void switch_zoom(Obj *root, unsigned enabled) {
    *list_callback() = enabled ? zoom_paint : (void (*)(void *))0x807e825;
    root->data = enabled ? 0x5a000000u : 0;
    editing(group(), 0);
    if (enabled) focus(child((*(Obj *volatile *)(0x20001600)), 0));
    invalidate((*(Obj *volatile *)(0x20001600)));
}
void zoom_leave(void) {
    switch_zoom((*(Obj *volatile *)(0x2000064c)), 0);
}
static Obj *drawer(void) {
    Obj *root = (*(Obj *volatile *)(0x20000648));
    Obj *tiles = (*(Obj *volatile *)(0x20000670));
    return root && tiles && child(root, -1) == tiles ? tiles : 0;
}
int rollout_back(void) {
    Obj *root = (*(Obj *volatile *)(0x2000064c));
    if (root && (*(volatile uint8_t *)(0x200005eb)) == 1 && (root->data & 0xfe000000u) == 0x5a000000u) {
        if (!(*(volatile uint8_t *)(0x200005e6))) switch_zoom(root, 0);
        return 1;
    }
    if ((*(volatile uint8_t *)(0x200005eb)) == 5 && drawer()) {
        if (!(*(volatile uint8_t *)(0x200005e6))) navigate((*(volatile uint8_t *)(0x200005eb -1)), 6);
        return 1;
    }
    return 0;
}
void rollout_gr_drawer(void) {
    if ((*(volatile uint8_t *)(0x200005eb)) != 1 || (*(volatile uint8_t *)(0x2000038c)) != 3) navigate(5, 6);
}
Obj *zoom_list_row(Obj *obj) {
    Obj *list = (*(Obj *volatile *)(0x20001600));
    while (obj && obj->parent != list) obj = obj->parent;
    return obj;
}
unsigned zoom_row_index(Obj *row) {
    Obj **rows = *(Obj ***)(*(Obj *volatile *)(0x20001600))->spec;
    unsigned index = 0;
    while (rows[index] != row) ++index;
    return index;
}
static __attribute__((noinline)) int drawer_swipe(Obj *target, unsigned event, Touch *device) {
    Obj *tiles = drawer();
    if (!tiles || (target != tiles && target->parent != tiles)) return 0;
    unsigned x = device->x;
    if (event == 1) {
        tiles->data = x < 32 || (x >= 456 && x < 480) ? 0x10000000u | ((unsigned)device->y << 9) | x : 0;
    } else if (event == 3 || event == 8) {
        uint32_t state = tiles->data;
        tiles->data = 0;
        if (event == 8 && state & 0x10000000u) {
            int start = state & 511;
            int dx = (int)x - start;
            int dy = device->y - (int)((state >> 9) & 511);
            if (start >= 456) dx = -dx;
            if (dx > 48 && dx > 2 * (dy < 0 ? -dy : dy)) {
                device->flags |= 2;
                navigate((*(volatile uint8_t *)(0x200005eb -1)), 6);
                return 1;
            }
        }
    }
    return 0;
}
int zoom_dispatch(Obj *target, unsigned event, void *param) {
    Obj *root = (*(Obj *volatile *)(0x2000064c));
    Touch *device = (Touch *)(*(Obj *volatile *)(0x20000a28));
    if (target && root && (*(volatile uint8_t *)(0x200005eb)) == 1) {
        uint32_t state = root->data;
        if ((state & 0xfe000000u) == 0x5a000000u) {
            if (event == 12 || event == 28) return 1;
            if (event <= 8 || event == 13) {
                if (device && device == param) return zoom_touch(target, event, device, root);
                return zoom_encoder(target, event, param, root);
            }
        } else if (event <= 8 && device && device == param && (*(volatile uint8_t *)(0x2000038c)) == 3 && !(*(volatile uint8_t *)(0x200005e6))) {
            if (event == 1) {
                unsigned x = device->x;
                if ((x < 32 || (x >= 456 && x < 480)) && !state && (*(Obj *volatile *)(0x20001600)) && *list_callback() == (void (*)(void *))0x807e825) {
                    root->data = 0x10000000u | ((unsigned)device->y << 9) | (unsigned)device->x;
                    return 1;
                }
            } else if (state & 0x10000000u) {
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
    } else if (target && (*(volatile uint8_t *)(0x200005eb)) == 5 && device && device == param &&
               (event == 1 || event == 3 || event == 8) && drawer_swipe(target, event, device)) {
        return 1;
    }
    return original_event(target, event, param);
}
