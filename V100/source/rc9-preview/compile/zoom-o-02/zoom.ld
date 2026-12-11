child = 0x803aa09;
group = 0x80360fd;
focused = 0x8036115;
focus = 0x8035ff5;
editing = 0x80362bd;
invalidate = 0x803c1a5;
set_zoom = 0x80bcda1;
get_zoom = 0x80bcda5;
original_event_body = 0x80354d5;
open_page_body = 0x8082301;
menu_key_continue = 0x8011cbd;
menu_key_done = 0x8011d15;
navigate = 0x801c3bd;
SECTIONS {
.menu_key_hook 0x8011cb8 : { *(.rollout.menu_key_hook) }
.gr_drawer_hook 0x801b51c : { *(.rollout.gr_drawer_hook) }
.dispatch 0x80354cc : { *(.rc9.zoom_dispatch_hook) }
.zoom6 0x807e69c : { routes.S.o(.text.zoom_encoder) rollout_zoom.c.o(.text.switch_zoom) }
.zoom7 0x807e770 : { rollout_zoom.c.o(.text.drawer_swipe) rollout_zoom.S.o(.text.open_page_gate) }
.zoom8 0x807f224 : { routes.S.o(.text.zoom_fill) }
.open_page_hook 0x80822fc : { *(.rollout.open_page_hook) }
.zoom5 0x8082678 : { routes.S.o(.text.zoom_touch) routes.S.o(.text.zoom_stop) rollout_zoom.c.o(.text.rollout_gr_drawer) rollout_zoom.c.o(.text.drawer) rollout_zoom.c.o(.text.zoom_list_row) rollout_zoom.S.o(.text.menu_key_zoom) }
.zoom0 0x808380c : { rollout_zoom.c.o(.text.zoom_dispatch) routes.S.o(.text.reading) rollout_zoom.c.o(.text.zoom_leave) }
.zoom1 0x808416c : { routes.S.o(.text.zoom_paint) rollout_zoom.c.o(.text.zoom_row_index) }
.zoom3 0x80bcfa4 : { routes.S.o(.text.zoom_glyphs) }
.zoom4 0x80bff0c : { routes.S.o(.text.zoom_change) rollout_zoom.c.o(.text.rollout_back) routes.S.o(.text.zoom_press) rollout_zoom.S.o(.text.original_event) }
/DISCARD/ : { *(.rc9.* .text.* .ARM.exidx* .comment* .ARM.attributes*) } }