/* Keep the stock grid, role objects, event data and producer indices. */
#include <stdint.h>
typedef void Obj;
typedef struct { Obj *target, *current; uint8_t code; } Event;
typedef void (*Handler)(Event *);
typedef struct { Handler fn; void *data; uint32_t filter; } Descriptor;
extern Obj *child(Obj *,int), *label(Obj *,int,int,int,const void *,int,const char *);
extern void size(Obj *,int,int), align(Obj *,int,int,int), focus(Obj *);
extern void hide(Obj *,unsigned), show(Obj *,unsigned), text(Obj *,const char *);
extern void set_font(Obj *,const void *,unsigned), bg(Obj *,unsigned,unsigned);
extern void color(Obj *,unsigned,unsigned), add_state(Obj *,unsigned), clear_state(Obj *,unsigned);
extern unsigned style(Obj *,unsigned,unsigned);
extern void install_picker(void), native_role(unsigned), native_tile_event(Event *);
extern void *listen(Obj *,Handler,unsigned,void *);
extern volatile uint8_t drawer_ui[], role, control, language, tx_lock, rx_lock;
extern volatile uint32_t live_shoot;
extern const char font, cjk_font, english_font, bulb_font;
enum { SHOE, TX, RX, MENU, RADIO, SHOOT, PRESET, ZOOM, LAMP, STEP, PICKER, SYNC };
enum { HIDDEN=1, CLICKABLE=2, IGNORE_LAYOUT=1<<17, DISABLED=128, CENTER=9 };
static Obj *grid(void) {return *(Obj *volatile *)(drawer_ui+0x8c);}
static unsigned scene(void) {return role==3 ? TX : role==4 ? RX : SHOE;}
static void shoot_color(Event *e) {
    Obj *key=e->current;
    int enabled=role==3 && (control&3)!=2;
    int on=enabled && live_shoot==0x41534f4e;
    bg(key,on?0xffe0:0x2945,0);
    color(child(key,0),on?0:enabled?0xffff:0x632c,0);
}
static void refresh(Obj *g) {
    unsigned current=scene();
    for (unsigned i=0;i<12;i++) {
        Obj *t=child(g,i);
        if(i<=RX) {
            if(i==current) show(t,HIDDEN); else hide(t,HIDDEN);
            continue;
        }
        if(i==ZOOM) continue;
        int enabled=i==MENU || i==STEP || (i==RADIO ? current!=SHOE : current==TX && (control&3)!=2);
        if(enabled) { clear_state(t,DISABLED); hide(t,CLICKABLE); }
        else { add_state(t,DISABLED); show(t,CLICKABLE); }
        bg(t,0x1082,DISABLED);
        Obj *glyph=child(t,(i==MENU || i==RADIO || i==LAMP) ? 1:0);
        if(glyph) color(glyph,enabled?0xffff:0x632c,0);
    }
    Event shoot={.current=child(g,SHOOT)};
    shoot_color(&shoot);

}
static void cycle(Event *e) {
    if(e->code!=4) {native_tile_event(e); return;}
    if(e->target!=e->current || drawer_ui[2] || drawer_ui[7]!=5) return;
    unsigned next=(scene()+1)%3;
    if((next==TX && tx_lock) || (next==RX && rx_lock)) return;
    native_role(next==TX?3:next==RX?4:0);
    drawer_ui[6]=next; /* scene used by stock drawer return gesture */
    Obj *g=grid();
    refresh(g);
    focus(child(g,next));
}
static void radio_event(Event *e) {
    if(e->code==4 && scene()==SHOE) return;
    native_tile_event(e);
}
static Descriptor *role_listener(Obj *t) {
    uint8_t *spec=((uint8_t **)t)[2];
    if(!spec) return 0;
    Descriptor *events=*(Descriptor **)(spec+12);
    for (unsigned i=0;i<(spec[26]&63);i++) if(events[i].fn==native_tile_event) return events+i;
    return 0;
}
void install_select_light(void) {
    install_picker(); /* original Step registration, then Select */
    Obj *g=grid();
    if(!g || !child(g,SYNC) || child(g,12)) return;
    Descriptor *roles[3];
    for(unsigned i=0;i<12;i++) {
        Obj *t=child(g,i);
        if(!t || !child(t,0)) return;
        if(i<3 && !(roles[i]=role_listener(t))) return;
    }
    Descriptor *radio=role_listener(child(g,RADIO));
    if (!radio) return;
    radio->fn=radio_event;
    for(unsigned i=0;i<3;i++) roles[i]->fn=cycle;
    static const uint8_t cells[]={2,2,2,0,1,6,5,0,7,3,8,4};
    static const char *const titles[][2]={{"群拍","Shoot"},{"预设","Preset"},{0,0},{0,0},{"步长","Step"},{"选灯","Select"},{"联调","Sync"}};
    for(unsigned i=0;i<12;i++) {
        Obj *t=child(g,i), *cap=child(t,0);
        if(i==ZOOM) {hide(t,HIDDEN);continue;}
        unsigned col=cells[i]%3,row=cells[i]/3;
        bg(t,0x2945,0);
        hide(t,IGNORE_LAYOUT);
        size(t,col==1?142:143,104);
        align(t,1,(col==0?-1:col==1?152:304),-6+114*(int)row);
        if(i<=RADIO || i==LAMP) {
            Obj *icon=i==LAMP?label(t,CENTER,0,0,&bulb_font,65535,"\ue691"):child(t,1);
            if(icon) {hide(cap,HIDDEN);align(icon,CENTER,0,0);}
        } else {
            if(i==SHOOT) {hide(child(t,1),HIDDEN);listen(t,shoot_color,4,0);}
            text(cap,titles[i-SHOOT][language!=0]);
            set_font(cap,language?&english_font:&cjk_font,0);
            align(cap,CENTER,0,0);
        }
    }
    refresh(g);
    focus(child(g,scene()));
}
