#include <stdint.h>

typedef struct Obj {
    void *cls;
    void *parent;
    void *spec;
    void *styles;
    uint32_t data;
} Obj;
typedef struct { void (*callback)(void *); void *data; unsigned filter; } Listener;
typedef struct { unsigned origin, origin_key, parked, key, point, tracking, pending; } Router;

#define WORD(address) (*(volatile uint32_t *)(address))
#define BYTE(address) (*(volatile uint8_t *)(address))
#define SLOT(address) (*(Obj *volatile *)(address))
#define SCENE BYTE(0x200005af)
#define BUSY BYTE(0x200005aa)
#define DRAWER SLOT(0x20000634)
#define WHEEL SLOT(0x200009f0)

extern Obj *child(Obj *, int);
extern void navigate(unsigned, unsigned), lamp_pane(void *, unsigned), lamp_leave(void *, Obj *, unsigned);
extern void zoom_leave(void), send_event(Obj *, unsigned, Obj *);
extern Router *gesture_state(void);
extern uint8_t *step_state(void);
extern void stop_release(void);

static __attribute__((noinline)) Listener *listener(Obj *object) {
    return object && object->spec ? *(Listener **)((char *)object->spec + 12) : 0;
}

static __attribute__((noinline)) void click(Obj *panel, int index) {
    send_event(child(panel, index), 4, WHEEL);
}

void park_home(unsigned scene, unsigned mode, unsigned kind) {
    navigate(scene, mode);
    if (SCENE == 1) {
        Router *router = gesture_state();
        if (router) router->parked = kind;
    }
}

void restore_extra(Router *router) {
    unsigned kind = router->key = router->parked;
    router->parked = 0;
    stop_release();
    if (kind == 5) {
        navigate(6, 5);
        uint8_t *step = step_state();
        if (step) step[12] = 5;
        return;
    }
    navigate(5, 0);
}

void after_transition(void) {
    BUSY = BYTE(0x200005b3) = 0;
    if (SCENE != 5 || !DRAWER) return;
    uint8_t *session = (void *)WORD(0x1000fe84);
    if (!session) return;
    Router *router = (Router *)(session + 100);
    unsigned kind = router->key;
    if (router->parked || router->pending != 2 || (kind != 4 && kind != 6)) return;
    router->key = router->pending = 0;
    click(DRAWER, kind == 4 ? 10 : 8);
    if (kind == 6) {
        Obj *panel = child(SLOT(0x2000060c), -1);
        Listener *input = listener(panel);
        if (input && (uintptr_t)input->callback == 0x08084a75) lamp_pane(input->data, 2);
    }
}

int drawer_back(void) {
    Obj *panel = child(SLOT(0x2000060c), -1);
    if (!panel || panel == DRAWER) {
        navigate(BYTE(0x200005ae), 6);
        return 1;
    }
    Listener *input = listener(panel);
    if (!input) return 0;
    int index;
    switch ((uintptr_t)input->callback) {
    case 0x0807f661: index = 4; break;
    case 0x08084499: index = 19; break;
    case 0x08084a75: {
        unsigned view = ((uint8_t *)input->data)[25];
        if (view) lamp_pane(input->data, 0);
        else lamp_leave(input->data, WHEEL, 0);
        return 1;
    }
    case 0x080bc405:
        WORD(WORD(0x1000fe84) + 124) = 0;
        index = child(panel, 17) ? 17 : 0;
        break;
    default: return 0;
    }
    click(panel, index);
    return 1;
}
