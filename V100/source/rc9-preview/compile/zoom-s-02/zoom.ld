child = 0x803b575;
group = 0x8036c69;
focused = 0x8036c81;
focus = 0x8036b61;
editing = 0x8036e29;
invalidate = 0x803cd11;
set_zoom = 0x80bcda1;
get_zoom = 0x80bcda5;
original_event_body = 0x8036041;
open_page_body = 0x8082fd5;
menu_key_continue = 0x8012951;
menu_key_done = 0x80129a9;
navigate = 0x801d15d;
SECTIONS {
.menu_key_hook 0x801294c : { *(.rollout.menu_key_hook) }
.gr_drawer_hook 0x801c2bc : { *(.rollout.gr_drawer_hook) }
.dispatch 0x8036038 : { *(.rc9.zoom_dispatch_hook) }
.zoom6 0x807f370 : { routes.S.o(.text.zoom_change) rollout_zoom.c.o(.text.switch_zoom) routes.S.o(.text.zoom_fill) }
.zoom7 0x807f444 : { routes.S.o(.text.zoom_encoder) rollout_zoom.c.o(.text.rollout_gr_drawer) rollout_zoom.S.o(.text.open_page_gate) }
.zoom8 0x807ff04 : { routes.S.o(.text.zoom_stop) }
.open_page_hook 0x8082fd0 : { *(.rollout.open_page_hook) }
.zoom5 0x808334c : { routes.S.o(.text.zoom_touch) }
.zoom0 0x80844e0 : { rollout_zoom.c.o(.text.zoom_dispatch) rollout_zoom.c.o(.text.drawer_swipe) rollout_zoom.c.o(.text.zoom_leave) }
.zoom1 0x8084e40 : { routes.S.o(.text.zoom_paint) rollout_zoom.c.o(.text.zoom_row_index) }
.zoom2 0x80bcaf8 : { rollout_zoom.c.o(.text.rollout_back) routes.S.o(.text.zoom_press) rollout_zoom.c.o(.text.drawer) rollout_zoom.c.o(.text.zoom_list_row) rollout_zoom.S.o(.text.menu_key_zoom) rollout_zoom.S.o(.text.original_event) }
.zoom3 0x80bcfa4 : { routes.S.o(.text.zoom_glyphs) }
.zoom4 0x80bff58 : { routes.S.o(.text.reading) }
/DISCARD/ : { *(.rc9.* .text.* .ARM.exidx* .comment* .ARM.attributes*) } }