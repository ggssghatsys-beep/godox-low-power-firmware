/* iT32 V1.18 ttl-duplex/page.c with ttl-godox labels, ported to R V1.02. */
#include <stdint.h>

extern unsigned ttl_get(void);
extern int pref_ttl(unsigned bits);
extern void modal_close(void);
extern void modal_refresh(void);
extern const char ttl3_font[];

typedef struct { int16_t x1,y1,x2,y2; } Ttl3Area;
typedef struct { int16_t x,y; uint8_t focus,pressed,contact,failed; } Ttl3State;
_Static_assert(sizeof(Ttl3State)<=32, "TTL page allocation");
#define T3 ((volatile Ttl3State*)0x1000fb00)
#define T3_BYTE(a) (*(volatile uint8_t*)(a))
#define T3_AREA(x,y,r,b) ((Ttl3Area){x,y,r,b})
#define T3_FACE 0x0806a9d0U
#define T3_BACK 4

static int ttl3_blocked(void) {
    return T3_BYTE(0x20000b88) || T3_BYTE(0x20000b72) ||
           T3_BYTE(0x20000ab9) || (T3_BYTE(0x2000009d)&16);
}

static void ttl3_box(void *ctx,Ttl3Area a,unsigned color,int radius) {
    union {uint32_t w[14];uint16_t h[28];uint8_t b[56];} d;
    ((void (*)(void *,unsigned))0x0804b5a1)(&d,sizeof d);
    d.h[0]=radius; d.b[3]=255; d.h[2]=color;
    typedef void (*Fill)(void *,void *,const Ttl3Area *);
    Fill fill=*(Fill*)((uint8_t*)ctx+16);
    if(fill)fill(ctx,&d,&a);
}

static void ttl3_caption(void *ctx,Ttl3Area a,const char *s,unsigned color,uintptr_t face) {
    union {uint32_t w[8];uint16_t h[16];uint8_t b[32];} d;
    ((void (*)(void *))0x08043aed)(&d);
    d.w[0]=face; d.h[6]=color; d.b[28]=2;
    a.y1+=(a.y2-a.y1+1-*(const int16_t*)(face+8))/2;
    typedef void (*Draw)(void *,void *,const Ttl3Area *,const char *,void *);
    ((Draw)0x08043525)(ctx,&d,&a,s,0);
}

static Ttl3Area ttl3_option(int col,int row) {
    int x=10+154*col, y=65+51*row;
    return T3_AREA(x,y,x+145,y+43);
}

void ttl3_draw(void *ctx) {
    int en=T3_BYTE(0x20001570+T3_BYTE(0x200000d8))==1;
    uintptr_t f=en?T3_FACE:(uintptr_t)ttl3_font;
    unsigned bits=ttl_get();
    ttl3_box(ctx,T3_AREA(0,0,319,171),0x1082,0);
    ttl3_caption(ctx,T3_AREA(4,1,52,33),"\xee\x9a\x92",T3->focus==T3_BACK?0xfea0:0xffff,0x08087584);
    ttl3_caption(ctx,T3_AREA(54,1,265,33),T3->failed?"Save failed":en?"TTL Protocol":"TTL协议",0xffff,T3->failed?T3_FACE:f);
    for(int col=0;col<2;++col) {
        Ttl3Area a=ttl3_option(col,0); a.y1=34; a.y2=62;
        ttl3_caption(ctx,a,col?(en?"Transmit":"发射"):(en?"Receive":"接收"),0xffff,f);
        for(int row=0;row<2;++row) {
            a=ttl3_option(col,row);
            int selected=((bits>>col)&1U)==(unsigned)row;
            ttl3_box(ctx,a,T3->focus==2*col+row?0xfea0:0x4a69,6);
            a.x1+=2; a.y1+=2; a.x2-=2; a.y2-=2;
            ttl3_box(ctx,a,selected?0x3983:0x2125,4);
            const char *s=col?(row?(en?"Direct EV":"精准线性协议"):(en?"Godox":"Godox协议"))
                             :(row?(en?"Auto":"自动跟随"):(en?"Stock only":"仅原厂"));
            ttl3_caption(ctx,a,s,selected?0xfea0:0xffff,f);
        }
    }
}

void ttl3_open(void) {
    T3->focus=ttl_get()&1U;
    T3->pressed=T3->contact=T3->failed=0;
    modal_refresh();
}

static void ttl3_choose(unsigned choice) {
    if(choice==T3_BACK){modal_close();return;}
    T3->focus=choice;
    T3->failed=0;
    unsigned old=ttl_get(), col=choice>>1;
    unsigned bits=(old&~(1U<<col))|((choice&1U)<<col);
    if(bits!=old && !pref_ttl(bits)) T3->failed=1;
    modal_refresh();
}

static int ttl3_target(int x,int y) {
    if(x>=0 && x<54 && y>=0 && y<=33)return T3_BACK;
    for(int i=0;i<4;i++){
        Ttl3Area a=ttl3_option(i/2,i%2);
        if(x>=a.x1&&x<=a.x2&&y>=a.y1&&y<=a.y2)return i;
    }
    return -1;
}

void ttl3_touch(int x,int y,int down) {
    if(ttl3_blocked()){T3->contact=0;return;}
    if(down&&!T3->contact){T3->x=x;T3->y=y;T3->contact=1;}
    if(T3->contact&&(x-T3->x>12||T3->x-x>12||y-T3->y>12||T3->y-y>12)) T3->contact=2;
    if(!down){
        int t=ttl3_target(x,y);
        int ok=T3->contact==1 && t>=0 && t==ttl3_target(T3->x,T3->y);
        T3->contact=0;
        if(ok)ttl3_choose(t);
    }
}

void ttl3_encoder(int delta,int down) {
    if(ttl3_blocked()){T3->pressed=0;return;}
    if(delta){T3->focus=(T3->focus+(delta>0?1:4))%5;modal_refresh();}
    int choose=!down&&T3->pressed;
    T3->pressed=down!=0;
    if(choose)ttl3_choose(T3->focus);
}
