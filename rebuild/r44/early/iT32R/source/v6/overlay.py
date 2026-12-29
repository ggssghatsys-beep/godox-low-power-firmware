from v5.overlay import patch as old
from pathlib import Path
def patch(c,work,v):
 s=old(c,work,v)
 src=Path('upstream/iT32/source/role-cycle/home.c').read_text(encoding='utf8')
 src=src[src.index('#define BYTE'):src.index('void home_touch')]
 src=src[:src.index('extern void')] + src[src.index('enum { IDLE'):]
 for a,b in [('0x1000fa59','0x1000f9e0'),('0x1000fa5a','0x1000f9e2'),('0x1000fa5c','0x1000f9e4'),('0x1000fa5e','0x1000f9e6'),('0x2000196c','0x200019b0'),('0x20001bac','0x20001bf0'),('0x20000c58','0x20000c58'),('0x20000af9','0x20000afb'),('0x20000db4','0x20000db0'),('0x20000bdd','0x20000be1'),('0x20000bde','0x20000be2'),('0x20000b86','0x20000b88'),('0x20000b70','0x20000b72'),('0x20000ab7','0x20000ab9'),('PTR(0x1000fa78)','R2->page'),('!PTR(0x20001854) || scroll_y(PTR(0x20001854))!=172','!PTR(0x20000c88) || ((int16_t*)PTR(0x20000c88))[13]>=0'),('screen_active(0)','active_screen()'),('tick()','lv_tick_get()'),('native_toggle()','NATIVE(void(*)(void),0x08020aa0)()'),('refresh_shoe()','NATIVE(void(*)(void),0x080565c4)()'),('refresh_receiver()','NATIVE(void(*)(void),0x08026038)()')]:
    src=src.replace(a,b)
 src='\n'.join(x for x in src.splitlines() if not x.startswith('#define PTR'))
 return s.replace('void logical_touch(void *data) {',src+'\nvoid logical_touch(void *data) {').replace('    if(r2_touch(x,y,down))','    gesture(x,y,down);\n    if(r2_touch(x,y,down))')
