/* Called in the RC1 Step hook once the drawer producers have finished. */
#include <stdint.h>

typedef void Obj;
typedef struct { Obj *target, *current; uint8_t code; } Event;
extern Obj *child(Obj *, int);
extern void *listen(Obj *, void (*)(Event *), unsigned, void *);
extern void size(Obj *, int, int), show(Obj *, unsigned);
extern volatile uint8_t drawer_ui[];
extern void install_step(void), select_light_open(Obj *), select_light_caption(Obj *);
extern int select_light_available(void);

enum { FIRST_SHORTCUT = 6, SELECT = 10, SYNC = 11 };
static Obj *grid(void) { return *(Obj *volatile *)(drawer_ui + 0x8c); }
static int hidden(Obj *o) { return ((uint32_t *)o)[7] & 1; }

static void open_selected(Event *e) {
    Obj *g = grid();
    if (e->code == 4 && e->target == e->current && !drawer_ui[2] && drawer_ui[7] == 5 &&
        select_light_available() && g && !hidden(g) && child(g, SELECT) == e->current &&
        !hidden(e->current) && !(*(uint16_t *)((char *)e->current + 0x20) & 128))
        select_light_open(e->current);
}

void install_select_light(void) {
    install_step();
    Obj *g = grid();
    if (!g || !select_light_available()) return;
    Obj *b = child(g, SELECT);
    /* Hidden Clear was constructed and group-added by Groups, without its OEM
     * action listener. A visible object here belongs to another producer. */
    if (!b || !hidden(b) || !child(b, 0) || !child(g, SYNC) || child(g, SYNC+1)) return;
    for (int i = FIRST_SHORTCUT; i <= SYNC; ++i)
        if (i != SELECT && hidden(child(g, i))) return;
    if (!listen(b, open_selected, 4, 0)) return;
    for (int i = FIRST_SHORTCUT; i <= SYNC; ++i) size(child(g, i), 142, 34);
    select_light_caption(b);
    show(b, 1);
}
