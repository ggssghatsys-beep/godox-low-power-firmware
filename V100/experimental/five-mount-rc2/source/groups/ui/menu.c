/* Native drawer additions. Each page owns one allocation, released by its LVGL
 * DELETE event even if the OEM screen switch destroys the whole object tree. */
#include <stdint.h>
#include "../zoom.h"
typedef void Obj;
typedef struct { Obj *target, *current; uint8_t code,pad[3]; void *data; const int16_t *input; } Event;
typedef void (*Handler)(Event *);
extern Obj *panel(Obj*,int,int,int,int,int), *tile(Obj*,int,int,int,int,int,int), *label(Obj*,int,int,int,const void*,int,const char*), *slider(Obj*), *child(Obj*,int);
extern void *listen(Obj*,Handler,unsigned,void*), *resize_mem(void*,unsigned);
extern void release_mem(void*), erase(Obj*), text(Obj*,const char*), hide(Obj*,unsigned), show(Obj*,unsigned), bg(Obj*,int,int), opacity(Obj*,int,int), size(Obj*,int,int), align(Obj*,int,int,int);
extern Obj *group(void), *focused(Obj*);
extern void add(Obj*,Obj*), focus(Obj*), editing(Obj*,int), range(Obj*,int,int), value(Obj*,int,int), navigate(unsigned,int);
extern int fields(unsigned), save(unsigned,unsigned), apply(unsigned,unsigned), action(unsigned), lamp(unsigned,unsigned), selected(void);
extern const char font;
extern volatile uint8_t role,control,language,ui_busy;
#define STATE ((volatile uint8_t*)0x1000fe90)
#define RESUME (*(volatile uint8_t*)0x1000fe82)
#define EDGE_Y (*(volatile uint8_t*)0x1000fe83)
enum { PRESET, SAVE_FIELDS, APPLY_FIELDS, OVERWRITE, DELETE_SLOT, CLEAR_ACTIVE, ZOOM };
typedef struct { Obj *root,*return_to,*title,*keys[7],*rail; unsigned hidden; uint8_t mode,mask,g,pressed; int16_t x,y; } Page;
static int eligible(void) { return role==3 && (control&3)!=2; }
static Obj *parent_of(Obj *o) { return ((Obj**)o)[1]; }
static const char *tr(const char *en,const char *cn) { return language ? en : cn; }
static const char *const mm[]={"AUTO","24mm","28mm","35mm","50mm","70mm","80mm","105mm","135mm","200mm"};
static const char *const en[]={"Back","P-","P+","Go","Save","Del","Clear","Cancel","Power","Zoom","Lamp","OK","Group -","Group +","AUTO","Preset"};
static const char *const cn[]={"Back","P-","P+","Go","Save","Del","Clear","Cancel","功率","变焦","造型灯","OK","组 -","组 +","AUTO","P1-P8"};
static const char *word(unsigned i) { return tr(en[i],cn[i]); }
static void key(Page *p,unsigned n,const char *s) {
    Obj *b=p->keys[n];
    if(!s) { hide(b,1); return; }
    text(child(b,0),s); show(b,1);
}
static void paint(Page *p,const char *status) {
    unsigned mode=p->mode, slot=STATE[0]&7;
    /* Longest title is P8 plus three spaces and 21 UTF-8 bytes of field names. */
    char title[32];
    title[0]='P'; title[1]=(char)('1'+slot); title[2]=0;
    if(mode==ZOOM) {title[0]="ABCDEF0123456789"[p->g];title[1]=0;}
    else if(mode==PRESET && !status) {
        int saved=fields(slot);
        if(saved<0) status="ERR";
        else {
            char *end=title+2;
            for(unsigned bit=0;bit<3;bit++) {
                if(!(saved & (1u<<bit))) continue;
                *end++=' ';
                const char *name=word(8+bit);
                while(*name) *end++=*name++;
            }
            *end=0;
        }
    }
    text(p->title,status ? status : title);
    for(unsigned i=0;i<7;i++) {
        const char *s=0; char marked[32];
        if(mode==PRESET) s=word(i);
        else if(mode==ZOOM) {
            if(i<4) s=word((unsigned[]){0,12,13,14}[i]);
            if(i==4) {unsigned v=v100_group_zoom_get(p->g);s=v<10?mm[v]:"--";value(p->rail,v<10?v:0,0);}
        } else if(!i) s=word(7);
        else if(mode==SAVE_FIELDS || mode==APPLY_FIELDS) {
            if(i<=3 && (mode==SAVE_FIELDS || (fields(STATE[0])&(1u<<(i-1))))) {
                const char *name=word(7+i); unsigned j=2;
                marked[0]=p->mask&(1u<<(i-1))?'+':'-'; marked[1]=' ';
                while ((marked[j++]=*name++)) {} s=marked;
            } else if(i==4 && p->mask) s=word(11);
        } else if(i==4) s=word(11);
        key(p,i,s);
    }
}
static void close_page(Page *p) {
    Obj *screen=parent_of(p->root),*to=p->return_to; unsigned hidden=p->hidden;
    for(unsigned i=0;hidden;i++,hidden>>=1) if(hidden&1) show(child(screen,i),1);
    erase(p->root); focus(to);
}
static void cleanup(Event *e) {release_mem(e->data);}
static void change_mode(Page *p,unsigned mode,const char *s) { p->mode=mode; paint(p,s); focus(p->keys[0]); }
static void input(Event *e) {
    Page *p=e->data; unsigned k=0,mode=p->mode,slot=STATE[0]&7; int rc=0;
    while(k<7 && p->keys[k]!=e->current) k++;
    if(ui_busy)return;
    if(!eligible()) {close_page(p);return;}
    if(mode==ZOOM) {
        if(k==0) {close_page(p);return;}
        if(k==1||k==2) p->g=(p->g+(k==1?15:1))&15;
        if(k==3||k==7) v100_group_zoom_set(p->g,k==3?0:*(int*)((char*)p->rail+0x24));
        if(k==4) {focus(p->rail);editing(group(),1);}
        paint(p,0);return;
    }
    if(!k) {if(mode==PRESET) close_page(p);else change_mode(p,PRESET,0);return;}
    if(mode==PRESET) {
        if(k<=2) { STATE[0]=(slot+(k==1?7:1))&7;action(4);paint(p,0);return; }
        if(k<=4) {
            int avail=fields(slot);
            if(avail<0 || (k==3 && !avail)) {paint(p,avail<0?"ERR":"--");return;}
            p->mask=avail?avail:7;change_mode(p,k==3?APPLY_FIELDS:SAVE_FIELDS,word(k));return;
        }
        change_mode(p,k==5?DELETE_SLOT:CLEAR_ACTIVE,k==5?"Del":"Clear");return;
    }
    if(mode==SAVE_FIELDS||mode==APPLY_FIELDS) {
        int avail=mode==SAVE_FIELDS?7:fields(slot);
        if(k<=3) {if(avail&(1u<<(k-1))) p->mask^=1u<<(k-1);paint(p,word(mode==SAVE_FIELDS?4:3));return;}
        if(k!=4||!p->mask)return;
        if(mode==SAVE_FIELDS && (STATE[4]&(1u<<slot))) {change_mode(p,OVERWRITE,"Overwrite");return;}
    }
    if(k!=4)return;
    if(mode==SAVE_FIELDS||mode==OVERWRITE) rc=save(slot,p->mask);
    else if(mode==APPLY_FIELDS) rc=apply(slot,p->mask);
    else {
        rc=(action(mode==DELETE_SLOT?6:7)&32)?-1:0;
        if(!rc && mode==CLEAR_ACTIVE) for(unsigned g=0;g<16;g++) lamp(g,255);
    }
    change_mode(p,PRESET,rc?"ERR":0);
}
static void page_gesture(Event *e) {
    Page *p=e->data;
    if(ui_busy || e->target!=p->root || !e->input || (p->mode!=ZOOM&&p->mode!=PRESET))return;
    if(e->code!=1 && e->code!=2 && e->code!=3 && e->code!=8)return;
    int x=e->input[4],y=e->input[5];
    if(e->code==1){p->pressed=1;p->x=x;p->y=y;return;}
    if(!p->pressed)return;
    if(e->code!=2){p->pressed=0;return;}
    int dx=x-p->x,dy=y-p->y;
    if(p->mode==ZOOM && dx>48 && dx>2*(dy<0?-dy:dy)) {close_page(p);navigate(1,0);}
    else if(p->mode==PRESET && p->x>=420 && dy< -48 && -dy>2*(dx<0?-dx:dx)) {close_page(p);RESUME=0xa7;navigate(1,0);}
}
static void open_page(Obj *source,int zoom) {
    if(!eligible())return;
    Obj *screen=source;while(parent_of(screen))screen=parent_of(screen);
    Page *p=resize_mem(0,sizeof(*p));if(!p)return;
    p->return_to=focused(group());p->hidden=0;p->pressed=0;p->mode=zoom?ZOOM:PRESET;p->rail=0;
    unsigned g=selected();p->g=g<16?g:0;
    p->root=panel(screen,1,0,0,480,360);
    if(!p->root){release_mem(p);return;}
    if(!listen(p->root,cleanup,33,p)){erase(p->root);release_mem(p);return;}
    bg(p->root,0,0);opacity(p->root,255,0); show(p->root,0x8810);hide(p->root,0x2002);
    p->title=label(p->root,1,16,6,&font,65535,"");if(!p->title)goto failed;
    for(unsigned i=0;i<7;i++) {
        int x=i?12+143*((i-1)%3):330,y=i?92+88*((i-1)/3):4;
        Obj *b=tile(p->root,1,x,y,132,68,1);p->keys[i]=b;
        if(!b||!label(b,9,0,0,&font,65535,"")||!listen(b,input,4,p))goto failed;
        add(group(),b);
    }
    if(zoom){p->rail=slider(p->root);if(!p->rail)goto failed;
        size(p->rail,398,32);align(p->rail,1,24,284);range(p->rail,0,9);add(group(),p->rail);
        if(!listen(p->rail,input,0x1c,p))goto failed;
    }
    if(!listen(p->root,page_gesture,0,p))goto failed;
    for(unsigned i=0;i<32;i++) {Obj *o=child(screen,i);if(!o||o==p->root)break;
        if(!(((unsigned*)o)[7]&1)){p->hidden|=1u<<i;hide(o,1);}}
    change_mode(p,p->mode,0);return;
failed: erase(p->root);
}
static void enter(Event *e) {if(!ui_busy && !(*(uint16_t*)((char*)e->current+0x20)&128))open_page(e->current,(int)e->data);}
void register_tile(Obj *b,Handler old,unsigned filter,unsigned id) {
    (void)old;(void)filter;
    if(id>1){hide(b,1);return;}
    text(child(b,0),word(id?9:15));listen(b,enter,4,(void*)id);
}
void drawer_ready(Obj *last) {
    action(4);
    if(RESUME==0xa7){RESUME=0;open_page(last,0);}
}
static void edge_touch(Event *e) {
    if(ui_busy||!eligible()||!e->input)return;
    if(e->code!=1 && e->code!=2 && e->code!=3 && e->code!=8)return;
    int y=e->input[5];
    if(e->code==1){EDGE_Y=(y>>1)+1;return;}
    if(e->code!=2){if(e->code==3||e->code==8)EDGE_Y=0;return;}
    int dy=y-((EDGE_Y-1)*2),dx=456-e->input[4];
    if(EDGE_Y && dx>44 && dx>2*(dy<0?-dy:dy)) {EDGE_Y=0;open_page(e->current,1);}
}
void edge_install(Obj *list) {
    if(!list)return;
    while(parent_of(list))list=parent_of(list);
    Obj *edge=panel(list,1,456,54,24,282);if(!edge)return;
    opacity(edge,0,0);show(edge,0x810);hide(edge,2|0x2000); /* clickable + press lock */
    listen(edge,edge_touch,0,0);
}
