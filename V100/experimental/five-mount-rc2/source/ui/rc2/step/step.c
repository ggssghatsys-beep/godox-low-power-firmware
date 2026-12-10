/* The OEM roller remains the editor of record. The two columns only present
 * the role's combined choice. No setting or role lane is cached here. */
#include <stdint.h>
typedef struct Object { void *type; struct Object *parent; void *spec,*styles,*user; } Obj;
typedef struct { Obj *target,*current; uint8_t code,pad[3]; void *data,*param; } Event;
typedef void (*Handler)(Event *);
typedef struct { int16_t xy[2]; uint32_t key,button; int16_t delta; uint8_t down,more; } Sample;
typedef struct { Obj *root,*roller; int16_t start_x,start_y; uint8_t back,held,touching,drag; } Page;
extern Obj *panel(Obj*,int,int,int,int,int), *tile(Obj*,int,int,int,int,int,int);
extern Obj *label(Obj*,int,int,int,const void*,int,const char*), *child(Obj*,int);
extern void *listen(Obj*,Handler,unsigned,void*), *resize_mem(void*,unsigned);
extern void erase(Obj*), release_mem(void*), bg(Obj*,int,int), opacity(Obj*,int,int), show(Obj*,unsigned);
extern void set_text_color(Obj*,int,int), roller_select(Obj*,unsigned,int), send_event(Obj*,unsigned,void*);
extern void navigate(unsigned,unsigned), native_read(void*,Sample*);
extern int active_cap(void);
extern const char font, arrow_font;
extern volatile uint8_t ui[], stride;
extern Obj *volatile encoder_device, *volatile touch_device;
static const char marker;
static const char *const names[]={"1/128","1/256","1/512","1/1024","0.1","0.3","<"};
static int cap_index(void) { return (active_cap()-70)/10; }
static void paint(Page *p) {
    unsigned cap=cap_index(), increment=stride&1;
    for (unsigned i=0;i<6;i++) {
        Obj *b=child(p->root,i);
        int selected=i==cap || i==4+increment;
        bg(b,selected?0x39a4:0x2124,0);
        set_text_color(child(b,0),selected?0xff00:0xffff,0);
    }
}
static void choose(Page *p,int left,int index) {
    unsigned before=2*cap_index()+(stride&1);
    unsigned after=left? (2*index+(before&1)) : ((before&~1u)+index);
    if(after!=before) {
        roller_select(p->roller,after,0);
        send_event(p->roller,28,0); /* native VALUE_CHANGED -> edit_choice */
    }
    paint(p);
}
static void clicked(Event *e) {
    if(e->current!=e->target || ui[2] || ui[7]!=6) return;
    Page *p=e->data;
    if(p->drag) return;
    for(unsigned i=0;i<7;i++) if(e->current==child(p->root,i)) {
        if(i==6) navigate(p->back,6);
        else choose(p,i<4,i<4?i:i-4);
        return;
    }
}
static void cleanup(Event *e) { release_mem(e->data); }
/* Called after the original source-specific sampled input read. No change to
 * any driver's data/registration, and no global RAM allocation. */
static Page *current(void) {
    if(ui[7]!=6) return 0;
    Obj *screen=*(Obj *volatile *)(ui+0x70);
    Obj *root=screen?child(screen,-1):0;
    if(!root || root->user!=&marker) return 0;
    return child(root,0)->user;
}
void step_read(Obj *device,Sample *s) {
    native_read(device,s);
    if(ui[7]!=6 || (device!=encoder_device && device!=touch_device)) return;
    Page *p=current();
    if(!p) return;
    if(device==touch_device) {
        if(s->down && !p->touching) {
            p->start_x=s->xy[0]; p->start_y=s->xy[1]; p->drag=0;
        } else if(p->touching) {
            int dx=s->xy[0]-p->start_x,dy=s->xy[1]-p->start_y;
            if(dx>20 || dx< -20 || dy>20 || dy< -20) p->drag=1;
            int horizontal=(dx<0?-dx:dx)>2*(dy<0?-dy:dy);
            if(!s->down && !ui[2] && horizontal && (dx< -48 || (p->start_x<32 && dx>48))) {
                p->touching=0;
                navigate(p->back,6);
                return;
            }
        }
        p->touching=s->down;
        return;
    }
    int delta=s->delta,down=s->down;
    s->delta=0; s->down=0;
    if(ui[2]) {p->held=0;return;}
    if(delta) {
        int cap=cap_index()+delta;
        choose(p,1,cap<0?0:cap>3?3:cap);
    }
    int release=p->held && !down;
    p->held=down;
    if(release) navigate(p->back,6);
}
void step_from_drawer(unsigned page,unsigned anim) {
    navigate(page,anim);
    Page *p=current();
    if(p) p->back=5;
}
/* Invoked at the Power Type roller's own final callback registration. */
void step_install(Obj *roller,Handler cb,unsigned filter,void *data) {
    if(!listen(roller,cb,filter,data)) return;
    Page *p=resize_mem(0,sizeof(*p));
    if(!p) return;
    *p=(Page){.roller=roller,.back=3};
    Obj *root=panel(roller->parent,1,0,0,480,360);
    if(!root || !listen(root,cleanup,33,p)) {
        if(root) erase(root);
        release_mem(p); return;
    }
    p->root=root;
    bg(root,0,0); opacity(root,255,0); show(root,0x8810);
    for(unsigned i=0;i<7;i++) {
        int x=i<4?6:246, y=i<4?6+88*i:72+146*(i-4);
        int w=228,h=i<4?82:136;
        if(i==6) {x=394;y=4;w=80;h=58;}
        Obj *b=tile(root,1,x,y,w,h,1);
        if(!b || !label(b,9,0,0,i==6?&arrow_font:&font,65535,names[i]) || !listen(b,clicked,4,p)) {
            erase(root);return;
        }
        if(i==6) bg(b,0,0);
    }
    child(root,0)->user=p;
    root->user=(void*)&marker;
    paint(p);
}
