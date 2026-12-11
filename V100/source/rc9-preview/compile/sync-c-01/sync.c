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
struct link_session {
    uint32_t magic, identity, eligible, selected, ttl;
    int16_t units[2];
    uint8_t mixed[2], cap;
    uint8_t base[17], latest[17], anchor[17];
    int16_t anchor_units;
};
enum link_action { LINK_BEGIN, LINK_ADJUST, LINK_APPLY, LINK_RESET };
int link_session_action(struct link_session *s, unsigned action, unsigned arg, int option);
enum rc2_page { RC2_OTHER, RC2_GR, RC2_PRESET, RC2_SYNC_VALUE };
enum rc2_touch { RC2_DOWN, RC2_MOVE, RC2_UP, RC2_CANCEL };
enum rc2_action { RC2_PASS, RC2_PARK, RC2_RESTORE, RC2_ZOOM };
struct rc2_view {
    enum rc2_page page;
    uint32_t key;
};
struct rc2_router {
    struct rc2_view origin, parked;
    int16_t x0, y0;
    _Bool tracking;
    enum rc2_action pending;
};
enum rc2_action rc2_feed(struct rc2_router *r, enum rc2_touch event,
                         struct rc2_view view, _Bool available, int16_t x, int16_t y);
void rc2_finish(struct rc2_router *r, _Bool success);
void rc2_reset(struct rc2_router *r);
struct rc2_v100_event {
    void *target, *current;
    uint8_t code, padding[3];
    void *user_data;
    const int16_t *input;
};
enum rc2_action rc2_v100_event(struct rc2_router *r, struct rc2_view view,
                               _Bool available, const struct rc2_v100_event *e);
