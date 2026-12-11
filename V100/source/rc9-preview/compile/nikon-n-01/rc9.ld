child = 0x803ac55;
group = 0x8036349;
focused = 0x8036361;
editing = 0x8036509;
focus = 0x8036241;
tile_caption = 0x807e8ed;
static_text = 0x8038d4b;
invalidate = 0x803c3f1;
eligible_gr = 0x807f4d5;
set_zoom = 0x80bcda1;
get_zoom = 0x80bcda5;
original_event = 0x809e1ff;
link_drawer = 0x80bc4f7;
lamp_motion = 0x8081d3b;
step_parent = 0x809df25;
step_stay = 0x809def7;
step_return = 0x809df2b;
preset_close = 0x807f445;
preset_park = 0x807f0cf;
__aeabi_memclr4 = 0x80396b5;
navigate = 0x801c295;
key_continue = 0x8011d69;
key_done = 0x8011dc1;
picker_back_continue = 0x808589f;
restore_continue = 0x807eae9;
gesture_state = 0x807f44d;
step_state = 0x807efc9;
lamp_pane = 0x80848e9;
lamp_leave = 0x8084c4b;
send_event = 0x8035719;
gr_slide = 0x807e7c5;
gr_preset = 0x807e803;
gr_pass = 0x807e735;
link_slide = 0x80bc933;
link_pass = 0x80bc43d;
picker_slide = 0x8084473;
picker_pass = 0x8084485;
lamp_slide = 0x8081e1b;
lamp_pass = 0x8081e31;
gr_bar_style = 0x803c0f5;
lamp_card_done = 0x8081c0b;
cf5_pixels = 0x8083ca9;
SECTIONS {
.rc9.key_hook 0x8011d64 : { *(.rc9.key_hook) }
.rc9.drawer_ready 0x801c274 : { *(.rc9.drawer_ready) }
.rc9.gr_bar_hook 0x8026426 : { *(.rc9.gr_bar_hook) }
.rc9.zoom_dispatch_hook 0x8035718 : { *(.rc9.zoom_dispatch_hook) }
.rc9.caption_init 0x804bdde : { *(.rc9.caption_init) }
.bank5 0x8059c50 : { routes.S.o(.text.zoom_press) }
.rc9.link_button 0x807da22 : { *(.rc9.link_button) }
.rc9.step_swipe_body 0x807dbd0 : { *(.rc9.step_swipe_body) }
.rc9.gr_edge 0x807e7c0 : { *(.rc9.gr_edge) }
.rc9.gr_direction 0x807e7c8 : { *(.rc9.gr_direction) }
.rc9.preset_action 0x807e7cc : { *(.rc9.preset_action) }
.rc9.preset_positive 0x807e804 : { *(.rc9.preset_positive) }
.rc9.caption_static 0x807e93e : { *(.rc9.caption_static) }
.bank6 0x807e968 : { zoom.c.o(.text.switch_zoom) }
.rc9.gr_capture 0x807e9be : { *(.rc9.gr_capture) }
.bank17 0x807e9c2 : { routes.S.o(.text.zoom_fill) routes.S.o(.text.park_picker) }
.rc9.restore_kind 0x807ea00 : { *(.rc9.restore_kind) }
.rc9.gr_owner 0x807ea40 : { *(.rc9.gr_owner) }
.rc9.restore_hook 0x807eae4 : { *(.rc9.restore_hook) }
.rc9.preset_hook 0x807f0ca : { *(.rc9.preset_hook) }
.rc9.stop_release_body 0x807f1c0 : { *(.rc9.stop_release_body) }
.bank11 0x807f480 : { routes.S.o(.text.link_edge_gate) }
.rc9.lamp_card 0x8081bde : { *(.rc9.lamp_card) }
.rc9.lamp_initial 0x8081c28 : { *(.rc9.lamp_initial) }
.rc9.lamp_peak_hook 0x8081cd4 : { *(.rc9.lamp_peak_hook) }
.rc9.lamp_sensitivity 0x8081d8e : { *(.rc9.lamp_sensitivity) }
.rc9.lamp_edge 0x8081e14 : { *(.rc9.lamp_edge) }
.rc9.lamp_direction 0x8081e1a : { *(.rc9.lamp_direction) }
.rc9.lamp_back 0x8081e48 : { *(.rc9.lamp_back) }
.rc9.lamp_distance 0x8081fd2 : { *(.rc9.lamp_distance) }
.rc9.lamp_ratio 0x8081fda : { *(.rc9.lamp_ratio) }
.bank0 0x8082604 : { routes.S.o(.text.zoom_touch) routes.S.o(.text.restore_router) }
.bank1 0x8082770 : { back.c.o(.text.drawer_back) }
.bank2 0x80828c8 : { routes.S.o(.text.reading) zoom.c.o(.text.zoom_enter) routes.S.o(.text.zoom_change) routes.S.o(.text.gr_bar_highlight) zoom.c.o(.text.zoom_row_index) }
.rc9.zoom_entry 0x8082a3c : { *(.rc9.zoom_entry) }
.bank13 0x8082a40 : { zoom.c.o(.text.zoom_dispatch) back.c.o(.text.restore_extra) routes.S.o(.text.preset_route) }
.rc9.legacy_link_only 0x8082b78 : { *(.rc9.legacy_link_only) }
.bank8 0x8082bc0 : { routes.S.o(.text.lamp_peak) }
.bank9 0x8082c00 : { zoom.c.o(.text.drawer_touch) zoom.c.o(.text.zoom_leave) }
.bank10 0x8082cc4 : { routes.S.o(.text.zoom_encoder) routes.S.o(.text.step_park) }
.bank19 0x80839d0 : { routes.S.o(.text.hardware_back) routes.S.o(.text.cf5_decode_run) routes.S.o(.text.picker_edge_gate) routes.S.o(.text.zoom_stop) routes.S.o(.text.lamp_edge_gate) routes.S.o(.text.gr_edge_gate) zoom.c.o(.text.zoom_list_row) routes.S.o(.text.key_parent) back.c.o(.text.click) }
.rc9.cf5_run 0x8083c9e : { *(.rc9.cf5_run) }
.rc9.picker_edge 0x808446c : { *(.rc9.picker_edge) }
.rc9.picker_direction 0x80844b8 : { *(.rc9.picker_direction) }
.rc9.lamp_park 0x8084c72 : { *(.rc9.lamp_park) }
.rc9.picker_back 0x808589a : { *(.rc9.picker_back) }
.rc9.step_hook 0x809df16 : { *(.rc9.step_hook) }
.bank16 0x809e1e0 : { back.c.o(.text.listener) }
.rc9.picker_park 0x80a17f0 : { *(.rc9.picker_park) }
.rc9.link_edge 0x80bc92c : { *(.rc9.link_edge) }
.rc9.link_direction 0x80bc932 : { *(.rc9.link_direction) }
.bank3 0x80bca00 : { routes.S.o(.text.zoom_paint) routes.S.o(.text.zoom_glyphs) routes.S.o(.text.park_lamp) }
.bank4 0x80bcb80 : { back.c.o(.text.after_transition) }
.bank15 0x80bcc18 : { routes.S.o(.text.picker_clear) }
.bank7 0x80bcd80 : { back.c.o(.text.park_home) }
.rc9.guard_direction 0x80bcfe8 : { *(.rc9.guard_direction) }
/DISCARD/ : { *(.ARM.exidx*) *(.comment*) *(.ARM.attributes*) } }