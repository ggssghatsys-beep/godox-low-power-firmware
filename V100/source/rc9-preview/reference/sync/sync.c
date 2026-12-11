/* Replacement for the N release's page(State*,view). State allocation, drawer
 * entry, radio session and restore transaction remain owned by the release. */
#include "session.h"
#include "v100_lvgl.h"
#include "model.h"
#include <stddef.h>
typedef void *Obj;
typedef struct rc2_v100_event Event;
typedef struct {
    struct link_session session;
    Obj panel, tile;
    unsigned draft;
    uint8_t view, scope;
    unsigned owner;
    struct rc2_router router;
} State;
_Static_assert(offsetof(State,panel)==80 && offsetof(State,view)==92 &&
               offsetof(State,owner)==96 && offsetof(State,router)==100, "N release ABI");
#define BYTE(a) (*(volatile uint8_t *)(a))
#define HANDLE(a) (*(Obj volatile *)(a))
#define SCREEN HANDLE(UI+0x64)
#define GRID HANDLE(UI+0x8c)
#define GROUP_HANDLE HANDLE(GROUP)
#define STATE (*(State * volatile *)0x1000fe84)
enum { PICK=1, VALUE, PARKED };
enum { BACK=17, NEXT, CLEAR, ALL, SELECT, MINUS, PLUS, APPLY, RESET, BODY };
enum { SHADE=0x18c3, YELLOW=0xfd20, GRAY=0x94b2, WHITE=0xffff };
extern Obj obj(Obj), button(Obj), label(Obj), child(Obj,int);
extern Obj event(Obj,void (*)(Event *),unsigned,unsigned);
extern void text(Obj,const char *), size(Obj,int,int), align(Obj,int,int,int), font(Obj,const void *,int);
extern void ink(Obj,int,int), bg(Obj,int,int), border_color(Obj,int,int), border_width(Obj,int,int);
extern void clear_flag(Obj,unsigned), add_flag(Obj,unsigned), group_add(Obj,Obj), focus(Obj), delete_obj(Obj);
extern int room(unsigned), valid(State *);
extern unsigned cap(void);
extern struct rc2_router *gesture_state(void);
extern void close_panel(State *), nav(int,int);
extern const char back_symbol[], back_font[], normal_font[];
static void input(Event *);
int sync_page(State *,unsigned);

