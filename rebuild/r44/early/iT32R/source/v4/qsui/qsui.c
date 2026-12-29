/* Page 4: terminal V1.18 quick-select grid, independent of the host modal. */
#include <stdint.h>
extern unsigned qs_enter(void),qs_busy(void),lamps_live(void);
extern void qs_mask(unsigned),modal_close(void),modal_refresh(void);

typedef struct {
    uint32_t mask;
    uint8_t mount,focus,pressed,contact,armed;
    int16_t x,y;
    uint16_t tick;
} Quick;
#define Q ((volatile Quick*)0x1000f940)
#define MOUNT (*(volatile uint8_t*)0x200000c9)
#define TICK (*(volatile uint16_t*)0x20001100)
_Static_assert(sizeof(Quick)<=64,"selector state");
typedef struct {int16_t x,y,r,b;} Rect;
enum { WHITE=0xffff, GRAY=0x94b2, SHADE=0x18c3, GOLD=0xfd20, SELECT=0x39a4 };

static Rect qsui_cell(unsigned i) {
    int x=2+52*(i%6),y=4+42*(i/6);
    return (Rect){x,y,x+49,y+39};
}
static void qsui_fill(void *ctx,Rect a,unsigned color,unsigned radius) {
    union {uint32_t w[14];uint16_t h[28];uint8_t b[56];} d;
    ((void (*)(void *,unsigned))0x0804b5a1)(&d,sizeof d);
    d.h[0]=radius;d.b[3]=255;d.h[2]=color;
    typedef void (*Fill)(void *,void *,const Rect *);
    Fill fill=*(Fill*)((uint8_t*)ctx+16);
    if(fill)fill(ctx,&d,&a);
}
static void qsui_label(void *ctx,Rect a,unsigned i,unsigned color) {
    union {uint32_t w[8];uint16_t h[16];uint8_t b[32];} d;
    ((void (*)(void *))0x08043aed)(&d);
    d.w[0]=i==17?0x08087584:0x0806fd58;
    d.h[6]=color;d.b[28]=2;
    a.y+=9;
    char name[2]={ "MABCDEF0123456789"[i],0 };
    typedef void (*Draw)(void *,void *,const Rect *,const char *,void *);
    ((Draw)0x08043525)(ctx,&d,&a,i==17?"\xee\x9a\x92":name,0);
}
static unsigned qsui_live(void) {
    unsigned live=lamps_live()&0x1ffff;
    if(Q->mount!=MOUNT) {
        Q->mount=MOUNT;
        Q->mask=0;
        Q->focus=0;
    }
    Q->mask&=live;
    if(Q->focus>=17 || !(live>>Q->focus & 1))
        Q->focus=live?__builtin_ctz(live):0;
    return live;
}
void qsui_open(void) {
    if(!qs_enter()){modal_close();return;}
    Q->pressed=Q->contact=Q->armed=0;
    qsui_live();
    qs_mask(Q->mask);
    modal_refresh();
}
void qsui_draw(void *ctx) {
    unsigned live=qsui_live();
    qsui_fill(ctx,(Rect){0,0,319,171},0,0);
    for(unsigned i=0;i<18;i++){
        Rect a=qsui_cell(i);
        unsigned active=live>>i&1,sel=Q->mask>>i&1;
        unsigned ink=sel?GOLD:WHITE;
        if(active && i==Q->focus){
            qsui_fill(ctx,a,WHITE,8);
            qsui_fill(ctx,(Rect){a.x+2,a.y+2,a.r-2,a.b-2},sel?SELECT:SHADE,6);
        }else qsui_fill(ctx,a,sel?SELECT:SHADE,8);
        if(active)qsui_fill(ctx,(Rect){a.r-8,a.y+4,a.r-4,a.y+8},ink,2);
        qsui_label(ctx,a,i,active||i==17?ink:GRAY);
    }
    if(qs_busy())qsui_fill(ctx,(Rect){306,4,314,12},GOLD,4);
}
static void qsui_toggle(unsigned i) {
    if(i==17){modal_close();return;}
    if(i<17 && (qsui_live() & (1u<<i))) {
        Q->focus=i;
        Q->mask^=1u<<i;
        qs_mask(Q->mask);
        modal_refresh();
    }
}
static int qsui_abs(int v){return v<0?-v:v;}
void qsui_touch(int x,int y,int down) {
    if(down&&!Q->contact){
        Q->x=x;Q->y=y;Q->contact=1;Q->armed=0;Q->tick=TICK;
    }
    if(!Q->contact)return;
    int dx=Q->x-x,dy=qsui_abs(Q->y-y);
    if(Q->x>=280) {
        int swipe=dx>=26 && dx>=dy+12 && dx*2>=dy*3 &&
                  (dx>=36 || (uint16_t)(TICK-Q->tick)<=180);
        if(down) {
            if(swipe)Q->armed=1;
            else if(dx<14 || dy>=dx)Q->armed=0;
        } else if(Q->armed || ((x||y)&&swipe)){
            Q->contact=0;modal_close();return;
        }
    }
    if(down)return;
    Q->contact=0;
    if(qsui_abs(dx)>6||dy>9)return;
    for(unsigned i=0;i<18;i++){
        Rect a=qsui_cell(i);
        if(x>=a.x&&x<=a.r&&y>=a.y&&y<=a.b){qsui_toggle(i);return;}
    }
}
void qsui_encoder(int delta,int down) {
    unsigned live=qsui_live();
    if(live && delta) {
        unsigned n=0;
        for(unsigned v=live;v;v&=v-1)n++;
        int steps=delta%(int)n;
        unsigned i=Q->focus;
        while(steps) {
            i=(i+(steps>0?1:16))%17;
            if(live>>i&1)steps+=steps>0?-1:1;
        }
        Q->focus=i;
        modal_refresh();
    }
    if(down&&!Q->pressed)qsui_toggle(Q->focus);
    Q->pressed=down!=0;
}
