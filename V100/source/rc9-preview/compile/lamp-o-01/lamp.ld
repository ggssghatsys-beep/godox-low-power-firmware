group_add = 0x8035f01;
resize = 0x803d8f9;
align_obj = 0x8039717;
child = 0x803aa09;
button = 0x8044c59;
label = 0x8044ead;
listen = 0x8039541;
text = 0x8038a25;
refresh = 0x8046c79;
feedback = 0x8050d5d;
bg = 0x803dbeb;
delete_obj = 0x803a041;
clear_flag = 0x8039f07;
remove_key = 0x80361d5;
group_new = 0x8035f81;
list_remove = 0x8020f67;
release = 0x803918d;
allocate = 0x8038fe5;
bind = 0x8037b7b;
container = 0x8044e61;
opacity = 0x803dc03;
local_refresh = 0x8028de1;
drawer_continue = 0x801c553;
focus = 0x8035ff5;
dev = 0x803737d;
add_flag = 0x80395df;
border_color = 0x803dc0d;
border_width = 0x803dc2f;
lamp_set = 0x8080cd5;
lamp_get = 0x8080cd9;
restore = 0x8080ce9;
lamp_event = 0x8080cf5;
select_target = 0x8080ced;
brightness = 0x8080cf1;
selection = 0x8080d05;
memory_level = 0x8080d09;
plain_label = 0x8037cb1;
page_surface = 0x80855c9;
set_font = 0x803dd61;
add_state = 0x8039653;
clear_state = 0x8039f81;
editing = 0x80362bd;
navigate = 0x801c3bd;
zero = 0x8039469;
remove_style = 0x803d165;
key_fallback = 0x8082835;
key_done = 0x8011d15;
SECTIONS {
.key 0x8011cb8 : { *(.lamp.key_hook) }
.entry 0x8081894 : { *(.entry) }
.bank0 0x8084698 : { lamp.c.o(.text.input) lamp.c.o(.text.capture) lamp.c.o(.text.solo_end) }
.bank1 0x80bbe20 : { lamp.c.o(.text.radio_open_tile) pane.S.o(.text.pane) lamp.c.o(.text.paint) tracks.S.o(.text.tracks) lamp.c.o(.text.solo_begin) lamp.c.o(.text.swipe) lamp.c.o(.text.cleanup) lamp.c.o(.text.rollout_lamp_back) lamp.c.o(.text.switch_state) lamp.c.o(.text.adjust) lamp.c.o(.text.page_caption) lamp.c.o(.rodata.str1.1) lamp.c.o(.text.register_lamp) lamp.c.o(.text.leave) tracks.S.o(.text.page_room) lamp.c.o(.text.sender) lamp.c.o(.rodata.names) lamp.c.o(.text.level) lamp.c.o(.text.box) lamp.c.o(.text.state) lamp.c.o(.text.back_to_parent) lamp.c.o(.text.visible) rollout_lamp.S.o(.text.lamp_back_key) lamp.c.o(.text.choose) lamp.c.o(.text.clicked) }
/DISCARD/ : { *(.ARM.exidx* .comment* .ARM.attributes*) } }