static void frame(Obj b, int selected, int available) {
    border_color(b,selected ? YELLOW : SHADE,0);
    border_width(b,selected ? 2 : 0,0);
    ink(child(b,0),selected ? YELLOW : available ? WHITE : GRAY,0);
}
static void scope_frame(Obj button, int selected) {
    border_color(button, selected ? YELLOW : 0x39e8, 0);
    border_width(button, selected ? 2 : 1, 0);
    ink(child(button,0), selected ? YELLOW : 0xb597, 0);
}
static Obj key(Obj panel,unsigned id,int x,int y,int w,int h,const char *name,int enabled) {
    Obj b=button(panel);
    if (!b) return 0;
    size(b,w,h); align(b,1,x,y); bg(b,SHADE,0); clear_flag(b,0x8010);
    Obj l=label(b);
    if (!l) return 0;
    font(l,name==back_symbol ? back_font : normal_font,0); text(l,name); align(l,9,0,0);
    if (id!=ALL && id!=SELECT) frame(b,0,enabled);
    if (!enabled) clear_flag(b,2);
    if (enabled && !event(b,input,0,id)) return 0;
    return b;
}
static unsigned group_id(unsigned cell) {return (cell+16)%17;}
static void mark(Obj b,int selected) {
    frame(b,selected,1);
    bg(child(b,1),selected ? YELLOW : WHITE,0);
}
static void value_text(State *s) {
    int units=s->session.units[s->scope];
    unsigned n=((unsigned)(units<0 ? -units : units)*10+1)/3;
    char buf[12], *p=buf;
    *p++=units<0 ? '-' : '+';
    if(n>=1000) *p++='0'+n/1000;
    *p++='0'+n/100%10; *p++='.'; *p++='0'+n/10%10; *p++='0'+n%10; *p=0;
    text(child(s->panel,7),buf);
}
int sync_page(State *s,unsigned view) {
    if (!room(view==PICK ? 12 : 6)) return 0;
    Obj p=obj(SCREEN), first=0;
    if (!p) return 0;
    size(p,480,360); align(p,9,0,0); clear_flag(p,0x8010); bg(p,0,0);
    if (!event(p,input,0,BODY)) goto fail;
    if (view==PICK) {
        static const char names[]="MABCDEF0123456789";
        for (unsigned i=0;i<17;i++) {
            unsigned id=group_id(i), bit=1u<<id;
            int enabled=!!(s->session.eligible & bit);
            char name[]={names[i],0};
            Obj b=key(p,id,2+(i%6)*75,2+(i/6)*73,70,66,name,enabled);
            if (!b) goto fail;
            if (enabled) {
                Obj dot=obj(b);
                if (!dot) goto fail;
                size(dot,9,9); align(dot,3,-2,1); clear_flag(dot,0x8012);
                border_width(dot,0,0); mark(b,!!(s->draft & bit));
                if (!first) first=b;
            }
        }
        if (!key(p,BACK,377,148,70,66,back_symbol,1) ||
            !key(p,NEXT,2,244,298,66,"Power",1) || !key(p,CLEAR,309,244,138,66,"Clear",1)) goto fail;
        if (!first) first=child(p,17);
    } else {
        first=key(p,BACK,2,2,70,54,back_symbol,1);
        if (!first || !key(p,RESET,317,2,130,54,"Reset",1) ||
            !key(p,ALL,2,69,214,58,"All",1) || !key(p,SELECT,233,69,214,58,"Select",1) ||
            !key(p,MINUS,2,245,214,65,"-",1) || !key(p,PLUS,233,245,214,65,"+",1) ||
            !key(p,APPLY,317,157,130,58,"Apply",1)) goto fail;
        Obj ev=label(p);
        if (!ev) goto fail;
        font(ev,normal_font,0); ink(ev,WHITE,0); align(ev,9,0,16);
    }
    Obj old=s->panel; s->panel=p; s->view=view;
    if (old) delete_obj(old);
    add_flag(GRID,1);
    gesture_state(); /* initialize the release owner key before the first park */
    if (view==VALUE) {
        scope_frame(child(p,2),s->scope==0);
        scope_frame(child(p,3),s->scope==1);
        value_text(s);
    }
    if (GROUP_HANDLE) {
        unsigned n=view==PICK ? 20 : 7;
        for(unsigned i=0;i<n;i++) {
            if(view==PICK && i<17 && !(s->session.eligible & (1u<<group_id(i)))) continue;
            group_add(GROUP_HANDLE,child(p,i));
        }
        focus(first);
    }
    return 1;
fail:
    delete_obj(p); return 0;
}
static void next(State *s) {
    if (link_session_action(&s->session,LINK_BEGIN,s->draft,cap())>=0) {
        s->scope=1;
        sync_page(s,VALUE);
    }
}
static void input(Event *e) {
    State *s=STATE;
    if (!s || !s->panel || e->target!=e->current || BYTE(UI+2) || BYTE(UI+7)!=5) return;
    unsigned id=(unsigned)e->user_data;
    if (id==BODY ? e->current!=s->panel : ((Obj*)e->current)[1]!=s->panel) return;
    if (!valid(s)) { s->session.magic=0; s->draft=0; close_panel(s); return; }
    struct rc2_router *r=&s->router;
    if (e->input && (e->code==1 || e->code==2 || e->code==3 || e->code==8)) {
        /* Use the release router's distance/dominance threshold. On our page
         * reflect x so a physical rightward drag produces PARK. */
        enum rc2_touch t=e->code==1 ? RC2_DOWN : e->code==2 ? RC2_MOVE : e->code==8 ? RC2_UP : RC2_CANCEL;
        struct rc2_view v={RC2_SYNC_VALUE,s->session.identity};
        rc2_feed(r,t,v,true,479-e->input[4],e->input[5]);
        if(t==RC2_CANCEL) rc2_finish(r,false);
        if(t==RC2_UP && r->pending==RC2_PARK) {
            if (s->view==PICK) {rc2_finish(r,false); next(s);}
            else {close_panel(s); s->view=PARKED; nav(1,5); rc2_finish(r,BYTE(UI+7)==1);}
        }
        return;
    }
    if(e->code!=4 || id==BODY || r->pending!=RC2_PASS) return;
    if (s->view==PICK) {
        if(id<17 && (s->session.eligible & (1u<<id))) {s->draft^=1u<<id; mark(e->current,!!(s->draft & (1u<<id)));}
        else if(id==NEXT) next(s);
        else if(id==BACK) close_panel(s);
        else if(id==CLEAR) {
            unsigned changed=s->draft & s->session.eligible;
            s->draft=0;
            for(unsigned i=0;i<17;i++) if(changed & (1u<<group_id(i))) mark(child(s->panel,i),0);
        }
    } else if(id==BACK) {
        if(sync_page(s,PICK)) link_session_action(&s->session,LINK_RESET,0,0);
    } else {
        int before=s->session.units[s->scope];
        if(id==ALL || id==SELECT) {
            unsigned scope=id==SELECT;
            if(scope==s->scope) return;
            scope_frame(child(s->panel,2+s->scope),0);
            s->scope=scope;
            scope_frame(e->current,1);
        }
        else if(id==PLUS || id==MINUS) {
            int step=BYTE(0x2000005a) ? 10 : 3;
            link_session_action(&s->session,LINK_ADJUST,s->scope,id==PLUS ? step : -step);
        } else if(id==APPLY || id==RESET) link_session_action(&s->session,id==APPLY ? LINK_APPLY : LINK_RESET,s->scope,0);
        if(s->session.units[s->scope]!=before) value_text(s);
    }
}
