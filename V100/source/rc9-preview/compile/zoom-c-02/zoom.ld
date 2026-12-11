child = 0x803b429;
group = 0x8036b19;
focused = 0x8036b31;
focus = 0x8036a11;
editing = 0x8036cd9;
invalidate = 0x803cbc5;
set_zoom = 0x80bcda1;
get_zoom = 0x80bcda5;
original_event_body = 0x8035ef1;
open_page_body = 0x8083059;
menu_key_continue = 0x8011ddd;
menu_key_done = 0x8011e35;
navigate = 0x801ce9d;
SECTIONS {
.menu_key_hook 0x8011dd8 : { *(.rollout.menu_key_hook) }
.gr_drawer_hook 0x801bffc : { *(.rollout.gr_drawer_hook) }
.dispatch 0x8035ee8 : { *(.rc9.zoom_dispatch_hook) }
.zoom7 0x807f3f4 : { rollout_zoom.c.o(.text.switch_zoom) rollout_zoom.c.o(.text.rollout_back) rollout_zoom.c.o(.text.drawer) rollout_zoom.S.o(.text.open_page_gate) }
.zoom8 0x807f4c8 : { routes.S.o(.text.reading) rollout_zoom.S.o(.text.menu_key_zoom) }
.zoom9 0x807ff7c : { rollout_zoom.c.o(.text.rollout_gr_drawer) }
.open_page_hook 0x8083054 : { *(.rollout.open_page_hook) }
.zoom0 0x8084564 : { rollout_zoom.c.o(.text.zoom_dispatch) rollout_zoom.c.o(.text.drawer_swipe) rollout_zoom.c.o(.text.zoom_leave) }
.zoom1 0x8084ec4 : { routes.S.o(.text.zoom_paint) routes.S.o(.text.zoom_fill) }
.zoom2 0x80852a4 : { routes.S.o(.text.zoom_touch) rollout_zoom.c.o(.text.zoom_list_row) }
.zoom3 0x80bcb7c : { routes.S.o(.text.zoom_encoder) }
.zoom4 0x80bcfa0 : { routes.S.o(.text.zoom_glyphs) }
.zoom5 0x80bff04 : { routes.S.o(.text.zoom_press) routes.S.o(.text.zoom_change) rollout_zoom.c.o(.text.zoom_row_index) routes.S.o(.text.zoom_stop) rollout_zoom.S.o(.text.original_event) }
/DISCARD/ : { *(.rc9.* .text.* .ARM.exidx* .comment* .ARM.attributes*) } }