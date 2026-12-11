group_add = 0x8036a6d;
resize = 0x803e465;
align_obj = 0x803a283;
child = 0x803b575;
button = 0x8045819;
label = 0x8045a6d;
listen = 0x803a0ad;
text = 0x8039591;
refresh = 0x8047845;
feedback = 0x8051a51;
bg = 0x803e757;
delete_obj = 0x803abad;
clear_flag = 0x803aa73;
remove_key = 0x8036d41;
group_new = 0x8036aed;
list_remove = 0x8021aff;
release = 0x8039cf9;
allocate = 0x8039b51;
bind = 0x80386e7;
container = 0x8045a21;
opacity = 0x803e76f;
local_refresh = 0x8029989;
drawer_continue = 0x801d2f3;
focus = 0x8036b61;
dev = 0x8037ee9;
add_flag = 0x803a14b;
border_color = 0x803e779;
border_width = 0x803e79b;
lamp_set = 0x80819a9;
lamp_get = 0x80819ad;
restore = 0x80819bd;
lamp_event = 0x80819c9;
select_target = 0x80819c1;
brightness = 0x80819c5;
selection = 0x80819d9;
memory_level = 0x80819dd;
plain_label = 0x803881d;
page_surface = 0x808629d;
set_font = 0x803e8cd;
add_state = 0x803a1bf;
clear_state = 0x803aaed;
editing = 0x8036e29;
navigate = 0x801d15d;
zero = 0x8039fd5;
remove_style = 0x803dcd1;
key_fallback = 0x80bcbbd;
key_done = 0x80129a9;
SECTIONS {
.key 0x801294c : { *(.lamp.key_hook) }
.entry 0x8082568 : { *(.entry) }
.bank0 0x808258c : { lamp.c.o(.text.radio_open_tile) lamp.c.o(.text.paint) tracks.S.o(.text.tracks) lamp.c.o(.text.solo_begin) lamp.c.o(.text.cleanup) lamp.c.o(.text.rollout_lamp_back) lamp.c.o(.text.switch_state) lamp.c.o(.text.adjust) lamp.c.o(.text.page_caption) lamp.c.o(.rodata.str1.1) lamp.c.o(.text.leave) tracks.S.o(.text.page_room) lamp.c.o(.text.solo_end) lamp.c.o(.text.sender) lamp.c.o(.rodata.names) lamp.c.o(.text.level) lamp.c.o(.text.box) lamp.c.o(.text.state) lamp.c.o(.text.back_to_parent) lamp.c.o(.text.visible) rollout_lamp.S.o(.text.lamp_back_key) lamp.c.o(.text.choose) lamp.c.o(.text.clicked) }
.bank1 0x808536c : { lamp.c.o(.text.input) lamp.c.o(.text.swipe) lamp.c.o(.text.register_lamp) }
.bank2 0x80a1d28 : { pane.S.o(.text.pane) lamp.c.o(.text.capture) }
/DISCARD/ : { *(.ARM.exidx* .comment* .ARM.attributes*) } }