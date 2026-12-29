/* Port of upstream modeling-standby it32-ui-work/src/{grid,paint}.c */
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>

typedef uintptr_t Obj;
typedef struct { int16_t x1, y1, x2, y2; } Area;
typedef struct { int16_t x, y; } Point;
#define U8(addr) (*(volatile uint8_t *)(uintptr_t)(addr))
#define U32(addr) (*(volatile uint32_t *)(uintptr_t)(addr))


/* R V1.02 native LVGL routines. Addresses and prototypes checked against
 * stock, including the four button slots and the event user_data field.
 * The original prev and next routines belong to the R group-ring build. */
#define ROM(addr,ret,...) ((ret(*)(__VA_ARGS__))((addr)|1u))
#define open_native ROM(0x08058f70,void,void)
#define register_event ROM(0x0804b678,Obj,Obj,void (*)(uint8_t *),unsigned,Obj)
#define screen_active ROM(0x08042f46,Obj,Obj)
#define display_default ROM(0x08042f6c,Obj,Obj)
#define invalidate_obj ROM(0x0804e320,void,Obj)
#define get_point ROM(0x08049488,void,Obj,Point *)
#define child_count ROM(0x0804cb6e,unsigned,Obj)
#define child_at ROM(0x0804cb48,Obj,Obj,int)
#define flag_add ROM(0x0804b71a,void,Obj,unsigned)
#define flag_clear ROM(0x0804c046,void,Obj,unsigned)
#define group_focused ROM(0x080484d4,Obj,Obj)
#define group_clear ROM(0x08048544,void,Obj)
#define group_add ROM(0x080482b8,void,Obj,Obj)
#define native_prev ROM(0x080a05dc,void,Obj)
#define native_next ROM(0x080a05d8,void,Obj)
#define event_send ROM(0x08047868,int,Obj,unsigned,Obj)
#define zero_bytes ROM(0x0804b5a0,void,void *,unsigned)
#define label_init ROM(0x08043aec,void,void *)
#define label_draw ROM(0x08043524,void,void *,void *,const Area *,const char *,void *)
static void center_white(void *ctx, Area area,const char *s, uintptr_t font){
    union { uint32_t word[8]; uint16_t half[16]; uint8_t byte[32]; } style;
    label_init(&style);
    style.word[0]=font;
    style.half[6]=0xffff;
    style.byte[28]=2;
    area.y1+=8;
    label_draw(ctx,&style,&area,s,NULL);
}
static Area link_cell(unsigned id) {
    int x=(id%6)*52+2,y=(id/6)*43+2;
    return (Area){x,y,x+49,y+40};
}
static const char group_names[][2]={"M","A","B","C","D","E","F","0","1","2","3","4","5","6","7","8","9"};


/* Both views use the same release draw descriptor. The model accepts a
 * missing renderer, while the Multi popup requires its installed renderer. */
__attribute__((noinline)) static void fill_rect(void *ctx, const Area *area, unsigned color, unsigned radius,
               unsigned opacity, bool callback_required) {
    union { uint32_t words[14]; uint16_t halves[28]; uint8_t bytes[56]; } style;
    zero_bytes(&style, sizeof style);
    style.halves[0] = radius;
    style.bytes[3] = opacity;
    style.halves[2] = color;
    typedef void (*Fill)(void *, void *, const Area *);
    Fill fill = *(Fill *)((uint8_t *)ctx + 16);
    if (callback_required || fill) {
        fill(ctx, &style, area);
    }
}

__attribute__((noinline)) static void inset_area(Area *area, int n) {
    area->x1 += n;
    area->y1 += n;
    area->x2 -= n;
    area->y2 -= n;
}


/* The four stock slots are MABC or ABCD. D is shared with slot 4 on
 * non-Canon mounts; never overwrite the original Multi power or limits. */
typedef struct {
    uint16_t mask, sent;
    uint8_t power, channel, id, valid, bias, restore;
} MultiState;
#define EXT ((volatile MultiState *)0x1000fc60)
#define ROLE U8(0x20000828)
#define BIAS U8(0x200000c9)
#define CHANNEL U8(0x20000829)
#define IDENT U8(0x2000082b)
#define LEVEL U8(0x1000ff34)
#define BLOCKED (U8(0x200000a5)&0x80)
#define MULTI ((U8(0x20000afb)&3)==2)
#define SEND ROM(0x08022e80,void,unsigned,unsigned,unsigned)
#define WAIT ROM(0x08036be0,void,unsigned)
static unsigned ext_get_mask(void){return EXT->mask;}
static void ext_set_mask(unsigned value){
    EXT->mask=value;
    if(BIAS) U8(0x20000b42)=value&1;
}

/* R stock already broadcasts B1=2 and sends BE/BF (count/frequency).
 * Only append missing BD properties. Native addressing adds 10 and
 * subtracts BIAS. Logical F is 5, and logical 6 wraps to wire zero. */
