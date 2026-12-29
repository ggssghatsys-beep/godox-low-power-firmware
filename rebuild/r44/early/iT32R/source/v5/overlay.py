"""Use the reference drag recognizer for both side edges."""
from v4.overlay import patch as previous

def patch(c,work,v):
 s=previous(c,work,v)
 bridge=work/'bridge_impl.h'
 h=bridge.read_text(encoding='utf8')
 h=h[:h.index('        if(EDGE4){')]+h[h.index('        if(R3_BOOK && master()){'):]
 h=h.replace('#define EDGE4 MEM8(0x1000f928)\n','')
 h=h.replace('void *grid=PTR(0x20000c88);','void *grid=*(void**)((uint8_t*)card+4);')
 bridge.write_text(h,encoding='utf8')
 def rep(a,b):
    nonlocal s
    assert s.count(a)==1,a
    s=s.replace(a,b)
 rep('SWIPE_ZOOM, SWIPE_POWER, OPEN_LINK','SWIPE_ZOOM, SWIPE_POWER, OPEN_LINK, OPEN_QUICK')
 rep('    tick_swipe_anim(down);','''    tick_swipe_anim(down);
    /* Move only the inner grid. LVGL still owns the outer pull and snap. */
    if(down && !STATE->pressed && y>=0 && y<30 && MEM8(0x20000be7)<=2 &&
       !MEM8(0x20000db0) && !MEM8(0x20000b88) && STATE->page<=ZOOM){
        void *card=PTR(0x2000196c);
        if(lv_obj_is_valid(card)){
            void *grid=*(void **)((uint8_t*)card+4);
            if(master())r3_refresh_preset();
            if(lv_obj_is_valid(grid))NATIVE(void (*)(void*,int,int),0x0804f7cc)(grid,162,0);
        }
    }''')
 rep('                if (x >= ZOOM_RIGHT_EDGE ||','''                if ((unsigned)x<ZOOM_LEFT_EDGE && MEM8(0x200000c9)==1 &&
                    MEM8(0x20000828)==3 && !MEM8(0x20000be2) && !MEM8(0x20000b88))
                    STATE->lock=OPEN_QUICK;
                else if (x >= ZOOM_RIGHT_EDGE ||''')
 rep('} else if (STATE->lock == OPEN_ZOOM ||','} else if (STATE->lock == OPEN_QUICK || STATE->lock == OPEN_ZOOM ||')
 rep('        int is_zoom = STATE->lock == OPEN_ZOOM;','''        int quick=STATE->lock==OPEN_QUICK;
        int is_zoom = quick || STATE->lock == OPEN_ZOOM;''')
 rep('        int can_turn_page = is_zoom && STATE->start_x >= ZOOM_RIGHT_EDGE;', '''        if(quick)dx=-dx;
        int can_turn_page = quick || (is_zoom && STATE->start_x >= ZOOM_RIGHT_EDGE);''')
 rep('                    swipe_page(ZOOM);','''                    if(quick){
                        if(!MEM8(0x20000b88) && !MEM8(0x20000be2))r2_open(4);
                    }else swipe_page(ZOOM);''')
 rep('    if(down && !STATE->pressed && !R2->page)r3_unmark();','''    extern void fec_watch(void);
    if(down && !STATE->pressed && !R2->page){fec_watch();r3_unmark();}''')
 rep('        if (MEM8(0x20000afc + native_idx) != 1 ||','''        if (!MEM8(0x20000afc+native_idx)){
            bar=PTR(0x20001a94+28*native_idx);
            if(!claimed){
                int l,r,span;
                slider_track_bounds(bar,&l,&r,&span);
                if(press_x<l || press_x>=r)return 0;
                proc[0x41]|=128;
                *(void**)(proc+0x34)=target_row;
                STATE->drag_flags=DRAG_ACTIVE|DRAG_NATIVE;
                STATE->drag_x=press_x;
                STATE->drag_carry=0;
            }
            int dx=act_x-STATE->drag_x;
            if(!dx)return 1;
            unsigned now=lv_tick_get();
            int fast=magnitude(dx)*2>=(uint16_t)(now-STATE->drag_tick);
            int carry=STATE->drag_carry;
            if((dx^carry)<0)carry=0;
            int total=carry+dx*(fast?2:1);
            STATE->drag_tick=now;
            STATE->drag_x=act_x;
            int current=fec_raw_to_idx(MEM8(0x20000b28+native_idx));
            int next=bound(current+total/16,0,18);
            STATE->drag_carry=(next==0 && total<0)||(next==18 && total>0)?0:total%16;
            if(next!=current){
                MEM8(0x20000b28+native_idx)=fec_idx_to_raw(next);
                MEM8(0x20000e1c+native_idx)=next;
                MEM8(0x20000aec)=native_idx;
                restore_native_row_power(native_idx);
                NATIVE(void (*)(void),0x0802a180)();
                set_bar_color(bar,0xfce1);
            }
            return 1;
        }
        if (MEM8(0x20000afc + native_idx) != 1 ||''')
 return s
