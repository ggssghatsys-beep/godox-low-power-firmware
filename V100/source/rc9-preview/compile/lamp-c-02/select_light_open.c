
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
struct select_light_session {
    uint16_t identity, excluded;
    uint8_t mode[16], enable[5], local_test, phase, cursor;
};
enum select_light_result {
    SELECT_LIGHT_OK = 0, SELECT_LIGHT_INVALID = -1,
    SELECT_LIGHT_CONTEXT = -2, SELECT_LIGHT_RETRY = -3
};
int select_light_enter(struct select_light_session *s, unsigned mask);
int select_light_exit(struct select_light_session *s);
int select_light_ready(const struct select_light_session *s);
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
extern void cleanup(Event *), input(Event *), retry(Timer *), advance(Picker *);
extern Obj *page_caption(Obj *,const void *,const char *);
extern const char all_text[], empty_text[];
extern const char names[][2];
extern void page_surface(Obj *);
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
    page_surface(p->root); show(p->root, 0x8810);
    p->status = label(p->root, 1, 18, 10, &font, 0xfec0, empty_text);
    if (!p->status) { erase(p->root); return; }
    for (unsigned i = 0; i < 19; i++) {
        const char *name = i == 17 ? all_text : i == 18 ? &back_symbol : names[i];
        int col = (int)(i % 4), row = (int)(i / 4);
        int x = i == 18 ? 404 : 12 + 116 * col;
        int y = i == 18 ? 2 : 52 + 60 * row;
        int w = i == 18 ? 68 : i == 17 ? 342 : 110;
        int h = i == 18 ? 44 : 54;
        Obj *key = tile(p->root, 1, x, y, w, h, 1);
        Obj *lbl = key ? page_caption(key, i == 18 ? &back_font : &font, name) : 0;
        if (!key || !lbl) { erase(p->root); return; }
        if (i == 0) {
            bg(key, 0x1082, 0); color(lbl, 0x632c, 0); show(key, 2);
        } else {
            if (i == 18) bg(key, 0x0000, 0);
            if (!listen(key, input, 4, p)) { erase(p->root); return; }
            add(group(), key);
        }
    }
    p->timer = timer_create(retry, 80, p);
    if (!p->timer) { erase(p->root); return; }
    hide(p->grid, 1);
    focus(child(p->root, 2));
    p->pending = APPLY;
    advance(p);
}