void multi_rf(unsigned force){
    if(ROLE!=3 || !MULTI || BLOCKED || BIAS>1) return;
    unsigned count=U8(0x200000cf);
    if(count<3 || count>4) return;
    unsigned level=LEVEL;
    if(level!=255 && (level<20 || level>70)) return;
    unsigned selected=EXT->mask;
    if(!BIAS) selected=(selected&~1u)|(U8(0x20000b41)==1);
    if(!EXT->valid || EXT->channel!=CHANNEL || EXT->id!=IDENT || EXT->bias!=BIAS)force=1;
    unsigned pending=force?0x1fff:(selected^EXT->sent);
    if(EXT->power!=level) pending|=selected;
    if(!pending)return;
    EXT->valid=0;
    for(unsigned i=count;i<16;i++){
        unsigned bit=1u<<(i-3);
        if(!(pending&bit))continue;
        if(BLOCKED || ROLE!=3 || !MULTI)return;
        SEND((i+BIAS-(i>=6?16:0))&255,0xbd,(selected&bit)?level:255);
        WAIT(500);
    }
    EXT->channel=CHANNEL; EXT->id=IDENT; EXT->bias=BIAS;
    EXT->sent=selected; EXT->power=level; EXT->valid=1; EXT->restore=1;
}


/* Multi popup's existing four LVGL user_data bytes. */
typedef struct { uint8_t focus, armed, owner, tag; } Grid;
enum { BACK = 17, NONE = 255, TAG = 0x75, POINTER = 1, KEY = 2 };
#define UI(offset) U32(0x20001a2cu + (offset))
#define POPUP UI(0x188)
#define GROUP U32(0x20001054)
#define TOUCH U32(0x20001048)
#define ENCODER U32(0x2000104c)
#define MODEL_FONT_24 0x0806fd58u

static Grid *state(Obj obj) { return (Grid *)(obj + 16); }
static __attribute__((noinline)) int first_id(void) { return U8(0x200000bc) == 1; }
static bool tagged(Obj obj) { return (unsigned)(state(obj)->tag - TAG) <= 1; }
static bool context(void) {
    return U8(0x20000828) == 3 && U8(0x20000be7) == 1 &&
           U8(0x200000c9) <= 1 && U8(0x200000c9) == (U8(0x200000bc) != 1) &&
           (U8(0x20000afb) & 3) == 2 && !U8(0x20000db0);
}
static bool owns(Obj obj) {
    return obj && obj == POPUP && state(obj)->tag == TAG + first_id() && context() &&
           screen_active(0) == U32(obj + 4) && display_default(0) == U32(0x20000c54);
}
static bool input_blocked(void) { return U8(0x20000be2) || U8(0x20000be1); }
static uint32_t mask_get(void) { return ext_get_mask() & 0x1fff; }
static unsigned native_d(void) { return U8(0x20000b41) == 1; }

static __attribute__((noinline)) Area grid_bounds(int id) {
    if (id == BACK) return (Area){2, 132, 309, 168};
    return link_cell(id);
}
static __attribute__((noinline)) void box(void *ctx, const Area *area, unsigned color) {
    fill_rect(ctx, area, color, 0, 255, true);
}
static void paint(Obj obj, void *ctx) {
    uint32_t mask = (mask_get() << 4) | ((U8(0x200009fa) << first_id()) & 15);
    if (first_id()) mask = (mask & ~(1u << 4)) | (native_d() << 4);
    const Area screen = {0, 0, 319, 171};
    box(ctx, &screen, 0);
    for (int id = first_id(); id <= BACK; id++) {
        Area cell = grid_bounds(id);
        if (state(obj)->focus == id) {
            box(ctx, &cell, 0xffff);
            inset_area(&cell, 2);
        }
        box(ctx, &cell, (mask & (1u << id)) ? 0x7b80 : 0x2104);
        center_white(ctx, cell, id == BACK ? "OK" : group_names[id], MODEL_FONT_24);
    }
}
static int hit(Obj device) {
    Point p;
    get_point(device, &p);
    for (int id = first_id(); id <= BACK; id++) {
        Area a = grid_bounds(id);
        if (p.x >= a.x1 && p.x <= a.x2 && p.y >= a.y1 && p.y <= a.y2) return id;
    }
    return NONE;
}

extern void multi_close(void);
void multi_redraw(void){ Obj o=POPUP;if(o) invalidate_obj(o); }
static void activate(Obj obj, int id) {
    if (id == BACK) {multi_close();return;}
    unsigned slot=id-first_id();
    if (slot < 4) {
        U8(0x20000aec)=slot;
        U8(0x20000b3e + slot)=U8(0x20000b3e + slot)!=1;
        unsigned bit=1u<<slot;
        U8(0x200009fa)=(U8(0x200009fa)&~bit)|(U8(0x20000b3e + slot)?bit:0);
    }
    if (id>=4) {
        uint32_t mask=mask_get()^(1u<<(id-4));
        if(first_id() && id==4) mask=(mask&~1u)|native_d();
        ext_set_mask(mask);
    }
    invalidate_obj(obj);
}

