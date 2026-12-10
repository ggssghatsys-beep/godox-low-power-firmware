/* Select-Light 5-row grid (M-9 + 3-col All) with no visible title and native OEM back icon. */
#include "backend.h"
typedef void Obj;
typedef struct { Obj *target, *current; uint8_t code, pad[3]; void *data; } Event;
extern Obj *panel(Obj*,int,int,int,int,int), *tile(Obj*,int,int,int,int,int,int);
extern Obj *label(Obj*,int,int,int,const void*,int,const char*), *child(Obj*,int), *group(void);
extern void *resize_mem(void*,unsigned), *listen(Obj*,void (*)(Event*),unsigned,void*);
typedef struct Timer { unsigned period, last_run; void (*callback)(struct Timer *); void *data; } Timer;
extern Timer *timer_create(void (*)(Timer *),unsigned,void *);
extern void timer_delete(Timer *);
extern void release_mem(void*), erase(Obj*), text(Obj*,const char*), focus(Obj*), add(Obj*,Obj*);
extern void hide(Obj*,unsigned), show(Obj*,unsigned), bg(Obj*,int,int), opacity(Obj*,int,int), color(Obj*,unsigned,unsigned);
extern volatile uint8_t role, control, ui_busy;
extern const char font, back_font, back_symbol;
typedef struct {
    struct select_light_session session;
    unsigned mask;
    enum { READY, APPLY, EXIT } pending;
    Timer *timer;
    Obj *root, *source, *grid, *status;
} Picker;

int select_light_available(void) { return role == 3 && (control & 3) != 2; }
void select_light_caption(Obj *t) { text(child(t, 0), "Select"); }

static void destroy(Picker *p) {
    if (p->timer) timer_delete(p->timer);
    release_mem(p);
}
static void cleanup(Event *e) {
    Picker *p = e->data;
    p->root = 0;
    p->pending = EXIT;
    if (select_light_exit(&p->session) != SELECT_LIGHT_RETRY) destroy(p);
}
static void paint(Picker *p) {
    /* child(root, 0)=status, 1=M(disabled), 2..17=A..9, 18=All, 19=Back */
    for (unsigned i = 0; i < 16; i++) {
        Obj *k = child(p->root, 2 + i);
        int on = (p->mask & (1u << i)) != 0;
        bg(k, on ? 0x3162 : 0x2124, 0);
        color(child(k, 0), on ? 0xfec0 : 0xffff, 0);
    }
    Obj *all_k = child(p->root, 18);
    int all_on = p->mask == 0xffff;
    bg(all_k, all_on ? 0x3162 : 0x2124, 0);
    color(child(all_k, 0), all_on ? 0xfec0 : 0xffff, 0);
    text(p->status, "");
}
static void close_page(Picker *p) {
    Obj *source = p->source;
    show(p->grid, 1);
    erase(p->root);
    focus(source);
}
static void advance(Picker *p) {
    int closing = p->pending == EXIT;
    int rc = closing ? select_light_exit(&p->session) : select_light_enter(&p->session, p->mask);
    if (!p->root) {
        if (rc != SELECT_LIGHT_RETRY) destroy(p);
        return;
    }
    if (rc == SELECT_LIGHT_RETRY) { text(p->status, "Busy"); return; }
    p->pending = READY;
    if (closing || rc == SELECT_LIGHT_CONTEXT) { close_page(p); return; }
    ((uint32_t*)p->source)[4] = p->mask + 1;
    paint(p);
}
static void retry(Timer *timer) {
    Picker *p = timer->data;
    if (p->pending != READY) advance(p);
}
static void input(Event *e) {
    Picker *p = e->data;
    if (ui_busy || e->target != e->current) return;
    unsigned i = 0;
    while (i < 19 && child(p->root, 1 + i) != e->current) i++;
    if (i >= 19 || i == 0) return; /* 0 = M (non-remote) */
    if (i == 18) p->pending = EXIT; /* Back */
    else {
        if (p->pending != READY) return;
        if (i == 17) p->mask = p->mask == 0xffff ? 0 : 0xffff; /* All / Clear All */
        else p->mask ^= 1u << (i - 1);
        p->pending = APPLY;
    }
    advance(p);
}
void select_light_open(Obj *source) {
    Picker *p = resize_mem(0, sizeof(*p));
    if (!p) return;
    for (unsigned i = 0; i < sizeof(*p); i++) ((volatile uint8_t*)p)[i] = 0;
    p->mask = (((uint32_t*)source)[4] - 1) & 0xffff;
    p->source = source;
    p->grid = ((Obj**)source)[1];
    p->root = panel(((Obj**)p->grid)[1], 1, 0, 0, 480, 360);
    if (!p->root) { release_mem(p); return; }
    if (!listen(p->root, cleanup, 33, p)) { erase(p->root); release_mem(p); return; }
    bg(p->root, 0, 0); opacity(p->root, 255, 0); show(p->root, 0x8810);
    p->status = label(p->root, 1, 18, 10, &font, 0xfec0, "");
    if (!p->status) { erase(p->root); return; }

    /* 5 rows x 4 cols: [0]=M, [1..16]=A..9, [17]=All (spans 3 cols), [18]=OEM Back */
    for (unsigned i = 0; i < 19; i++) {
        char letter[2] = { i < 17 ? "MABCDEF0123456789"[i] : 0, 0 };
        const char *name = i == 17 ? "All" : i == 18 ? &back_symbol : letter;
        int col = (int)(i % 4), row = (int)(i / 4);
        int x = i == 18 ? 404 : 12 + 116 * col;
        int y = i == 18 ? 2 : 52 + 60 * row;
        int w = i == 18 ? 68 : i == 17 ? 342 : 110;
        int h = i == 18 ? 44 : 54;
        Obj *key = tile(p->root, 1, x, y, w, h, 1);
        Obj *lbl = key ? label(key, 9, 0, 0, i == 18 ? &back_font : &font, 65535, name) : 0;
        if (!key || !lbl) { erase(p->root); return; }
        if (i == 0) {
            bg(key, 0x1082, 0); color(lbl, 0x632c, 0); show(key, 2); /* non-clickable M */
        } else {
            if (i == 18) bg(key, 0x0000, 0);
            if (!listen(key, input, 4, p)) { erase(p->root); return; }
            add(group(), key);
        }
    }
    p->timer = timer_create(retry, 80, p);
    if (!p->timer) { erase(p->root); return; }
    hide(p->grid, 1);
    focus(child(p->root, 2)); /* focus A */
    p->pending = APPLY;
    advance(p);
}
