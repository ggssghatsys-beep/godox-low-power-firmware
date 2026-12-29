"""Keep the V3 implementation intact on disk and add the fourth release hooks."""
from v3.patch import patch as v3
def patch(c,work,v):
 s=v3(c)
 h=(v/'bridge_impl.h').read_text(encoding='utf-8-sig')
 def rep(a,b):
    nonlocal h
    assert h.count(a)==1,(a,h.count(a))
    h=h.replace(a,b)
 rep('#define P R2','''#define P R2
extern void qsui_open(void),qsui_draw(void*),qsui_touch(int,int,int),qsui_encoder(int,int);
extern unsigned qs_busy(void);
extern void qs_leave(void),qs_service(void);
#define EDGE4 MEM8(0x1000f928)
#define QSDOT MEM8(0x1000f929)
extern unsigned qs_session(void),lamps_live(void);
extern void qs_resume(unsigned ch,unsigned id,unsigned bits);
#define RECOVERY MEM8(0x1000f92a)
static int quick_record(unsigned bits){
    uint8_t rec[40];
    copy_bytes(rec,P->saved,40);
    rec[0]=ttl_get();rec[24]=bits?0x71:0;rec[25]=MEM8(0x20000829);
    rec[26]=MEM8(0x2000082b);rec[27]=MEM8(0x200000bc);
    rec[28]=bits;rec[29]=bits>>8;rec[39]=PRESET_VALID_MAGIC;
    if(storage_commit(8,rec,0))return 0;
    copy_bytes(P->saved,rec,40);return 1;
}
static void quick_activate(void){
    if(P->saved[24]==0x71){modal_close();return;}
    qsui_open();
    unsigned live=lamps_live()>>1;
    if(P->page==4 && live && !quick_record(live))modal_close();
}
void fourth_service(void){
    if(P->saved[24]==0x71 && !qs_session() && !RECOVERY && P->saved[27]==MEM8(0x200000bc)){
        qs_resume(P->saved[25],P->saved[26],P->saved[28]|P->saved[29]<<8);
    }
    unsigned was=qs_session();
    qs_service();
    if(was && !qs_session() && P->saved[24]==0x71){
        RECOVERY=1;
        if(quick_record(0))RECOVERY=0;
    }
    if(P->page==4){
        unsigned busy=qs_busy();
        if(QSDOT!=busy){QSDOT=busy;modal_refresh();}
    }
}''')
 rep('    zero_bytes((uint8_t*)0x1000fa00,0x200);','    zero_bytes((uint8_t*)0x1000f900,0x300);')
 rep('    if(page==DUPLEX)ttl3_open();','    if(page==4)quick_activate();\n    if(page==DUPLEX)ttl3_open();')
 rep('    if(p==LAMPS){','    if(p==4)qs_leave();\n    if(p==LAMPS){')
 rep('    if(P->page && (P->scene!=','    if(P->page==4 && (!r2_master()||!MEM8(0x200000c9))){qs_leave();P->page=0;}\n    if(P->page && (P->scene!=')
 rep('    else lamp3_draw(ctx);','    else if(P->page==4)qsui_draw(ctx);\n    else lamp3_draw(ctx);')
 rep('    else lamp3_encoder(d,down);','    else if(P->page==4)qsui_encoder(d,down);\n    else lamp3_encoder(d,down);')
 rep('    else lamp3_touch(x,y,down);','    else if(P->page==4)qsui_touch(x,y,down);\n    else lamp3_touch(x,y,down);')
 rep('        if(R3_BOOK && master()){','''        if(EDGE4){
            int dx=x-P->x,dy=magnitude(y-P->y);
            if(!down || dy>dx+8 || dx< -7)EDGE4=0;
            else if(dx>=30 && dx>dy+6){
                EDGE4=0;
                if(r2_master()){r2_open(4);R3_HELD=1;}
            }
            return 1;
        }
        if(down && !STATE->pressed && STATE->page==POWER &&
           x>=0 && x<=12 && y>=29 && !MEM8(0x20000db0) && !MEM8(0x20000be2)
           && !MEM8(0x20000b88) && r2_master() && MEM8(0x200000c9)==1){
            EDGE4=1;P->x=x;P->y=y;return 1;
        }
        if(R3_BOOK && master()){''')
 from pathlib import Path
 rep(h[h.index('int preset_clear(void){'):h.index('void modal_refresh(void){')],Path(__file__).with_name('clear.h').read_text(encoding='utf-8-sig'))
 a=s.index('static void preset_do_clear_groups(')
 b=s.index('static void preset_do_save(',a)
 assert s[a:b].count('preset_sync_radio(base);')==1
 s=s[:a]+s[a:b].replace('preset_sync_radio(base);','base[PRESET_OFF_RADIO_PEND]=0;')+s[b:]
 (work/'bridge_impl.h').write_text(h,encoding='utf8')
 return s