/* The native side label has space for four rows. Keep its layout and
 * represent larger combinations by three group names and a plus. */
unsigned multi_summary(char *dst) {
    unsigned mask=(mask_get()<<4)|((U8(0x200009fa)<<first_id())&15);
    if(first_id()) mask=(mask&~16u)|(native_d()<<4);
    unsigned n=0;
    for(unsigned i=first_id();i<17;i++){
        if(!(mask&(1u<<i))) continue;
        if(n==4){ dst[6]='+';break; }
        dst[n*2]=group_names[i][0];dst[n*2+1]='\n';n++;
    }
    dst[n*2]=0;
    if(UI(0x174)) ROM(0x0804fe8c,void,Obj,Obj,unsigned)(UI(0x174),MODEL_FONT_24,0);
    return n*2;
}
static void event(uint8_t *e) {
    Obj obj = *(Obj *)e;
    if (obj != *(Obj *)(e + 4) || !obj || obj != POPUP || !tagged(obj)) return;
    unsigned code = e[8] & 127;
    Grid *s = state(obj);
    if (!owns(obj)) {
        s->armed = NONE;

        return;
    }
    Obj arg = *(Obj *)(e + 16);
    if (code == 22) {
        if (arg) paint(obj, (void *)arg);
        return;
    }
    if (input_blocked() || code == 15 || code == 3) {
        s->armed = NONE;
        return;
    }
    if (!arg || (arg != TOUCH && arg != ENCODER)) return;
    int owner = arg == TOUCH ? POINTER : KEY;
    if (code == 1) {
        if (owner == KEY && s->owner == POINTER && s->armed != NONE) return;
        s->owner = owner;
        s->armed = owner == KEY ? s->focus : hit(arg);
        if (s->armed != NONE) {
            s->focus = s->armed;
            invalidate_obj(obj);
        }
    } else if (code == 2 && owner == POINTER && s->owner == owner && hit(arg) != s->armed) {
        s->armed = NONE;
    } else if (code == 4 && s->owner == owner) {
        int id = s->armed;
        s->armed = NONE;
        if (id != NONE && id == s->focus && (owner == KEY || id == hit(arg))) {
            activate(obj, id);
        }
    }
}
void multi_install(void) {

    Obj obj = POPUP;
    if (!obj) return;
    if (!register_event(obj, event, 0, 0)) {multi_close();return;}
    *state(obj) = (Grid){first_id(), NONE, 0, TAG + first_id()};

    flag_clear(obj, 0x10);
    flag_add(obj, 2);
    group_clear(GROUP);
    group_add(GROUP, obj);
    invalidate_obj(obj);
}
static void rotate(Obj group, int dir) {
    Obj obj = group_focused(group);
    if (obj && group == GROUP && obj == POPUP && tagged(obj) && !owns(obj)) {
        state(obj)->armed=NONE;
        return;
    }
    if (group == GROUP && owns(obj)) {
        if (input_blocked()) return;
        Grid *s = state(obj);
        int id = s->focus + dir;
        s->focus = id < first_id() ? BACK : id > BACK ? first_id() : id;
        s->armed = NONE;
        invalidate_obj(obj);
    } else if (dir < 0) native_prev(group);
    else native_next(group);
}
void multi_prev(Obj group) { rotate(group, -1); }
void multi_next(Obj group) { rotate(group, 1); }


/* B1=Multi is broadcast. Return E..9 to their saved Gr values once
 * on leaving Multi on the same radio identity. The R core owns A..D.
 * No action on normal Gr service or an unrelated wireless layout. */
void multi_restore(void){
    if(!EXT->restore || BLOCKED || ROLE!=3 || MULTI)return;
    if(EXT->channel!=CHANNEL || EXT->id!=IDENT || EXT->bias!=BIAS){
        EXT->restore=0;
        return;
    }
    for(unsigned i=4;i<16;i++){
        unsigned addr=(i+BIAS-(i>=6?16:0))&255;
        unsigned mode=U8(0x1000ffa0+2*(i-4));
        unsigned power=U8(0x1000ffa1+2*(i-4));
        if(BLOCKED || ROLE!=3 || MULTI)return;
        SEND(addr,0xb1,1);
        WAIT(200);
        if(BLOCKED || ROLE!=3 || MULTI)return;
        SEND(addr,0xbc,mode==1 && power<=100 ? power:255);
        WAIT(200);
    }
    EXT->restore=0;
    EXT->valid=0;
}
_Static_assert(sizeof(MultiState)<=0x30 && offsetof(MultiState,valid)==7,"Multi CCM layout");
