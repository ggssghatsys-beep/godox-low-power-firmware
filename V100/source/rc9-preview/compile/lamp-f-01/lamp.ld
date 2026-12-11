group_add = 0x80369fd;
resize = 0x803e3f5;
align_obj = 0x803a213;
child = 0x803b505;
button = 0x804579d;
label = 0x80459f1;
listen = 0x803a03d;
text = 0x8039521;
refresh = 0x80477a5;
feedback = 0x8051aa1;
bg = 0x803e6e7;
delete_obj = 0x803ab3d;
clear_flag = 0x803aa03;
remove_key = 0x8036cd1;
group_new = 0x8036a7d;
list_remove = 0x80219db;
release = 0x8039c89;
allocate = 0x8039ae1;
bind = 0x8038677;
container = 0x80459a5;
opacity = 0x803e6ff;
local_refresh = 0x8029909;
drawer_continue = 0x801d19f;
focus = 0x8036af1;
dev = 0x8037e79;
add_flag = 0x803a0db;
border_color = 0x803e709;
border_width = 0x803e72b;
lamp_set = 0x8081a19;
lamp_get = 0x8081a1d;
restore = 0x8081a2d;
lamp_event = 0x8081a39;
select_target = 0x8081a31;
brightness = 0x8081a35;
selection = 0x8081a49;
memory_level = 0x8081a4d;
plain_label = 0x80387ad;
page_surface = 0x808630d;
set_font = 0x803e85d;
add_state = 0x803a14f;
clear_state = 0x803aa7d;
editing = 0x8036db9;
navigate = 0x801d009;
zero = 0x8039f65;
remove_style = 0x803dc61;
key_fallback = 0x808357d;
key_done = 0x8012c19;
SECTIONS {
.key 0x8012bbc : { *(.lamp.key_hook) }
.entry 0x80825d8 : { *(.entry) }
.bank0 0x80825fc : { lamp.c.o(.text.radio_open_tile) lamp.c.o(.text.paint) tracks.S.o(.text.tracks) lamp.c.o(.text.solo_begin) lamp.c.o(.text.cleanup) lamp.c.o(.text.rollout_lamp_back) lamp.c.o(.text.switch_state) lamp.c.o(.text.adjust) lamp.c.o(.text.page_caption) lamp.c.o(.rodata.str1.1) lamp.c.o(.text.leave) tracks.S.o(.text.page_room) lamp.c.o(.text.solo_end) lamp.c.o(.text.sender) lamp.c.o(.rodata.names) lamp.c.o(.text.level) lamp.c.o(.text.box) lamp.c.o(.text.state) lamp.c.o(.text.back_to_parent) lamp.c.o(.text.visible) rollout_lamp.S.o(.text.lamp_back_key) lamp.c.o(.text.choose) lamp.c.o(.text.clicked) }
.bank1 0x80853dc : { lamp.c.o(.text.input) lamp.c.o(.text.swipe) lamp.c.o(.text.register_lamp) }
.bank2 0x80a1d98 : { pane.S.o(.text.pane) lamp.c.o(.text.capture) }
/DISCARD/ : { *(.ARM.exidx* .comment* .ARM.attributes*) } }