/* iT32R V1.02. Adapted from upstream preset-page/layers/it32-preset-page/ui/page.c.
 * Geometry, masks, labels and hitboxes follow the published mounted-idle BIN.
 * The parent modal owns lifecycle, physical key chords and down-swipe resume. */
#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>
typedef struct { int16_t x1,y1,x2,y2; } Area;
#define U8(a) (*(volatile uint8_t *)(a))
#define zero_bytes ((void(*)(void*,unsigned))0x0804b5a1u)
#define label_init ((void(*)(void*))0x08043aedu)
#define label_draw ((void(*)(void*,void*,const Area*,const char*,void*))0x08043525u)
extern void modal_close(void), modal_refresh(void);
extern unsigned preset_fields(unsigned);
extern int preset_apply(unsigned),preset_save(unsigned,unsigned),preset_delete(unsigned),preset_clear(void);
extern const char pre3_icons,pre3_actions,pre3_dialog,pre3_status,pre3_big,pre3_small;
#define FACE ((uintptr_t)&pre3_dialog)
#define ICON ((uintptr_t)&pre3_icons)
#define SMALL ((uintptr_t)&pre3_small)
#define BIG ((uintptr_t)&pre3_big)
#define STATUS ((uintptr_t)&pre3_status)
#define SLOT (S->slot)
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

