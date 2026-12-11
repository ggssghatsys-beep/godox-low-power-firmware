event = 0x8039f61;
obj = 0x803aa49;
size = 0x803e319;
label = 0x80386d1;
font = 0x803e781;
align = 0x803a137;
text = 0x8039445;
child = 0x803b429;
group_add = 0x803691d;
color = 0x80310d5;
bg = 0x803e60b;
button = 0x80301dd;
delete_obj = 0x803aa61;
clear_flag = 0x803a927;
add_flag = 0x8039fff;
dev = 0x8037d9d;
direction = 0x8037da9;
nav = 0x801ce9d;
allocate = 0x8041fcf;
pool_init = 0x8041ee3;
previous = 0x80bfb19;
focus = 0x8036a11;
release = 0x8041f2f;
room = 0x807fced;
valid = 0x8080019;
close_panel = 0x807ff15;
gesture_state = 0x807ff49;
rc2_finish = 0x808003b;
page_caption = 0x8082c59;
page_surface = 0x80862c9;
group_codes = 0x8082d98;
ink = 0x803e769;
back_font = 0x8079bdc;
back_symbol = 0x80497f8;
cap = 0x807f70d;
border_color = 0x803e62d;
border_width = 0x803e64f;
rollout_lamp_back = 0x8082bb1;
SECTIONS {
.p0 0x805a2b8 : { sync.o(.text.sync_page) sync.o(.text.input) font.o(.rodata.n_mask_22) font.o(.rodata.n_mask_2) }
.p1 0x80790bc : { font.o(.rodata.n_body_unicode) sync.o(.text.back) }
.p2 0x807c678 : { font.o(.rodata.n_body_metrics) font.o(.rodata.n_mask_32) }
.p3 0x807caa8 : { sync.o(.text.combined_back) sync.o(.text.frame) sync.o(.text.OUTLINED_FUNCTION_1) }
.p4 0x807e040 : { session.o(.text.link_session_action) sync.o(.text.key) }
.p5 0x807fb0c : { session.o(.text.target) sync.o(.text.OUTLINED_FUNCTION_0) }
.p6 0x80805d0 : { sync.o(.text.select_mask) font.o(.rodata.n_quick_meta) }
.p7 0x8083858 : { font.o(.rodata.n_mask_14) font.o(.rodata.n_mask_0) sync.o(.text.resume_link_or_drawer) session.o(.text.fec_raw) font.o(.rodata.n_mask_26) font.o(.rodata.n_mask_25) font.o(.rodata.n_mask_23) font.o(.rodata.n_mask_17) font.o(.rodata.n_mask_16) font.o(.rodata.n_mask_43) font.o(.rodata.n_mask_44) font.o(.rodata.n_mask_38) font.o(.rodata.n_mask_15) font.o(.rodata.n_mask_10) sync.o(.rodata.large_font) }
.p8 0x809d408 : { session.o(.text.group_slot) font.o(.rodata.n_mask_24) }
.p9 0x809e6c8 : { sync.o(.text.activate) }
.p10 0x809ebb8 : { sync.o(.text.direction_of_touch) sync.o(.text.scope_frame) font.o(.rodata.n_quick_M) session.o(.text.fec_base) }
.p11 0x809f4e4 : { sync.o(.text.value_text) sync.o(.text.next) font.o(.rodata.n_mask_27) sync.o(.text.mark) font.o(.rodata.n_mask_21) sync.o(.rodata.str1.1) font.o(.rodata.n_mask_7) }
.p12 0x80b953c : { font.o(.rodata.n_mask_9) font.o(.rodata.n_mask_8) font.o(.rodata.n_mask_5) font.o(.rodata.n_mask_3) font.o(.rodata.n_mask_20) font.o(.rodata.n_mask_19) font.o(.rodata.n_mask_18) font.o(.rodata.n_mask_11) font.o(.rodata.n_mask_33) font.o(.rodata.n_mask_30) font.o(.rodata.n_mask_6) font.o(.rodata.n_mask_12) font.o(.rodata.n_mask_13) font.o(.rodata.n_mask_1) sync.o(.rodata.value_text.positions) font.o(.rodata.n_mask_37) font.o(.rodata.n_mask_42) font.o(.rodata.n_mask_40) font.o(.rodata.n_mask_36) font.o(.rodata.n_mask_31) font.o(.rodata.n_mask_29) font.o(.rodata.n_mask_28) session.o(.rodata.fec_table) font.o(.rodata.n_mask_41) font.o(.rodata.n_mask_4) font.o(.rodata.n_mask_39) session.o(.text.OUTLINED_FUNCTION_0) font.o(.rodata.n_mask_35) font.o(.rodata.n_mask_34) sync.o(.text.OUTLINED_FUNCTION_2) }
.p13 0x80bb9a0 : { font.o(.rodata.n_body_head) font.o(.rodata.n_quick_A) }
/DISCARD/ : { *(.ARM.exidx* .comment* .ARM.attributes*) } }