typedef int ptrdiff_t;
typedef unsigned int size_t;
typedef unsigned int wchar_t;
typedef struct {
  long long __clang_max_align_nonce1
      __attribute__((__aligned__(__alignof__(long long))));
  long double __clang_max_align_nonce2
      __attribute__((__aligned__(__alignof__(long double))));
} max_align_t;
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
_Static_assert(__builtin_offsetof(State, panel)==80 && __builtin_offsetof(State, view)==92 &&
               __builtin_offsetof(State, owner)==96 && __builtin_offsetof(State, router)==100, "N release ABI");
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
extern const char back_symbol[], back_font[], normal_font[], large_font[];
extern Obj page_caption(Obj,const void *,const char *);
extern void page_surface(Obj);
extern const char group_codes[][2];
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
    if (!page_caption(b,name==back_symbol ? back_font : normal_font,name)) return 0;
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
static void value_text(State *);
__attribute__((noinline)) int sync_page(State *s,unsigned view) {
    if (view==PICK) s->draft&=s->session.eligible;
    if (!room(view==PICK ? 12 : 6)) return 0;
    Obj p=obj((*(Obj volatile *)(0x200005e4u +0x64))), first=0;
    if (!p) return 0;
    size(p,480,360); align(p,9,0,0); clear_flag(p,0x8010); page_surface(p);
    if (!event(p,input,0,BODY)) goto fail;
    if (view==PICK) {
        for (unsigned i=0;i<17;i++) {
            unsigned id=group_id(i), bit=1u<<id;
            int enabled=!!(s->session.eligible & bit);
            Obj b=key(p,id,2+(i%6)*75,2+(i/6)*73,70,66,group_codes[i],enabled);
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
        font(ev,large_font,0); ink(ev,WHITE,0); align(ev,9,0,16);
    }
    Obj old=s->panel; s->panel=p; s->view=view;
    if (old) delete_obj(old);
    add_flag((*(Obj volatile *)(0x200005e4u +0x8c)),1);
    gesture_state();
    if (view==VALUE) {
        scope_frame(child(p,2),s->scope==0);
        scope_frame(child(p,3),s->scope==1);
        value_text(s);
    }
    if ((*(Obj volatile *)(0x20000a34u))) {
        unsigned n=view==PICK ? 20 : 7;
        for(unsigned i=0;i<n;i++) {
            if(view==PICK && i<17 && !(s->session.eligible & (1u<<group_id(i)))) continue;
            group_add((*(Obj volatile *)(0x20000a34u)),child(p,i));
        }
        focus(first);
    }
    return 1;
fail:
    delete_obj(p); return 0;
}
static void value_text(State *s) {
    static const uint8_t positions[22] = {152,156,152,152,152,152,152,153,152,152,128,
                                          154,158,154,154,153,154,154,154,154,154,130};
    int units=s->session.units[s->scope];
    unsigned n=((unsigned)(units<0 ? -units : units)+1)/3;
    unsigned wide=n>=100, idx=wide?10:n%10;
    char buf[6], *p=buf;
    *p++=(units<0 && n) ? '-' : '+';
    if (wide) *p++='0'+n/100;
    *p++='0'+n/10%10; *p++='.'; *p++='0'+n%10; *p=0;
    Obj ev=child(s->panel,7);
    text(ev,buf);
    align(ev,7,positions[idx+(*buf=='-' ? 11 : 0)],23);
}
static void next(State *s) {
    if (s->session.units[1] || link_session_action(&s->session,LINK_BEGIN,s->draft,cap())>=0) {
        s->scope=1;
        sync_page(s,VALUE);
    }
}
static void back(State *s) {
    if (s->view==PICK) {
        link_session_action(&s->session,LINK_RESET,0,0);
        close_panel(s);
    } else if (sync_page(s,PICK)) {
        link_session_action(&s->session,LINK_RESET,0,0);
    }
}
static int magnitude(int dx) { return dx<0?-dx:dx; }
static __attribute__((noinline)) int direction_of_touch(State *s,Event *e) {
    struct rc2_router *r=&s->router;
    uint8_t *flags=(uint8_t *)&r->tracking;
    int16_t *peak=(int16_t *)(flags+2);
    int x=e->input[4], y=e->input[5];
    unsigned point=(uint16_t)x|((unsigned)(uint16_t)y<<16);
    if ((unsigned)x>=480 || (unsigned)y>=360 || e->code==3) goto cancel;
    if (e->code==1) {
        r->x0=x;r->y0=y;r->origin.key=point;
        flags[0]=1;flags[1]=0;*peak=0;
        r->pending=RC2_PASS;
        return 0;
    }
    if (!flags[0]) return 0;
    if (e->code==8) {
        if (r->origin.key!=point) goto cancel;
        flags[0]=0;
    } else r->origin.key=point;
    int dx=x-r->x0, ax=magnitude(dx), ay=magnitude(y-r->y0);
    if (ax>14 || ay>14) flags[1]=1;
    if (ay>=32 && ay>ax) goto cancel;
    int progress=*peak<0 ? *peak-dx : dx-*peak;
    if (*peak && progress<-14) goto cancel;
    if ((!*peak || progress>0) && ax>14) *peak=dx;
    if (e->code!=8 || ax<48 || ax<2*ay) return 0;
    if (dx>0 && r->x0<32) return -1;
    if (dx<0 && r->x0>=456) return 1;
    return 0;
cancel:
    flags[0]=0;flags[1]=1;*peak=0;
    return 0;
}
static void select_mask(State *s,unsigned newmask) {
    if (s->session.units[1] && link_session_action(&s->session,4,newmask,0)<0) return;
    unsigned changed=s->draft^newmask;
    s->draft=newmask;
    for (unsigned i=0;i<17;i++) {
        unsigned bit=1u<<group_id(i);
        if (changed&bit) mark(child(s->panel,i),!!(newmask&bit));
    }
}
static __attribute__((noinline)) void activate(State *s,Event *e,unsigned id) {
    if (id==BACK) {back(s);return;}
    if (s->view==PICK) {
        if (id<17 && (s->session.eligible & (1u<<id))) select_mask(s,s->draft^(1u<<id));
        else if (id==NEXT) next(s);
        else if (id==CLEAR) select_mask(s,0);
        return;
    }
    if (id==ALL || id==SELECT) {
        unsigned scope=id==SELECT;
        if (scope==s->scope) {
            if (scope && s->session.units[1]) sync_page(s,PICK);
            return;
        }
        scope_frame(child(s->panel,2+s->scope),0);
        s->scope=scope;
        scope_frame(e->current,1);
    } else if (id==PLUS || id==MINUS) {
        int step=(*(volatile uint8_t *)(0x2000005a))?10:3;
        link_session_action(&s->session,LINK_ADJUST,s->scope,id==PLUS?step:-step);
    } else if (id==APPLY || id==RESET) {
        link_session_action(&s->session,id==APPLY?LINK_APPLY:LINK_RESET,s->scope,0);
    }
    value_text(s);
}
static void input(Event *e) {
    State *s=(*(State * volatile *)0x1000fe84);
    if (!s || !s->panel || e->target!=e->current) return;
    if (e->code==33) {
        if (e->target==s->panel) {s->panel=0;s->view=0;}
        return;
    }
    if ((*(volatile uint8_t *)(0x200005e4u +2)) || (*(volatile uint8_t *)(0x200005e4u +7))!=5) return;
    unsigned id=(unsigned)e->user_data;
    if (id==BODY ? e->current!=s->panel : ((Obj*)e->current)[1]!=s->panel) return;
    if (!valid(s)) {s->session.magic=0;s->draft=0;close_panel(s);return;}
    struct rc2_router *r=&s->router;
    uint8_t *flags=(uint8_t *)&r->tracking;
    unsigned pointer=e->input && e->input==(*(Obj volatile *)(0x20000a28u));
    if (pointer && (e->code==1 || e->code==2 || e->code==3 || e->code==8)) {
        int d=direction_of_touch(s,e);
        if (d<0) back(s);
        if (d>0) {
            if (s->view==PICK) next(s);
            else {
                r->origin.page=RC2_SYNC_VALUE;r->origin.key=s->session.identity;r->pending=RC2_PARK;
                close_panel(s);s->view=PARKED;nav(1,5);rc2_finish(r,(*(volatile uint8_t *)(0x200005e4u +7))==1);
            }
        }
        return;
    }
    if (!pointer && e->code==1) flags[1]=0;
    if (e->code!=4 || id==BODY || (pointer && flags[1])) return;
    activate(s,e,id);
}
extern int rollout_lamp_back(void);
int combined_back(void) {
    if (rollout_lamp_back()) return 1;
    State *s=(*(State * volatile *)0x1000fe84);
    if ((*(volatile uint8_t *)(0x200005e4u +7))!=5 || !s || !s->panel || child((*(Obj volatile *)(0x200005e4u +0x64)),-1)!=s->panel || !valid(s)) return 0;
    back(s);
    return 1;
}
void resume_link_or_drawer(unsigned scene,unsigned mode) {
    State *s=(*(State * volatile *)0x1000fe84);
    if (s && s->view==PARKED && s->router.parked.page==RC2_SYNC_VALUE)
        s->router.pending=RC2_RESTORE;
    nav(scene,mode);
}
__attribute__((aligned(4))) const char large_font[] = {141,96,3,8,161,95,3,8,61,0,5,0,0,250,4,0,180,164,6,8,172,33,6,8,0,0,0,0};