enum { WHITE=0xffff, GOLD=0xfea0, DIM=0x6b8e, BG=0x1082, TILE=0x2125, EDGE=0x4a69 };
enum { BASE, SAVE, OVERWRITE, DELETE, CLEAR };
typedef struct {
    uint8_t slot, active; uint16_t reserved; int16_t x, y;
    uint8_t down, start_slot, dialog, mask, fields, bookmark, wait, result;
} Page;
_Static_assert(sizeof(Page)==16,"page allocation");
#define S ((Page*)0x1000fb20u)
#define A(x,y,r,b) ((Area){x,y,r,b})
static void rect(void *ctx, Area a, unsigned color, int radius) {
    fill_rect(ctx,&a,color,radius,255,false);
}
static void frame(void *ctx, Area a, unsigned edge, unsigned bg, int radius) {
    rect(ctx,a,edge,radius); inset_area(&a,1); rect(ctx,a,bg,radius-1);
}
static void label(void *ctx, Area a,const char *s, uintptr_t face, unsigned color) {
    union {uint32_t w[8]; uint16_t h[16]; uint8_t b[32];} style;
    a.y1+=(a.y2-a.y1+1-*(const int16_t*)(face+8))/2;
    label_init(&style); style.w[0]=face; style.h[6]=color; style.b[28]=2;
    label_draw(ctx,&style,&a,s,0);
}
static const char *const ops[]={"Apply","Save","Delete","Clear"};
static const char *const fields[]={"功率","焦距","造型灯"};
static const char *const prompts[]={"","Save","Overwrite","Delete","Clear current"};
static Area action_box(int i){return A(182,35+34*i,310,64+34*i);}
static void button(void *ctx,Area a,const char *s,int selected,int enabled) {
    frame(ctx,a,selected?GOLD:EDGE,selected?0x31a2:TILE,4);
    label(ctx,a,s,S->dialog?FACE:(uintptr_t)&pre3_actions,selected?GOLD:enabled?WHITE:DIM);
}
/* The native preset strip edits live group banks only in these roles. */
static int supports_live_groups(void){
    unsigned brand=U8(0x200000bc);
    return brand>=1 && brand<=7 && brand!=6 && U8(0x20000be7)==1 && (U8(0x20000afb)&3)!=2;
}
static int action_enabled(int action){
    if(action==2)return S->fields!=0;
    return supports_live_groups() && (action!=0 || S->fields);
}
void pre3_draw(void *ctx) {
    rect(ctx,A(0,0,319,171),BG,0);
    if(S->dialog){
        int d=S->dialog;
        if(d!=CLEAR){
            char slot[]={'P',(char)('1'+(SLOT&7)),0};
            label(ctx,A(55,13,145,48),slot,BIG,GOLD);
        }
        label(ctx,A(d==CLEAR?15:122,13,d==CLEAR?304:254,48),prompts[d],FACE,GOLD);
        if(d==SAVE) for(int i=0;i<3;i++)button(ctx,A(5+i*104,55,106+i*104,104),fields[i],S->mask&(1<<i),1);
        button(ctx,A(8,111,157,160),"Cancel",0,1);
        button(ctx,A(162,111,311,160),"Confirm",0,d!=SAVE||S->mask);
        return;
    }
    const int phase=S->result>=32 ? (int)S->result-64 : 0;
    const int center=100+phase;
    for(int k=-2;k<=2;k++){
        int dist=k<0?-k:k,half=dist==0?67:dist==1?50:34;
        int cy=center+k*(dist==2?34:37),height=dist==0?17:dist==1?12:8;
        Area a=A(86-half,cy-height,86+half,cy+height);
        frame(ctx,a,dist==0?GOLD:dist==1?EDGE:TILE,dist==0?0x3183:TILE,5);
        char p[]={'P',(char)('1'+((SLOT+k)&7)),0};
        label(ctx,a,p,dist==0?BIG:SMALL,dist==0?GOLD:dist==1?WHITE:DIM);
    }
    rect(ctx,A(0,0,319,28),BG,0);
    label(ctx,A(4,1,67,26),S->result==2?"Error":S->result==1?"Done":S->fields?"Saved":"Empty",STATUS,S->result==2?0xfa88:WHITE);
    label(ctx,A(73,1,93,26),"\ue001",ICON,S->fields&1?GOLD:DIM);
    label(ctx,A(98,1,130,26),"mm",SMALL,S->fields&2?GOLD:DIM);
    label(ctx,A(136,1,156,26),"\ue002",ICON,S->fields&4?GOLD:DIM);
    label(ctx,A(269,0,314,27),"\ue003",ICON,WHITE);
    rect(ctx,A(7,28,312,28),EDGE,0);
    for(int i=0;i<4;i++)button(ctx,action_box(i),ops[i],0,action_enabled(i));
}
static void select_slot(unsigned n){
    SLOT=n&7; S->fields=preset_fields(SLOT); S->result=0;
}
void pre3_open(void){
    S->active=1; S->dialog=BASE; S->down=0; S->bookmark=0; S->wait=0;
    select_slot(SLOT); modal_refresh();
}
unsigned pre3_bookmark(void){return S->bookmark;}
static void close_page(int master){
    S->active=0; S->down=0; S->bookmark=master;
    modal_close();
}
static void finish(int rc){
    S->fields=preset_fields(SLOT); S->dialog=BASE; S->result=rc?2:1;
}
static int inside(int x,int y,Area a){return x>=a.x1&&x<=a.x2&&y>=a.y1&&y<=a.y2;}
static void tap(int x,int y){
    if(S->dialog){
        if(S->dialog==SAVE && y>=55 && y<=104 && x>=5 && x<=314){int n=(x-5)/104;if(n<3 && (x-5)%104<=101)S->mask^=1u<<n;}
        else if(inside(x,y,A(8,111,157,160)))S->dialog=BASE;
        else if(inside(x,y,A(162,111,311,160))){
            if(S->dialog!=DELETE && !supports_live_groups()){finish(1);return;}
            switch(S->dialog){
            case SAVE: if(!S->mask)break; if(S->fields){S->dialog=OVERWRITE;break;} /* fall through */
            case OVERWRITE: finish(preset_save(SLOT,S->mask));break;
            case DELETE: finish(preset_delete(SLOT));break;
            case CLEAR: finish(preset_clear());break;
            }
        }
        return;
    }
    S->result=0;
    if(x>=260 && y<29){close_page(0);return;}
    if(y<29)return;
    if(x<172){int dy=y-100;int k=dy< -49?-2:dy< -19?-1:dy>49?2:dy>19?1:0;select_slot(SLOT+k);return;}
    for(int i=0;i<4;i++)if(inside(x,y,action_box(i))){
        if(!action_enabled(i))return;
        if(i==0)finish(preset_apply(SLOT));
        if(i==1){S->dialog=SAVE;S->mask=S->fields?S->fields:3;}
        if(i==2)S->dialog=DELETE;
        if(i==3)S->dialog=CLEAR;
        break;
    }
}
static int mag(int n){return n<0?-n:n;}
static int blocked(void){return (U8(0x2000009d)&16)||U8(0x20000b72)||U8(0x20000ab9)||U8(0x20000b88);}
void pre3_touch(int x,int y,int down){
    if(!S->active)return;
    if(S->wait){S->wait=down;return;}
    if(blocked()){S->down=0;S->wait=down;return;}
    if(down&&!S->down){S->x=x;S->y=y;S->start_slot=SLOT;S->down=1;}
    if(!S->down)return;
    int dx=x-S->x,dy=y-S->y;
    if(mag(dx)>8 || mag(dy)>8)S->down=2;
    if(!S->dialog&&S->x>=172&&dy<=-30&&-dy>mag(dx)+6){close_page(1);S->wait=down;return;}
    if(!S->dialog&&S->x<172&&S->y>=29&&mag(dy)>12&&mag(dy)>mag(dx)){
        int travel=dy*7/10,steps=(mag(travel)+15)/30;
        if(dy>0)steps=-steps;
        unsigned n=(S->start_slot+steps)&7;
        unsigned phase=down ? 64+(travel+steps*30) : 0;
        if(n!=SLOT || S->result!=phase){
            if(n!=SLOT)select_slot(n);
            S->result=phase;modal_refresh();
        }
    }else if(!down && S->down==1){tap(x,y);if(S->active)modal_refresh();}
    if(!down){
        S->down=0;
        if(S->active && S->result>=32){S->result=0;modal_refresh();}
    }
}
void pre3_encoder(int delta,int down){
    (void)down;
    if(S->active && delta && !S->dialog && !S->down && !blocked()){
        select_slot(SLOT+(unsigned)delta);
        modal_refresh();
    }
}
