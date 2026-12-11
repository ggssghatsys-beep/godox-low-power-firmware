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
typedef uintptr_t Obj;
extern void set_font(Obj,Obj,unsigned),add_state(Obj,unsigned),clear_state(Obj,unsigned);
extern void align_obj(Obj,int,int,int), navigate(unsigned,unsigned),editing(Obj,unsigned);
typedef struct { Obj target,current; uint8_t code,pad[3]; Obj data,param; } Event;
typedef void (*Listener)(Event *);
extern Obj listen(Obj,Listener,unsigned,Obj), group_new(void), allocate(unsigned), dev(void);
extern Obj container(Obj,int,int,int,int,int),button(Obj,int,int,int,int,int,int);
extern Obj label(Obj,int,int,int,Obj,unsigned,const char *),child(Obj,int);
extern void text(Obj,const char *),clear_flag(Obj,unsigned),add_flag(Obj,unsigned),opacity(Obj,int,int),bg(Obj,int,int);
extern void border_color(Obj,unsigned,unsigned),border_width(Obj,int,unsigned);
extern void group_add(Obj,Obj),focus(Obj),remove_key(Obj),bind(Obj,Obj),list_remove(Obj,Obj),release(Obj),delete_obj(Obj),resize(Obj,int,int);
extern int selection(void),select_target(unsigned),lamp_get(unsigned),lamp_set(unsigned,unsigned),restore(unsigned,unsigned),brightness(unsigned,unsigned),memory_level(unsigned),lamp_event(unsigned);
extern void invalidate(Obj),remove_style(Obj,Obj,unsigned),zero(void *,unsigned);

