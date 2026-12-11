child = 0x803b505;
group = 0x8036bf9;
focused = 0x8036c11;
focus = 0x8036af1;
editing = 0x8036db9;
invalidate = 0x803cca1;
set_zoom = 0x80bcda1;
get_zoom = 0x80bcda5;
original_event_body = 0x8035fd1;
open_page_body = 0x8083045;
menu_key_continue = 0x8012bc1;
menu_key_done = 0x8012c19;
navigate = 0x801d009;
SECTIONS {
.menu_key_hook 0x8012bbc : { *(.rollout.menu_key_hook) }
.gr_drawer_hook 0x801c168 : { *(.rollout.gr_drawer_hook) }
.dispatch 0x8035fc8 : { *(.rc9.zoom_dispatch_hook) }
.zoom4 0x807e6c4 : { rollout_zoom.c.o(.text.rollout_gr_drawer) rollout_zoom.S.o(.text.open_page_gate) }
.zoom7 0x807f3e0 : { routes.S.o(.text.zoom_change) rollout_zoom.c.o(.text.switch_zoom) routes.S.o(.text.zoom_fill) }
.zoom8 0x807f4b4 : { rollout_zoom.c.o(.text.drawer_swipe) }
.zoom9 0x807ff74 : { routes.S.o(.text.zoom_stop) }
.open_page_hook 0x8083040 : { *(.rollout.open_page_hook) }
.zoom6 0x80833bc : { routes.S.o(.text.zoom_touch) rollout_zoom.c.o(.text.rollout_back) routes.S.o(.text.zoom_press) rollout_zoom.S.o(.text.menu_key_zoom) }
.zoom0 0x8084550 : { rollout_zoom.c.o(.text.zoom_dispatch) routes.S.o(.text.reading) rollout_zoom.c.o(.text.zoom_leave) }
.zoom5 0x8084a94 : { rollout_zoom.c.o(.text.drawer) rollout_zoom.S.o(.text.original_event) }
.zoom1 0x8084eb0 : { routes.S.o(.text.zoom_paint) rollout_zoom.c.o(.text.zoom_list_row) }
.zoom2 0x80bcb68 : { routes.S.o(.text.zoom_encoder) rollout_zoom.c.o(.text.zoom_row_index) }
.zoom3 0x80bcfa4 : { routes.S.o(.text.zoom_glyphs) }
/DISCARD/ : { *(.rc9.* .text.* .ARM.exidx* .comment* .ARM.attributes*) } }