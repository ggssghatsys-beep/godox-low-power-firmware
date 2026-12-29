#include "model.h"
#include "widgets.h"
#include "native_font.h"
#include "slider_layout.h"
/* Font handles in the pinned iT32 V1.18 image. LVGL resolves each glyph
 * using the same face and metrics as the factory interface. */
enum { TEXT_17=0x080651ac, TEXT_24=0x0806ffd0, PAGE_ICON=0x080877a0 };
enum { WHITE=0xffff, YELLOW=0xfd20, GRAY=0x8410, SHADE=0x18c3, TRACK=0x4208 };
static void rect_opacity(void *ctx,Area a,unsigned color,int radius,unsigned opacity) {
    union {uint32_t w[14]; uint16_t h[28]; uint8_t b[56];} d;
    FN(0x0804b618,void (*)(void *,unsigned))(&d,sizeof d);
    d.h[0]=radius; d.b[3]=opacity; d.h[2]=color;
    void (*draw)(void *,void *,const Area *)=*(void (**)(void *,void *,const Area *))((uint8_t *)ctx+16);
    if (draw) draw(ctx,&d,&a);
}
static void rect(void *ctx,Area a,unsigned color,int radius) {
    rect_opacity(ctx,a,color,radius,255);
}
static void raw_label(void *ctx, Area a,const char *str,int color,uint32_t font,int align) {
    union {uint32_t w[8]; uint16_t h[16]; uint8_t b[32];} d;
    FN(0x08043b64,void (*)(void *))(&d);
    d.w[0]=font;
    d.h[6]=color;
    d.b[28]=align;
    FN(0x0804359c,void (*)(void *,void *,Area *,const char *,void *))(ctx,&d,&a,str,0);
}
static void label(void *ctx,Area a,const char *str,int color,uint32_t font) {
    a.y1+=(a.y2-a.y1+1-R16(font+8))/2;
    raw_label(ctx,a,str,color,font,2);
}
static Area inset(Area a,int d) { return (Area){a.x1+d,a.y1+d,a.x2-d,a.y2-d}; }
static void tile(void *ctx,Area a,int id) {
    if (id==S->focus) { rect(ctx,a,WHITE,6); a=inset(a,2); }
    rect(ctx,a,SHADE,5);
}
typedef struct Font Font;
typedef struct {
    const Font *resolved;
    uint16_t advance,width,height;
    int16_t left,bottom;
    uint8_t flags,pad;
} Glyph;
struct Font {
    int (*metrics)(const Font *,Glyph *,uint32_t,uint32_t);
    const uint8_t *(*bitmap)(const Font *,uint32_t);
    int16_t height,baseline;
    uint32_t flags;
    void *data;
    const Font *fallback;
    void *user;
};
_Static_assert(sizeof(Font)==28 && sizeof(Glyph)==16,"OEM font ABI");
/* Place each ASCII run by its actual OEM glyph extents and a common cap
 * baseline. The advance of '1', for example, includes unequal side bearings.
 * The reference cap '0' is shared by every label in the row, including '-'. */
