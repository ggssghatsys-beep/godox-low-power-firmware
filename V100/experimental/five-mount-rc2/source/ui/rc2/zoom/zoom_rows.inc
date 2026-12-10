/* Include after close_page in the gesture-patched groups/ui/menu.c. */
#include "zoom_native.h"
enum { ROW_TOP=54, ROW_H=100, TRACK_X=135, TRACK_W=205, VISIBLE=3 };
enum { IDLE, PRESSED, SCROLLING, SLIDING, RETURNING, CONSUMED };
typedef struct {
    Obj *letter, *stripe, *signs, *readout, *track, *fill;
} ZoomRow;
typedef struct {
    Page page;
    ZoomRow rows[VISIBLE];
    unsigned first, start_first;
} ZoomPage;
static int bounded(int v, int maximum) { return v<0 ? 0 : v>maximum ? maximum : v; }
static unsigned choice(unsigned row) {
    unsigned v=v100_group_zoom_get(row-1);
    return v<10 ? v : 0;
}
static void visible(Obj *o, int on) { if(on) show(o,1); else hide(o,1); }
static void refresh_rows(ZoomPage *z) {
    static const uint16_t colors[]={0x8410,0xf923,0xff00,0x4ea6,0x457f,0xbb7f,0xfd05};
    for(unsigned n=0;n<VISIBLE;n++) {
        ZoomRow *r=&z->rows[n]; unsigned row=z->first+n;
        char name[]={"MABCDEF0123456789"[row],0};
        unsigned v=row ? choice(row) : 0;
        text(r->letter,name); text(r->readout,row ? mm[v] : "--");
        bg(r->stripe,row<7 ? colors[row] : 0xbdf7,0);
        visible(r->signs,row); visible(r->track,row); visible(r->fill,row);
        size(r->fill,4+(TRACK_W-4)*v/9,5);
    }
}
static void zoom_back(Event *e) { if(!ui_busy) close_page(e->user_data); }
static void choose_row(ZoomPage *z,unsigned row,int v) {
    if(row && v100_group_zoom_set(row-1,bounded(v,9))>=0) refresh_rows(z);
}
static void zoom_touch(Event *e) {
    ZoomPage *z=e->user_data; Page *p=&z->page;
    if(e->current!=e->target || !e->input) return;
    if(ui_busy || !eligible() || e->code==3) {p->pressed=IDLE; return;}
    int x=e->input[4],y=e->input[5];
    if(e->code==1) {
        p->pressed=PRESSED; p->x=x; p->y=y; z->start_first=z->first; return;
    }
    if(!p->pressed || (e->code!=2 && e->code!=8)) return;
    int dx=x-p->x, dy=y-p->y, ax=dx<0?-dx:dx, ay=dy<0?-dy:dy;
    int idx=p->y<ROW_TOP ? -1 : (p->y-ROW_TOP)/ROW_H;
    int in_row=idx>=0 && idx<VISIBLE;
    unsigned row=in_row ? z->start_first+idx : 0;
    int in_track=row && p->x>=TRACK_X && p->x<TRACK_X+TRACK_W;
    if(p->pressed==PRESSED && (ax>=12 || ay>=12)) {
        if(ay>=ax && in_row) p->pressed=SCROLLING;
        else if(in_track && ax>ay) p->pressed=SLIDING;
        else if(ax>=2*ay && dx>48 && (!in_row || p->x<72)) p->pressed=RETURNING;
        else if(dx<=0 || ay>ax) p->pressed=CONSUMED;
    }
    if(p->pressed==SCROLLING) {
        int steps=(ay+ROW_H/2)/ROW_H;
        unsigned first=bounded((int)z->start_first+(dy<0?steps:-steps),17-VISIBLE);
        if(z->first!=first) {z->first=first;refresh_rows(z);}
    } else if(p->pressed==SLIDING || (e->code==8 && p->pressed==PRESSED && in_track && (p->y-ROW_TOP)%ROW_H>=60)) {
        int v=(bounded(x-TRACK_X,TRACK_W-1)*9+(TRACK_W-1)/2)/(TRACK_W-1);
        if(choice(row)!=(unsigned)v || e->code==8) choose_row(z,row,v);
    } else if(e->code==8 && p->pressed==PRESSED && row && ax<12 && ay<12) {
        if(p->x>=72 && p->x<TRACK_X) choose_row(z,row,(int)choice(row)-1);
        if(p->x>=TRACK_X+TRACK_W && p->x<478) choose_row(z,row,(int)choice(row)+1);
    }
    if(e->code==8 && p->pressed==RETURNING) {
        close_page(p);
        if (*(volatile uint8_t*)(UI+7)!=1) navigate(1,0);
        return;
    }
    if(e->code==8) p->pressed=IDLE;
}
static Obj *strip(Obj *root,int x,int y,int w,int h,int color) {
    Obj *o=panel(root,1,x,y,w,h);
    if(o) {show(o,0x12); bg(o,color,0); opacity(o,255,0);}
    return o;
}
static int zoom_widgets(ZoomPage *z) {
    Obj *root=z->page.root;
    Obj *back=tile(root,1,402,0,78,52,1);
    if(!back || !label(back,9,0,0,ZOOM_ICON_FONT,65535,ZOOM_BACK) || !listen(back,zoom_back,4,z)) return 0;
    add(group(),back);
    z->page.keys[0]=back;
    z->first=0;
    for(unsigned n=0;n<VISIBLE;n++) {
        int top=ROW_TOP+n*ROW_H;
        ZoomRow *r=&z->rows[n];
        r->letter=label(root,1,24,top+24,&font,65535,"");
        r->stripe=strip(root,24,top+62,22,5,0);
        /* V100 26px font: one label for both signs avoids a widget per row. */
        r->signs=label(root,1,95,top+25,&font,65535,"-                                                   +");
        r->readout=label(root,9,0,top+38-180,&font,65535,"");
        r->track=strip(root,TRACK_X,top+72,TRACK_W,5,0x52aa);
        r->fill=strip(root,TRACK_X,top+72,4,5,0xcef9);
        if(!r->letter || !r->stripe || !r->signs || !r->readout || !r->track || !r->fill) return 0;
    }
    refresh_rows(z);
    return listen(root,zoom_touch,0,z)!=0;
}
