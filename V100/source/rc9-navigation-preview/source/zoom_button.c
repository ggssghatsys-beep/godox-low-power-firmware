#include <stdint.h>

typedef void (*Callback)(void *);

typedef struct {
    void *children, *reserved, *group;
    Callback *events;
} ObjectDetails;

typedef struct Object {
    void *class;
    struct Object *parent;
    ObjectDetails *details;
    void *styles;
    uint32_t data;
} Object;

#define BYTE(address) (*(const volatile uint8_t *)(address))
#define OBJECT(address) (*(Object *const volatile *)(address))

enum {
    CLICKED = 4,
    MAIN_GR = 1,
    MASTER = 3,
};

extern int previous_dispatch(Object *, unsigned, void *);
#ifdef RC9_NIKON
extern int enter_group_zoom(void);
#else
extern void switch_group_zoom(Object *, unsigned);
#endif

__asm__(".pushsection .zoom_button_hook,\"ax\",%progbits\n"
        ".thumb\n"
        "b.w zoom_button_dispatch\n"
        ".popsection\n");

int zoom_button_dispatch(Object *target, unsigned event, void *param)
{
    if (event != CLICKED || !target || target != OBJECT(RC9_ZOOM_TILE) ||
        BYTE(RC9_UI + 7) != MAIN_GR || BYTE(RC9_ROLE) != MASTER)
        return previous_dispatch(target, event, param);

    Object *root = OBJECT(RC9_UI + 0x68);
    if (!root || target->parent != root || (root->data & 0xfe000000u) == 0x5a000000u)
        return previous_dispatch(target, event, param);

#ifdef RC9_NIKON
    enter_group_zoom();
#else
    Object *list = OBJECT(RC9_GR_LIST);
    if (!BYTE(RC9_UI + 2) && !root->data && list && list->parent == root &&
        list->details && list->details->events &&
        list->details->events[0] == (Callback)RC9_GR_PAINT)
        switch_group_zoom(root, 1);
#endif
    return 1;
}
