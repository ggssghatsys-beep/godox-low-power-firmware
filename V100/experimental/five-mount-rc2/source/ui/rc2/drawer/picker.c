/* Compact foreground UI for the shared 16-remote selection backend. */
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
extern void hide(Obj*,unsigned), show(Obj*,unsigned), bg(Obj*,int,int), opacity(Obj*,int,int);
extern volatile uint8_t role,control,ui_busy;
extern const char font, back_font, back_symbol;
typedef struct {
    struct select_light_session session;
    unsigned mask;
    enum { READY, APPLY, EXIT } pending;
    Timer *timer;
    Obj *root, *source, *grid, *status;
} Picker;
int select_light_available(void) { return role==3 && (control&3)!=2; }
void select_light_caption(Obj *tile) { text(child(tile,0),"Select"); }
static void destroy(Picker *p) {
    if(p->timer) timer_delete(p->timer);
    release_mem(p);
}
static void cleanup(Event *e) {
    Picker *p=e->data;
    p->root=0;
    p->pending=EXIT;
    if (select_light_exit(&p->session)!=SELECT_LIGHT_RETRY) destroy(p);
}
static void paint(Picker *p) {
    for (unsigned i=0;i<16;i++) bg(child(p->root,1+i),p->mask&(1u<<i)?0x034e:0x2104,0);
    text(p->status, "M --");
}
static void close_page(Picker *p) {
    Obj *source=p->source;
    show(p->grid,1);
    erase(p->root);
    focus(source);
}
/* LVGL drives retry on the foreground thread, including after parent deletion. */
static void advance(Picker *p) {
    int closing=p->pending==EXIT;
    int rc=closing ? select_light_exit(&p->session) : select_light_enter(&p->session,p->mask);
    if (!p->root) {
        if(rc!=SELECT_LIGHT_RETRY) destroy(p);
        return;
    }
    if(rc==SELECT_LIGHT_RETRY) { text(p->status,"Busy"); return; }
    p->pending=READY;
    if (closing || rc==SELECT_LIGHT_CONTEXT) {close_page(p); return;}
    ((uint32_t*)p->source)[4]=p->mask+1; /* LVGL user_data on our repurposed Clear button */
    paint(p);
}
static void retry(Timer *timer) {
    Picker *p=timer->data;
    if (p->pending!=READY) advance(p);
}
static void input(Event *e) {
    Picker *p=e->data;
    if (ui_busy || e->target!=e->current) return;
    unsigned i=0;
    while(i<18 && child(p->root,1+i)!=e->current) i++;
    if (i>=18) return;
    if(i==17) p->pending=EXIT;
    else {
        if(p->pending!=READY) return;
        if(i==16) p->mask=p->mask==0xffff ? 0 : 0xffff;
        else p->mask^=1u<<i;
        p->pending=APPLY;
    }
    advance(p);
}
void select_light_open(Obj *source) {
    Picker *p=resize_mem(0,sizeof(*p));
    if (!p) return;
    for(unsigned i=0;i<sizeof(*p);i++) ((volatile uint8_t*)p)[i]=0;
    p->mask=(((uint32_t*)source)[4]-1)&0xffff; p->source=source; p->grid=((Obj**)source)[1];
    p->root=panel(((Obj**)p->grid)[1],1,0,0,480,360);
    if (!p->root) {release_mem(p); return;}
    if (!listen(p->root,cleanup,33,p)) { erase(p->root);release_mem(p);return; }
    bg(p->root,0,0);opacity(p->root,255,0);show(p->root,0x8810);
    p->status=label(p->root,1,18,8,&font,65535,"M --");
    if (!p->status) {erase(p->root);return;}
    for (unsigned i=0;i<18;i++) {
        char letter[2]={i<16?"ABCDEF0123456789"[i]:0,0};
        const char *name=i==16?"All":i==17?&back_symbol:letter;
        int x=i==17?400:12+114*(i%4);
        int y=i==17?0:54+59*(i/4);
        Obj *key=tile(p->root,1,x,y,i==17?78:108,52,1);
        if (!key || !label(key,9,0,0,i==17?&back_font:&font,65535,name) || !listen(key,input,4,p)) {
            erase(p->root);return;
        }
        add(group(),key);
    }
    p->timer=timer_create(retry,80,p);
    if(!p->timer) {erase(p->root);return;}
    hide(p->grid,1);focus(child(p->root,1));
    p->pending=APPLY;
    advance(p);
}
