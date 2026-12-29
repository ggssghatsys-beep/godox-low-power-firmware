from v2.preset import patch as presets
def patch(c):
 c=presets(c).replace('section(".reclaim.receiver")' , 'section(".reclaim.rc2")',1)
 def rep(a,b):
    nonlocal c
    assert c.count(a)==1,(a,c.count(a))
    c=c.replace(a,b)
 rep('#include <stddef.h>','#include <stddef.h>\n#include "r2.h"')
 rep('STATE->cap = (loaded','r2_init(); STATE->cap = (loaded')
 rep('if (result != 1 || !ctx) return result;', 'if (result != 1 || !ctx) return result;\n    if (r2_draw(object,ctx)) return result;')
 rep('button(ctx, step_back_bounds()', 'button(ctx,(Area){164,1,245,27},"More",0);\n    button(ctx, step_back_bounds()')
 rep('static void update_step(int x, int y) {','''static void update_step(int x, int y) {
    Area more={164,1,245,27};
    if(in_area(more,STATE->start_x,STATE->start_y)&&in_area(more,x,y)){r2_open(1); return;}''')
 rep('int down = *level != 0;\n    sync_input_page();','int down = *level != 0;\n    if(r2_touch(x,y,down)){*level=0;return;}\n    sync_input_page();')
 rep('void encoder_read(void *driver, void *data) {','void encoder_read(void *driver, void *data) {\n    if(r2_encoder(driver,data))return;')
 rep('uint32_t handle_physical_menu_key(void) {','uint32_t handle_physical_menu_key(void) {\n    if(r2_back())return 1;')
 rep('if (!is_v1 && !is_v2) {','''if(word0==R2_PREF){
            if(entry[43]==PRESET_VALID_MAGIC && fnv1a_44(entry)==*(const uint32_t*)(entry+44))
                copy_bytes(R2->saved,entry+4,40);
            continue;
        }
        if (!is_v1 && !is_v2) {''')
 rep('if (slot >= PRESET_SLOTS) return 1;', 'if (slot > PRESET_SLOTS || (slot==8 && !rec)) return 1;')
 rep('buf[0] = (is_v2 ?', 'buf[0] = slot==8 ? R2_PREF : (is_v2 ?')
 rep('1U);\n    uint8_t *dst = preset_slot_ptr(slot);','1U);\n    if(slot==8)return 0;\n    uint8_t *dst = preset_slot_ptr(slot);')
 rep('    return 0;\n}\n\nstatic void journal_clear_cache_after_factory', '''    if(R2->saved[39]==PRESET_VALID_MAGIC)return journal_append(8,R2->saved,0);
    return 0;
}

static void journal_clear_cache_after_factory''')
 rep('    journal_clear_cache_after_factory();','    journal_clear_cache_after_factory();\n    r2_init();')
 rep('if (rec) {\n        int cached_v2','if (rec && slot<8) {\n        int cached_v2')
 rep('        preset_do_save(base, slot, rec);','''        if(master() && MEM8(0x20000828)==3 && MEM8(0x20000db0) && !R2->page){
            base[PRESET_OFF_CONFIRM]=0; r2_open(5);
        }else preset_do_save(base, slot, rec);''')
 rep('if (*level && !(STATE->flags & ZF_STEP_SET)) STATE->flags |= ZF_STEP_SET;', 'if (*level && !(STATE->flags & ZF_STEP_SET)){ R2->started=lv_tick_get(); STATE->flags |= ZF_STEP_SET; }')
 rep('STATE->flags &= (uint8_t)~ZF_STEP_SET;\n            change_page(POWER);','STATE->flags &= (uint8_t)~ZF_STEP_SET;\n            if(lv_tick_get()-R2->started>=500)r2_open(1);else change_page(POWER);')
 return c+'\n#include "panel.h"\n'
