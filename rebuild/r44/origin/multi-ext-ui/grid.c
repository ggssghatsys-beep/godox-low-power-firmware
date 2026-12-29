#include <stdint.h>
#include <stddef.h>

typedef uintptr_t Obj;
typedef struct { int16_t x1,y1,x2,y2; } Area;
typedef struct { int16_t x,y; } Point;
#define FN(address,type) ((type)(uintptr_t)((address)|1))
#define B(a) (*(volatile uint8_t *)(a))
#define W(a) (*(volatile uint32_t *)(a))
#define UI(offset) W(0x200019e8u+(offset))
#define POPUP UI(0x188)
#define GROUP W(0x20001058)
#define TOUCH W(0x2000104c)
#define ENCODER W(0x20001050)
#define INVALIDATE(o) FN(0x0804e398,void (*)(Obj))(o)
enum { BACK=17, NONE=255, TAG=0x75, POINTER=1, KEY=2 };
/* Private data of the OEM popup base object (LVGL user_data word). */
typedef struct { uint8_t focus, armed, owner, tag; } Grid;
static Grid *state(Obj o) { return (Grid *)(o+16); }
static int context(void) {
    return B(0x20000828)==3 && B(0x20000be3)==1 &&
           B(0x200000c9)<=1 && B(0x200000c9)==(B(0x200000bc)!=1) &&
           (B(0x20000af9)&3)==2 && !B(0x20000db4);
}
static int first_id(void) { return B(0x200000bc)==1 ? 1 : 0; }
static int tagged(Obj o) { return (unsigned)(state(o)->tag-TAG)<=1; }
static int owns(Obj o) {
    return o && o==POPUP && state(o)->tag==TAG+first_id() && context() &&
           FN(0x08042fbe,Obj (*)(Obj))(0)==W(o+4) &&
           FN(0x08042fe4,Obj (*)(Obj))(0)==W(0x20000c54);
}
static Area bounds(int id) {
    if (id==BACK) return (Area){2,132,309,168};
    return FN(0x080a70ac,Area (*)(unsigned))(id);
}
static void box(void *ctx,Area a,uint16_t color) {
    union { uint32_t words[14]; uint16_t half[28]; uint8_t bytes[56]; } d;
    FN(0x0804b618,void (*)(void *,unsigned))(&d,sizeof d);
    d.bytes[3]=255; d.half[2]=color;
    typedef void (*Fill)(void *,void *,const Area *);
    (*(Fill *)((uint8_t *)ctx+16))(ctx,&d,&a);
}
static void caption(void *ctx,Area a,const char *s) {
    // Same native font/centering helper as the R2 model-light screen.
    FN(0x0808c8fa,void (*)(void *,Area,const char *,uint32_t))
        (ctx,a,s,0x0806ffd0);
}
static Area inset(Area a,int n) {
    return (Area){a.x1+n,a.y1+n,a.x2-n,a.y2-n};
}
static uint32_t ext_get(void) { return FN(0x0808e000,uint32_t (*)(void))() & 0x1fff; }
static unsigned native_d(void) { return B(0x20000b3f)==1; }
static void paint(Obj o,void *ctx) {
    uint32_t mask=(ext_get()<<4) | ((B(0x200009fa)<<first_id())&15);
    if (first_id()) mask=(mask & ~(1u<<4)) | (native_d()<<4);
    box(ctx,(Area){0,0,319,171},0);
    for (int id=first_id();id<=BACK;id++) {
        Area a=bounds(id);
        unsigned on=(mask>>id)&1;
        if (state(o)->focus==id) { box(ctx,a,0xffff); a=inset(a,2); }
        box(ctx,a,on?0x7b80:0x2104);
        const char *name=id==BACK?"<":((const char (*)[2])0x080abb60)[id];
        caption(ctx,a,name);
    }
}
static int hit(Obj device) {
    Point p;
    FN(0x08049500,void (*)(Obj,Point *))(device,&p);
    for (int i=first_id();i<=BACK;i++) {
        Area a=bounds(i);
        if (p.x>=a.x1 && p.x<=a.x2 && p.y>=a.y1 && p.y<=a.y2) return i;
    }
    return NONE;
}
static void click_native(Obj obj,Obj device) {
    FN(0x080478e0,int (*)(Obj,unsigned,Obj))(obj,4,device);
}
static void activate(Obj o,int id,Obj device) {
    if (id==BACK) { click_native(UI(0x1bc),device); return; }
    if (id<4) {
        click_native(UI(0x18c+4*(id-first_id())),device);
    } else {
        unsigned mask;
        if (first_id() && id==4) {
            click_native(UI(0x198),device);
            mask=(ext_get() & ~1u) | native_d();
        } else {
            mask=ext_get()^(1u<<(id-4));
        }
        FN(0x0808e004,void (*)(uint32_t))(mask);
    }
    INVALIDATE(o);
}
static void native_children(Obj o,int hide) {
    unsigned n=FN(0x0804cbe6,unsigned (*)(Obj))(o);
    for (unsigned i=0;i<n;i++) {
        Obj child=FN(0x0804cbc0,Obj (*)(Obj,int))(o,i);
        FN(hide?0x0804b792:0x0804c0be,void (*)(Obj,unsigned))(child,1);
    }
}
static void fallback(Obj o) {
    W(o+16)=0; // disarm before LVGL dispatches nested focus/style events
    native_children(o,0);
    FN(0x0804b792,void (*)(Obj,unsigned))(o,0x10);
    if (FN(0x0804854c,Obj (*)(Obj))(GROUP)==o) {
        FN(0x080485bc,void (*)(Obj))(GROUP);
        FN(0x08048330,void (*)(Obj,Obj))(GROUP,UI(0x1bc));
        for (int i=0;i<4;i++) FN(0x08048330,void (*)(Obj,Obj))(GROUP,UI(0x18c+4*i));
    }
    INVALIDATE(o);
}
static void event(uint8_t *e) {
    Obj o=*(Obj *)e;
    if (o!=*(Obj *)(e+4) || !o || o!=POPUP || !tagged(o)) return;
    unsigned code=e[8]&127;
    if (!owns(o)) {
        state(o)->armed=NONE;
        if (code==1 || code==2 || code==4 || code==22) fallback(o);
        return;
    }
    Grid *s=state(o);
    Obj arg=*(Obj *)(e+16);
    if (code==22) { if (arg) paint(o,(void *)arg); return; }
    if (B(0x20000bde) || B(0x20000bdd) || code==15 || code==3) {
        s->armed=NONE; return;
    }
    if (!arg || (arg!=TOUCH && arg!=ENCODER)) return;
    int owner=arg==TOUCH?POINTER:KEY;
    if (code==1) {
        if (owner==KEY && s->owner==POINTER && s->armed!=NONE) return;
        s->owner=owner;
        s->armed=owner==KEY?s->focus:hit(arg);
        if (s->armed!=NONE) { s->focus=s->armed; INVALIDATE(o); }
    } else if (code==2 && owner==POINTER && s->owner==owner && hit(arg)!=s->armed) {
        s->armed=NONE;
    } else if (code==4 && s->owner==owner) {
        int id=s->armed;
        s->armed=NONE;
        if (id!=NONE && id==s->focus && (owner==KEY || id==hit(arg)))
            activate(o,id,arg);
    }
}
void install(void) {
    FN(0x08058fec,void (*)(void))();
    Obj o=POPUP;
    // R2 alone still has the OEM dialog. Both RF trampolines must be installed.
    if (!context() || !o || W(o+16) ||
        W(0x0808e000)==UINT32_MAX || W(0x0808e004)==UINT32_MAX) return;
    if (!FN(0x0804b6f0,Obj (*)(Obj,void (*)(uint8_t *),unsigned,Obj))(o,event,0,0)) return;
    Grid *s=state(o);
    *s=(Grid){first_id(),NONE,0,TAG+first_id()};
    native_children(o,1);
    FN(0x0804c0be,void (*)(Obj,unsigned))(o,0x10); // clear scrollable
    FN(0x0804b792,void (*)(Obj,unsigned))(o,2);    // clickable
    FN(0x080485bc,void (*)(Obj))(GROUP);
    FN(0x08048330,void (*)(Obj,Obj))(GROUP,o);
    INVALIDATE(o);
}
static void rotate(Obj group,int dir) {
    Obj o=FN(0x0804854c,Obj (*)(Obj))(group);
    if (o && group==GROUP && o==POPUP && tagged(o) && !owns(o)) {
        fallback(o);
        return;
    }
    if (group==GROUP && owns(o)) {
        Grid *s=state(o);
        if (B(0x20000bde) || B(0x20000bdd)) return;
        int id=s->focus+dir;
        s->focus=id<first_id()?BACK:id>BACK?first_id():id;
        s->armed=NONE;
        INVALIDATE(o);
    } else {
        FN(dir<0?0x080a05dc:0x080a05d8,void (*)(Obj))(group);
    }
}
void prev(Obj group) { rotate(group,-1); }
void next(Obj group) { rotate(group,1); }