struct extra {
    uint32_t stamp, pressed_at;
    uint16_t affected, sent, previous_dirty;
    uint8_t levels[8], selected, hold, active, loaded, changed, retry, swallow;
    uint8_t reserved[3];
};
_Static_assert(sizeof(struct extra)==32,"reserved CCM");
enum { M=17, ALL=16, POWER=18, BACK, SYNC, END, BLANK=END };
extern Obj plain_label(Obj);
Obj page_caption(Obj parent,Obj face,const char *s) {
    if (face) return label(parent,9,0,0,face,65535,s);
    Obj l=plain_label(parent);
    if (l) { text(l,s); align_obj(l,9,0,0); }
    return l;
}
extern void page_surface(Obj);
static unsigned target(unsigned slot) { return slot ? slot-1 : M; }
typedef struct {
    Obj group,previous,panel,status;
    unsigned identity,start_time;
    unsigned char target,view,source;
    int start_x,start_y,initial,preview,local_before;
    unsigned char captured,axis,solo,edit;
    Obj keys[END],values[10];
    unsigned char steps[10];
    int16_t peak_x, max_y;
    Obj origin;
} Page;
const char names[][2]={"M","A","B","C","D","E","F","0","1","2","3","4","5","6","7","8","9"};
static unsigned irq_lock(void) { unsigned k; __asm volatile("mrs %0,primask\ncpsid i":"=r"(k)::"memory"); return k; }
static void unlock(unsigned k) {__asm volatile("msr primask,%0"::"r"(k):"memory");}
static unsigned identity(void) {return (*(volatile Obj *)(0x2000038c)) & 0xff00ffffu;}
static int sender(void) {return (*(volatile uint8_t *)(0x2000038c))==3 && ((*(volatile uint8_t *)(0x20000511))&3)!=2;}
int state(unsigned g) { return 0x0 && g==M ? (*(volatile uint8_t *)(0x20000500)) : lamp_get(g); }
static int level(unsigned g) {
    if(0x0 && g==M) return 1+(*(volatile uint8_t *)(0x20000500 +1));
    int v=memory_level(g); return v>0 ? v : 1;
}
static void choose(Page *p,unsigned g) {p->target=g;select_target(g<16?g:255);}
static int clamp(int n) {return n<1?1:n>10?10:n;}
void paint(Page *,const char *);
static int switch_state(unsigned g) {
    if(g!=ALL) return state(g)>0;
    int local=(*(volatile uint8_t *)(0x20000500))!=0;
    for(unsigned i=0;i<16;i++) if((lamp_get(i)>0)!=local) return 2;
    return local;
}
static const char *toggle(unsigned g) {
    int on=switch_state(g)!=1;
    unsigned k=irq_lock();
    if(g!=M && on && (*(volatile uint8_t *)(0x1000ffffu))==1) {unlock(k);return "Wait";}
    if(g>=ALL) (*(volatile uint8_t *)(0x2000133c +0x12))=(*(volatile uint8_t *)(0x20000500))=on;
    if(g==M) {unlock(k);return 0;}
    int blackout=on && (*(volatile uint8_t *)(0x1000ffffu))==3;
    if(blackout) {(*(volatile uint16_t *)0x1000fff8u)=(*(volatile uint16_t *)0x1000fffau)=0;(*(volatile uint8_t *)(0x1000ffffu))=0;}
    unsigned i=g==ALL?0:g, end=g==ALL?16:g+1;
    do { int v=on?level(i):0;lamp_set(i,v);if(blackout) restore(i,v); } while(++i<end);
    unlock(k);return 0;
}
static const char *adjust(unsigned g,int value) {
    if(g!=M && ((*(volatile uint8_t *)(0x1000ffffu))&1)) return "Master off";
    value=clamp(value);
    if(0x0 && g==M) {(*(volatile uint8_t *)(0x20000500 +1))=value-1;}
    else brightness(g,value);
    return 0;
}
static const char *sync_target(unsigned g) {
    if(0x0 && g==M) {return "Local";}
    if((*(volatile uint8_t *)(0x1000ffffu))&1) return "Master off";
    const char *result="No groups";
    unsigned i=g==ALL?0:g,end=g==ALL?16:g+1;
    do {int v=state(i);if(v>=0) {restore(i,v);result="Queued";}} while(++i<end);
    return result;
}
static __attribute__((noinline)) void solo_begin(Page *p,unsigned g) {
    choose(p,g);unsigned k=irq_lock();lamp_event(1);p->solo=1;
    if(!((*(volatile uint8_t *)(0x1000ffffu))&1)) {
        (*(volatile struct extra *)0x1000fe18u).hold=(*(volatile struct extra *)0x1000fe18u).active=(*(volatile struct extra *)0x1000fe18u).swallow=1;
        for(unsigned i=0;i<16;i++) if(i==g ? state(i)<=0 : state(i)>0) (*(volatile struct extra *)0x1000fe18u).affected|=1u<<i;
        (*(volatile struct extra *)0x1000fe18u).previous_dirty=(*(volatile uint16_t *)0x1000fff8u) & (*(volatile struct extra *)0x1000fe18u).affected;(*(volatile uint16_t *)0x1000fff8u)|=(*(volatile struct extra *)0x1000fe18u).affected;(*(volatile uint16_t *)0x1000fffau)&=~(*(volatile struct extra *)0x1000fe18u).affected;
    }
    unlock(k);
    if(0x0) {p->local_before=(*(volatile uint8_t *)(0x20000500));(*(volatile uint8_t *)(0x20000500))=g==M;}
    paint(p,"Solo");
}
static void solo_end(Page *p) {
    if(!p->solo) return;
    lamp_event(8);p->solo=0;
    if(0x0 && (*(volatile uint8_t *)(0x2000038c))==3) {(*(volatile uint8_t *)(0x20000500))=p->local_before;}
}
static void press_lock(Obj o) {
    (*(volatile Obj *)(o+28))=((*(volatile Obj *)(o+28))&~0x8010u)|0x2002;
}
void visible(Obj obj,int on) {
    if(on) clear_flag(obj,1); else add_flag(obj,1);
}
void box(Obj obj,int x,int y,int w,int h) {
    resize(obj,w,h); align_obj(obj,1,x,y);
}
void paint(Page *p,const char *note) {
    unsigned view=p->view, i=view==2?10:0;
    unsigned end=view==2?17:view?10:18;
    for(unsigned row=0;i<end;i++,row++) {
        unsigned g=target(i);
        Obj k=p->keys[i];
        int on=switch_state(g);
        bg(k,(!view && on)?(on==2?0x328c:0x5140):0x18e3,0);
        if(view) {
            int v=(p->preview && p->target==g)?p->preview:level(g);
            p->steps[row]=on?v:0;
            char buf[6], *w=buf;
            if(!on) *w++='-';
            else {
                if(v==10) {*w++='1';v=0;}
                *w++='0'+v;
                if(g!=M) {*w++='0';*w++='%';}
            }
            *w=0;text(p->values[row],buf);
            border_color(k,p->edit && g==p->target?0xffe0:0xffff,4);
        }
    }
    text(p->status,note?note:"");
}
extern void pane(Page *,unsigned);
_Static_assert(__builtin_offsetof(Page,group)==0,"group");_Static_assert(__builtin_offsetof(Page,panel)==8,"panel");_Static_assert(__builtin_offsetof(Page,view)==25,"view");_Static_assert(__builtin_offsetof(Page,preview)==40,"preview");
_Static_assert(__builtin_offsetof(Page,edit)==51,"edit");_Static_assert(__builtin_offsetof(Page,keys)==52,"keys");_Static_assert(__builtin_offsetof(Page,values)==136,"values");
static int mag(int x) { return x<0?-x:x; }
void leave(Page *p,Obj d,int master) {
    Obj origin=p->origin;
    if((*(volatile uint8_t *)((*(volatile Obj *)(d))))==4) (*(volatile uint8_t *)(d+5))|=2;
    delete_obj(p->panel);
    if(master) navigate(1,127);
    else focus(origin);
}
extern void tracks(Page *,Obj);
_Static_assert(__builtin_offsetof(Page,view)==25 && __builtin_offsetof(Page,steps)==176,"tracks layout");
static void back_to_parent(Page *p,Obj d) {
    if (p->view) pane(p,0);
    else leave(p,d,0);
}
static __attribute__((noinline)) void capture(Page *p,Obj o,Obj d) {
    unsigned i=0;while(i<END && p->keys[i]!=o) i++;
    p->source=i;p->captured=1;p->axis=0;p->start_time=(*(volatile uint32_t *)0x20000ae0);
    p->peak_x=p->max_y=0; p->initial=0;
    if((*(volatile uint8_t *)((*(volatile Obj *)(d))))!=1) return;
    int x=*(int16_t *)(d+8);
    p->start_x=x;p->start_y=*(int16_t *)(d+10);
    if(!p->view || i>=17 || (unsigned)x<32 || (unsigned)x>=456) return;
    if(p->edit) {p->edit=p->preview=0;editing(p->group,0);}
    unsigned g=target(i);
    p->initial=level(g);
}
static __attribute__((noinline)) void swipe(Page *p, Obj d, int dx) {
    unsigned v=p->view;
    int n=mag(dx);
    if(p->axis!=1 || n<64 || n<2*p->max_y) return;
    unsigned x=p->start_x;
    if(dx>0 ? x>=32 : (x<456 || x>=480)) return;
    if(dx>0) {
        if(v) pane(p,v-1);
        else leave(p,d,0);
    } else if(v<2) pane(p,v+1);
    else if(n>=112 && n>=4*p->max_y && p->peak_x!=512) leave(p,d,1);
}
static const char *tap(Page *p, unsigned i, int pointer) {
    if(i==SYNC) return sync_target(p->target);
    if(i>=18) return 0;
    unsigned g=target(i);
    choose(p,g);
    if(!p->view) return toggle(g);
    if(pointer || state(g)<=0) return 0;
    int edit=!p->edit;
    const char *note=edit?0:adjust(g,p->preview);
    p->preview=edit?level(g):0;
    p->edit=edit;editing(p->group,edit);
    return note;
}
static void input(Event *e) {
    Obj o=e->current;
    if(o!=e->target) return;
    Page *p=(Page *)e->data;unsigned c=e->code;
    if(c==24 && p->view && o==p->panel) {tracks(p,e->param);return;}
    if(c>13 || !((0x210eU>>c)&1)) return;
    Obj d=dev();if(!d) return;
    if((*(volatile uint8_t *)(0x200005e6))||!sender()||identity()!=p->identity) {selection();delete_obj(p->panel);return;}
    if(c==1) {capture(p,o,d);return;}
    if(c==13) {
        if(p->edit && e->param) {
            unsigned key=(*(volatile Obj *)(e->param));
            if(key==19 || key==20) {p->preview=clamp(p->preview+(key==19?1:-1));paint(p,0);}
        }
        return;
    }
    if(!p->captured) return;
    unsigned i=p->source,g=target(i);
    if(o!=(i==BLANK?p->panel:p->keys[i])) return;
    if(c==3) {p->captured=0;p->preview=0;solo_end(p);paint(p,0);return;}
    int pointer=(*(volatile uint8_t *)((*(volatile Obj *)(d))))==1;
    int dx=0,dy=0,drag=0,value=0;
    if(pointer) {
        dx=*(int16_t *)(d+8)-p->start_x;dy=*(int16_t *)(d+10)-p->start_y;
        if(p->view==2) {
            int peak=p->peak_x;
            if(peak!=512) {
                if(peak+dx>12) p->peak_x=512;
                else if(-dx>peak) p->peak_x=-dx;
            }
        }
        int ax=mag(dx),ay=mag(dy);
        if(ay>p->max_y) p->max_y=ay;
        if(!p->axis && (ax>=10 || ay>=10)) p->axis=ax>=ay?1:2;
        drag=p->axis && p->initial>0;
        if(drag) value=p->initial+(p->axis==2?-dy:dx)/10;
    }
    if(c!=8) {
        if(drag) {choose(p,g);p->preview=clamp(value);paint(p,0);}
        else if(!p->axis && !p->view && !p->solo && i<17 && (*(volatile uint32_t *)0x20000ae0)-p->start_time>=500) solo_begin(p,g);
        return;
    }
    p->captured=0;
    const char *note=0;
    if(p->solo) solo_end(p);
    else if(drag) note=adjust(g,value);
    else if(p->axis) {swipe(p,d,dx);return;}
    else if(i==BACK) {back_to_parent(p,d);return;}
    else if(i==POWER) {pane(p,p->view?3-p->view:1);return;}
    else note=tap(p,i,pointer);
    if(!p->edit) p->preview=0;
    paint(p,note);
}
static void cleanup(Event *e) {
    if(e->target!=e->current) return;
    Page *p=(Page *)e->data;solo_end(p);
    if((*(volatile Obj *)((*(volatile Obj *)(0x20000a34 -8))+0x54))==p->group) bind((*(volatile Obj *)(0x20000a34 -8)),p->previous);
    for(unsigned i=0;i<END;i++) if(p->keys[i]) remove_key(p->keys[i]);
    if(p->group) {list_remove(0x200aaa94,p->group);release(p->group);}
    release((Obj)p);
}
extern int page_room(void);
int radio_open_tile(Obj source) {
    if(!source || !sender() || (*(volatile uint8_t *)(0x200005e6)) || !(*(volatile Obj *)(0x20000a34 -8))) return 0;
    if(((*(volatile uint8_t *)(0x200005e4 +7))!=5 || !(*(volatile Obj *)(0x200005e4 +0x8c)) || source!=child((*(volatile Obj *)(0x200005e4 +0x8c)),8) ||
            (*(volatile Obj *)(source+4))!=child((*(volatile Obj *)(0x200005e4 +0x64)),-1) ||
            ((*(volatile Obj *)(source+28))&1) || (*(uint16_t *)(source+32)&128))) return 0;
    if((*(volatile Obj *)((*(volatile Obj *)(0x20000a34 -8))+0x54))!=(*(volatile Obj *)(0x20000a34)) || !page_room()) return 0;
    Obj screen=source;while((*(volatile Obj *)(screen+4))) screen=(*(volatile Obj *)(screen+4));
    Page *p=(Page *)allocate(sizeof *p);if(!p) return 0;
    zero(p,sizeof *p);
    p->previous=(*(volatile Obj *)((*(volatile Obj *)(0x20000a34 -8))+0x54));p->identity=identity();p->origin=source;
    p->panel=container(screen,1,0,0,480,360);
    if(!p->panel) {release((Obj)p);return 0;}
    if(!listen(p->panel,cleanup,33,(Obj)p)) {delete_obj(p->panel);release((Obj)p);return 0;}
    press_lock(p->panel);page_surface(p->panel);
    p->group=group_new();if(!p->group) goto failed;
    p->target=ALL;
    for(unsigned i=0;i<END;i++) {
        Obj k=button(p->panel,1,0,0,74,48,1);if(!k) goto failed;
        p->keys[i]=k;
        Obj f=i==BACK?0x8079bdc:0x805ad94;
        const char *s=i<17?names[i]:i==17?"ALL":i==BACK?(const char *)0x80497f8:i==SYNC?"Sync":"Power >";
        if(!page_caption(k,f,s) || !listen(k,input,0,(Obj)p)) goto failed;
        press_lock(k);
        remove_style(k,0x10000884,0);
        remove_style(k,0x1000088c,0x20);
        border_color(k,0xffff,2);border_width(k,3,2);group_add(p->group,k);
    }
    box(p->keys[SYNC],10,290,220,60);
    int x=-252,y=-93;
    for(unsigned i=0;i<10;i++) {
        Obj val=label(p->panel,8,x,y,0x805ad94,65535,"-");
        if(!val) goto failed;
        p->values[i]=val;clear_flag(val,0x8012);
        y+=59;if(i==4) {x=-16;y=-93;}
    }
    p->status=label(p->panel,1,8,7,0x805ad94,65535,"");
    if(!p->status || !listen(p->panel,input,0,(Obj)p)) goto failed;
    bind((*(volatile Obj *)(0x20000a34 -8)),p->group);pane(p,0);return 1;
failed:
    delete_obj(p->panel);return 0;
}
static void clicked(Event *e) {radio_open_tile(e->target);}
void register_lamp(void) {
    Obj grid=(*(volatile Obj *)(0x200005e4 +0x8c));
    if(!grid) return;
    Obj tile=child(grid,8);
    if(!tile || !((*(volatile Obj *)(tile+28))&1)) return;
    if(listen(tile,clicked,4,0)) clear_flag(tile,1);
}
typedef struct { Listener callback; Obj data; uint8_t filter; } Hook;
int rollout_lamp_back(void) {
    if ((*(volatile uint8_t *)(0x200005e4 +7))!=5) return 0;
    Obj root=(*(volatile Obj *)(0x200005e4 +0x64));
    Obj panel=root ? child(root,-1) : 0;
    Obj spec=panel ? (*(volatile Obj *)(panel+8)) : 0;
    Hook *hook=spec ? (Hook *)(*(volatile Obj *)(spec+12)) : 0;
    if (!hook || hook->callback!=cleanup || hook->filter!=33) return 0;
    Page *p=(Page *)hook->data;
    if (p->panel!=panel) return 0;
    back_to_parent(p,(*(volatile Obj *)(0x20000a34 -8)));
    return 1;
}
