event = 0x8039541;
obj = 0x803a029;
size = 0x803d8f9;
label = 0x8037cb1;
font = 0x803dd61;
align = 0x8039717;
text = 0x8038a25;
child = 0x803aa09;
group_add = 0x8035f01;
color = 0x80306b9;
bg = 0x803dbeb;
button = 0x802f7c1;
delete_obj = 0x803a041;
clear_flag = 0x8039f07;
add_flag = 0x80395df;
dev = 0x803737d;
direction = 0x8037389;
nav = 0x801c3bd;
allocate = 0x80415af;
pool_init = 0x80414c3;
previous = 0x80bfb5d;
focus = 0x8035ff5;
release = 0x804150f;
room = 0x807ef95;
valid = 0x807f2c1;
close_panel = 0x807f1bd;
gesture_state = 0x807f1f1;
rc2_finish = 0x807f2e3;
page_caption = 0x80bc6f1;
page_surface = 0x80855c9;
group_codes = 0x80bc838;
ink = 0x803dd49;
back_font = 0x8078e84;
back_symbol = 0x8048e20;
cap = 0x807e9b5;
border_color = 0x803dc0d;
border_width = 0x803dc2f;
rollout_lamp_back = 0x80bc609;
SECTIONS {
.p0 0x8059560 : { sync.o(.text.sync_page) sync.o(.text.input) font.o(.rodata.n_mask_22) font.o(.rodata.n_mask_2) }
.p1 0x8078364 : { font.o(.rodata.n_body_unicode) sync.o(.text.back) }
.p2 0x807b920 : { font.o(.rodata.n_body_metrics) font.o(.rodata.n_mask_32) }
.p3 0x807bd50 : { sync.o(.text.select_mask) sync.o(.text.combined_back) }
.p4 0x807d2ec : { session.o(.text.link_session_action) sync.o(.text.frame) font.o(.rodata.n_quick_meta) session.o(.rodata.fec_table) }
.p5 0x807edb4 : { session.o(.text.target) sync.o(.text.OUTLINED_FUNCTION_1) }
.p6 0x807f878 : { sync.o(.text.key) sync.o(.text.OUTLINED_FUNCTION_0) }
.p7 0x8082b00 : { sync.o(.rodata.str1.1) font.o(.rodata.n_mask_14) font.o(.rodata.n_mask_0) session.o(.text.fec_raw) font.o(.rodata.n_mask_26) font.o(.rodata.n_mask_25) font.o(.rodata.n_mask_23) font.o(.rodata.n_mask_17) font.o(.rodata.n_mask_16) font.o(.rodata.n_mask_43) font.o(.rodata.n_mask_44) font.o(.rodata.n_mask_38) font.o(.rodata.n_mask_15) font.o(.rodata.n_mask_10) font.o(.rodata.n_mask_42) }
.p8 0x809c6b0 : { session.o(.text.group_slot) sync.o(.text.resume_link_or_drawer) }
.p9 0x809d984 : { sync.o(.text.activate) }
.p10 0x809de60 : { sync.o(.text.direction_of_touch) sync.o(.text.scope_frame) font.o(.rodata.n_quick_M) session.o(.text.fec_base) }
.p11 0x809e78c : { sync.o(.text.value_text) sync.o(.text.next) font.o(.rodata.n_mask_27) sync.o(.text.mark) font.o(.rodata.n_mask_21) font.o(.rodata.n_mask_24) font.o(.rodata.n_mask_7) }
.p12 0x80b87e4 : { sync.o(.rodata.large_font) font.o(.rodata.n_mask_9) font.o(.rodata.n_mask_8) font.o(.rodata.n_mask_5) font.o(.rodata.n_mask_3) font.o(.rodata.n_mask_20) font.o(.rodata.n_mask_19) font.o(.rodata.n_mask_18) font.o(.rodata.n_mask_11) font.o(.rodata.n_mask_33) font.o(.rodata.n_mask_30) font.o(.rodata.n_mask_6) font.o(.rodata.n_mask_12) font.o(.rodata.n_mask_13) font.o(.rodata.n_mask_1) sync.o(.rodata.value_text.positions) font.o(.rodata.n_mask_37) font.o(.rodata.n_mask_40) font.o(.rodata.n_mask_36) font.o(.rodata.n_mask_31) font.o(.rodata.n_mask_29) font.o(.rodata.n_mask_28) font.o(.rodata.n_mask_41) font.o(.rodata.n_mask_4) font.o(.rodata.n_mask_39) session.o(.text.OUTLINED_FUNCTION_0) font.o(.rodata.n_mask_35) font.o(.rodata.n_mask_34) sync.o(.text.OUTLINED_FUNCTION_2) }
.p13 0x80bac48 : { font.o(.rodata.n_body_head) font.o(.rodata.n_quick_A) }
/DISCARD/ : { *(.ARM.exidx* .comment* .ARM.attributes*) } }