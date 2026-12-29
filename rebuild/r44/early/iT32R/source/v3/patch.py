"""Integrate the release pages without the interim Test2 panels."""
from v2.patch import patch as v2
def patch(c):
 s=v2(c)
 def edit(a,b):
    nonlocal s
    assert s.count(a)==1,(a,s.count(a))
    s=s.replace(a,b)
 def block(a,b,x):
    nonlocal s
    i=s.index(a); j=s.index(b,i)
    s=s[:i]+x+s[j:]
 edit('#include "r2.h"','#include "bridge.h"')
 edit('button(ctx,(Area){164,1,245,27},"More",0);','')
 block('    Area more=', '    int dx = x - STATE->start_x;', '')
 block('        if(master() && MEM8(0x20000828)==3 && MEM8(0x20000db0) && !R2->page)', '    } else if (action == ACT_CANCEL)', '        preset_do_save(base, slot, rec);\n')
 edit('if(lv_tick_get()-R2->started>=500)r2_open(1);else change_page(POWER);','change_page(POWER);')
 edit('R2->started=lv_tick_get(); ','')
 edit('#include "panel.h"','#include "bridge_impl.h"')
 block('void scene3_construct_hook(void) {','static void nav_back(', '#include "carousel.h"\n')
 edit('if (MEM8(0x20000a23) != 1) return;\n    void *item = lv_obj_get_child', 'if (r3_card_title(ctx) || MEM8(0x20000a23)!=1) return;\n    void *item = lv_obj_get_child')
 edit('void configure_native_link_card(void) {\n','void configure_native_link_card(void) {\n    r3_refresh_preset();\n')
 edit('void *card = PTR(0x20001898 + 0x34);','void *card = PTR(0x20001898 + 0xd4);')
 edit('if(r2_encoder(driver,data))return;','if(chord_read(driver,data)||r2_encoder(driver,data))return;')
 # Preserve the 48-byte journal. A Lamp preset is a pair: extension first,
 # then commit using the original main record. Orphan extensions are ignored.
 edit('if(word0==R2_PREF){','if((word0&~7U)==R3_LAMP)continue;\n        if(word0==R2_PREF){')
 edit('        copy_bytes(dst, entry + 4U, PRESET_REC_SIZE);','''        if(is_v2 && entry[41]==0x39){
            if(!idx || !(entry[40]&4)) continue;
            const uint8_t *ext=entry-JOURNAL_ENTRY_SIZE;
            if(*(const uint32_t*)ext!=(R3_LAMP|slot) || ext[43]!=PRESET_VALID_MAGIC ||
                fnv1a_44(ext)!=*(const uint32_t*)(ext+44))continue;
            copy_bytes(R3_SLOT(slot),ext+4,24);
        }
        copy_bytes(dst, entry + 4U, PRESET_REC_SIZE);''')
 edit('if (slot > PRESET_SLOTS || (slot==8 && !rec))','if (slot > 16 || (slot>=8 && !rec))')
 edit('buf[0] = slot==8 ?', 'buf[0] = slot>8 ? R3_LAMP|(slot-9) : slot==8 ?')
 edit('if(slot==8)return 0;', 'if(slot>=8)return 0;')
 edit('static int journal_rewrite_after_erase(void) {','''static int r3_append(unsigned slot,const uint8_t *rec,int v2,const uint8_t *lamp){
    if(slot>=8 || !rec || !v2 || rec[37]!=0x39)return journal_append(slot,rec,v2);
    if(MEM8(PRESET_BASE_ADDR+PRESET_OFF_CURSOR)>JOURNAL_CAP-2)return 2;
    uint8_t ext[40];
    zero_bytes(ext,40);copy_bytes(ext,lamp,24);ext[39]=PRESET_VALID_MAGIC;
    if(journal_append(9+slot,ext,0))return 1;
    if(journal_append(slot,rec,v2))return 1;
    copy_bytes(R3_SLOT(slot),ext,24);
    return 0;
}
static int journal_rewrite_after_erase(void) {''')
 edit('journal_append(slot, src, (v2_mask >> slot) & 1U)', 'r3_append(slot,src,(v2_mask>>slot)&1U,R3_SLOT(slot))')
 edit('if (rec && slot<8) {', 'if (rec && slot<8 && rec[37]!=0x39) {')
 s=s.replace('journal_append(slot, rec, is_v2)','r3_append(slot,rec,is_v2,R3_STAGE)')
 edit('buf[36U] = (uint8_t)fields;', 'buf[36U] = (uint8_t)fields;\n    if(fields&4){buf[37]=0x39;r3_snapshot();}')
 edit('|| rec[37U] || rec[38U]', '|| (rec[37U] && rec[37U]!=0x39) || rec[38U]')
 edit('if (fields & 4U) r2_apply(lamps);','if(fields&4)r3_recall(slot,lamps,rec[37]);')
 edit('if (lv_obj_is_valid(target_row)) set_bar_color(target_row, 0x2945);','if(lv_obj_is_valid(target_row))set_bar_color(target_row,0xfce1);')
 edit('                set_bar_color(bar, 0x2945);','                r3_mark(bar);')
 edit('if (rec) NATIVE(void (*)(void *, int, int), 0x0809e4e8)(rec, 1, 0);','if(rec){ MARK_EXT=rec; NATIVE(void (*)(void *, int, int), 0x0809e4e8)(rec,4,1); NATIVE(void (*)(void *, int, int), 0x0809e4e8)(rec,1,0); }')
 edit('    if(r2_touch(x,y,down))','    if(down && !STATE->pressed && !R2->page)r3_unmark();\n    if(r2_touch(x,y,down))')
 edit('static int step_bounds(Area *a) {\n    if (!master()) return 0;',"""static int step_bounds(Area *a) {
    if(!master()){
        unsigned scene=MEM8(0x20000be7),rf=MEM8(0x20000828);
        if(MEM8(0x20000db0)||MEM8(0x20000be1)||MEM8(0x20000be2)||
           !((scene==0 && rf==0)||(scene==2 && rf==4)))return 0;
        if(a)*a=(Area){132,2,180,26};
        return 1;
    }""")
 edit('if (link_bounds(&a) && x >= a.x1 && x <= a.x2 && y >= a.y1 && y <= a.y2) {\n                STATE->lock = OPEN_STEP;',"""if(step_bounds(&a) && in_area(a,x,y)){
                STATE->lock=OPEN_STEP;invalidate(active_screen());
            }else if(link_bounds(&a) && in_area(a,x,y)){
                STATE->lock = OPEN_STEP;""")
 edit('lv_obj_clear_state(card, 4);\n    }\n    configure_native_link_card();','lv_obj_clear_state(card, 4);\n        if(lv_obj_is_valid(grid))NATIVE(void (*)(void*,int,int),0x0804f7cc)(grid,162,0);\n    }\n    configure_native_link_card();')
 block('    lv_obj_clear_state(card, 0x80U);\n    lv_obj_clear_state(lbl, 0x80U);','    int english = MEM8(0x20001570',"""    if(master()){
        lv_obj_clear_state(card,128);lv_obj_clear_state(lbl,128);lv_obj_add_flag(card,2);
    }else{
        lv_obj_clear_state(card,0x26);lv_obj_add_state(card,128);lv_obj_add_state(lbl,128);lv_obj_clear_flag(card,2);
    }
""")
 edit('void *info = PTR(0x2000198c);','void *info=master()?PTR(0x2000198c):R3_STEP;')
 edit('focused == PTR(0x2000198c)', 'focused == (master()?PTR(0x2000198c):R3_STEP)')
 edit('void handle_native_link_card_click(void) {','void handle_native_link_card_click(void) { if(!master())return;')
 return s