static void group_caption(void *ctx,Area a,const char *str,int color) {
    const uint32_t handle=TEXT_24;
    const Font *face=(const Font *)handle;
    Glyph glyph;
    if (!face->metrics(face,&glyph,'0',0)) return;
    int baseline=a.y1+(a.y2-a.y1+1-glyph.height)/2+glyph.height+glyph.bottom;
    int left=0x7fff,end=0,pen=0;
    for (const char *p=str;*p;p++) {
        if (!face->metrics(face,&glyph,(unsigned char)*p,(unsigned char)p[1])) return;
        int start=pen+glyph.left;
        if (start<left) left=start;
        if (start+glyph.width>end) end=start+glyph.width;
        pen+=glyph.advance;
    }
    int width=end-left;
    int x=a.x1+(a.x2-a.x1+1-width)/2;
    a.x1=x-left;
    /* Retain advance padding so the native label does not reflow the last glyph. */
    a.x2=a.x1+pen;
    a.y1=baseline-(face->height-face->baseline);
    raw_label(ctx,a,str,color,handle,1);
}
static void number(char *dst,unsigned value,int percent) {
    if (value>=100) *dst++='1';
    if (value>=10) *dst++='0'+value/10%10;
    *dst++='0'+value%10;
    if (percent) *dst++='%';
    *dst=0;
}
static void home(void *ctx) {
    uint32_t mask=all_groups();
    for (int i=0;i<=BACK_KEY;i++) {
        Area a=bounds(i);
        if (i<=ALL) {
            int available=i==ALL || (mask & bit(i));
            int selected=available && switch_state(i==ALL?mask:bit(i))==ON;
            if (i==S->focus || selected) {
                int width=selected && i==S->focus?3:1;
                rect(ctx,a,selected?YELLOW:WHITE,8);
                rect(ctx,inset(a,width),SHADE,8-width);
            } else rect(ctx,a,SHADE,8);
            if (available && i!=ALL) rect(ctx,(Area){a.x2-8,a.y1+5,a.x2-4,a.y1+9},selected?YELLOW:WHITE,2);
            group_caption(ctx,a,i==ALL?"ALL":LINK_GROUP_NAMES[i],!available?GRAY:selected?YELLOW:WHITE);
            continue;
        }
        tile(ctx,a,i);
        unsigned color=WHITE;
        if (i==INTER_KEY) color=!local_capable()?GRAY:(INTER?YELLOW:WHITE);
        model_footer_label(ctx,i,english()?NATIVE_FONT_24:NATIVE_FONT_FOOTER_ZH,color);
    }
}
static void slider_row(void *ctx,int id) {
    Area a=bounds(id), cell=inset(a,1);
    tile(ctx,cell,id);
    uint32_t mask=targets(id);
    int val=strength(mask);
    if (S->focus==id && (S->editing || (S->dragged && S->pointer==id))) val=S->preview;
    int color=!mask?GRAY:(switch_state(mask)==ON?YELLOW:WHITE);
    int l=a.x1+TRACK_L,r=a.x1+TRACK_R,y=(a.y1+a.y2)/2;
    Area text=a;
    text.y1+=LINE_TOP;
    text.x1=a.x1+name_origin[id];
    text.x2=l-1;
    raw_label(ctx,text,LINK_GROUP_NAMES[id],color,TEXT_17,1);
    rect(ctx,(Area){l,y-1,r,y+1},TRACK,1);
    if (val) {
        int p=l+(r-l)*(val-10)/90;
        rect(ctx,(Area){l,y-1,p,y+1},color,1);
        /* Keep the full thumb inside its track at either limit. */
        int thumb=clamp(p,l+2,r-2);
        rect(ctx,(Area){thumb-2,y-4,thumb+2,y+4},color,2);
    }
    char buf[6];
    unsigned value=id==0?(val+9)/10:val;
    if (val) number(buf,value,id!=0);
    unsigned ending=!val?11:id?10:value%10;
    text.x1=r+1;
    text.x2=a.x1+VALUE_RIGHT+value_trailing[ending];
    raw_label(ctx,text,val?buf:"-",color,TEXT_17,3);
}
static void levels(void *ctx) {
    Area back=bounds(BACK_KEY), page=bounds(PAGE_KEY);
    back.x2--; page.x1++; /* Keep the visual seam inside two contiguous hit areas. */
    tile(ctx,back,BACK_KEY);
    label(ctx,back,"\xee\x9a\xbe",WHITE,R32(0x0805ad20));
    tile(ctx,page,PAGE_KEY);
    label(ctx,page,S->half?"\xee\x9a\x95":"\xee\x9a\x94",WHITE,PAGE_ICON);
    for (int id=0;id<17;id++) if (visible(id)) slider_row(ctx,id);
}
/* Same 30 ms cadence and three veil opacities as the donor power page. */
void advance_transition(uint32_t now) {
    unsigned elapsed=now-S->transition_start;
    unsigned frame=elapsed>=90?0:1+elapsed/30;
    if (S->transition_frame!=frame) {
        S->transition_frame=frame;
        invalidate();
    }
}
void draw_model(void *ctx) {
    Area screen={0,0,319,171};
    rect(ctx,screen,0,0);
    if (S->page==HOME) home(ctx);
    else levels(ctx);
    static const uint8_t opacity[]={0,106,60,29};
    if (S->transition_frame) rect_opacity(ctx,screen,0,0,opacity[S->transition_frame]);
}
int draw_post(uint32_t obj,unsigned event,void *ctx) {
    int result=FN(0x080a4538,int (*)(uint32_t,unsigned,void *))(obj,event,ctx);
    if (result==1 && ctx && S->active && obj==ROOT && R8(0x20000be3)==11) draw_model(ctx);
    return result;
}
