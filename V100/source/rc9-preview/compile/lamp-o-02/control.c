
typedef void *Obj;
typedef struct { Obj target,current; unsigned char code,pad[3]; unsigned id; } Event;
extern Obj sync_button(Obj),page_caption(Obj,Obj,const char *);
extern void sync_size(Obj,int,int),sync_align(Obj,int,int,int),sync_bg(Obj,unsigned,int);
extern Obj sync_event(Obj,void (*)(Event *),unsigned,unsigned);
extern void sync_clear_flag(Obj,unsigned),sync_delete_obj(Obj),input(Event *);
extern unsigned sync_color(unsigned);
Obj control(Obj parent,unsigned id,int x,int y,int w,int h,const char *caption,int enabled) {
    Obj b=sync_button(parent);
    if (!b) return 0;
    sync_size(b,w,h);
    sync_align(b,1,x,y);
    if (!page_caption(b,0,caption)) goto fail;
    if (enabled) {
        if (!sync_event(b,input,4,id)) goto fail;
    } else {
        sync_bg(b,sync_color(0x505050),0);
        sync_clear_flag(b,2);
    }
    return b;
fail:
    sync_delete_obj(b);
    return 0;
}
