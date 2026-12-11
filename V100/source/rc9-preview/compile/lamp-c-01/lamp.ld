group_add = 0x803691d;
resize = 0x803e319;
align_obj = 0x803a137;
child = 0x803b429;
button = 0x804561d;
label = 0x8045871;
listen = 0x8039f61;
text = 0x8039445;
refresh = 0x804766d;
feedback = 0x805188d;
bg = 0x803e60b;
delete_obj = 0x803aa61;
clear_flag = 0x803a927;
remove_key = 0x8036bf1;
group_new = 0x803699d;
list_remove = 0x80218e3;
release = 0x8039bad;
allocate = 0x8039a05;
bind = 0x803859b;
container = 0x8045825;
opacity = 0x803e623;
local_refresh = 0x80297b1;
drawer_continue = 0x801d033;
focus = 0x8036a11;
dev = 0x8037d9d;
add_flag = 0x8039fff;
border_color = 0x803e62d;
border_width = 0x803e64f;
lamp_set = 0x8081a2d;
lamp_get = 0x8081a31;
restore = 0x8081a41;
lamp_event = 0x8081a4d;
select_target = 0x8081a45;
brightness = 0x8081a49;
selection = 0x8081a5d;
memory_level = 0x8081a61;
plain_label = 0x80386d1;
page_surface = 0x80862c9;
set_font = 0x803e781;
add_state = 0x803a073;
clear_state = 0x803a9a1;
editing = 0x8036cd9;
navigate = 0x801ce9d;
zero = 0x8039e89;
remove_style = 0x803db85;
key_fallback = 0x807f565;
key_done = 0x8011e35;
SECTIONS {
.key 0x8011dd8 : { *(.lamp.key_hook) }
.entry 0x80825ec : { *(.entry) }
.bank0 0x8082610 : { lamp.c.o(.text.radio_open_tile) lamp.c.o(.text.paint) lamp.c.o(.text.solo_begin) lamp.c.o(.text.capture) lamp.c.o(.text.swipe) lamp.c.o(.text.rollout_lamp_back) lamp.c.o(.text.switch_state) lamp.c.o(.text.page_caption) lamp.c.o(.text.register_lamp) lamp.c.o(.rodata.str1.1) lamp.c.o(.text.leave) lamp.c.o(.text.adjust) lamp.c.o(.text.sender) lamp.c.o(.rodata.names) lamp.c.o(.text.box) lamp.c.o(.text.solo_end) lamp.c.o(.text.back_to_parent) lamp.c.o(.text.visible) lamp.c.o(.text.level) rollout_lamp.S.o(.text.lamp_back_key) lamp.c.o(.text.choose) lamp.c.o(.text.clicked) lamp.c.o(.text.state) }
.bank2 0x80833d0 : { pane.S.o(.text.pane) tracks.S.o(.text.tracks) tracks.S.o(.text.page_room) }
.bank1 0x80853f0 : { lamp.c.o(.text.input) lamp.c.o(.text.cleanup) }
/DISCARD/ : { *(.ARM.exidx* .comment* .ARM.attributes*) } }