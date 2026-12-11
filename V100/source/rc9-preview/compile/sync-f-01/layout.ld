event = 0x803a03d;
obj = 0x803ab25;
size = 0x803e3f5;
label = 0x80387ad;
font = 0x803e85d;
align = 0x803a213;
text = 0x8039521;
child = 0x803b505;
group_add = 0x80369fd;
color = 0x80311b5;
bg = 0x803e6e7;
button = 0x80302bd;
delete_obj = 0x803ab3d;
clear_flag = 0x803aa03;
add_flag = 0x803a0db;
dev = 0x8037e79;
direction = 0x8037e85;
nav = 0x801d009;
allocate = 0x80420ab;
pool_init = 0x8041fbf;
previous = 0x80bfb5d;
focus = 0x8036af1;
release = 0x804200b;
room = 0x807fcd9;
valid = 0x8080011;
close_panel = 0x807ff0d;
gesture_state = 0x807ff41;
rc2_finish = 0x8080033;
page_caption = 0x8082cd5;
page_surface = 0x808630d;
group_codes = 0x8082e0c;
ink = 0x803e845;
back_font = 0x8079bc8;
back_symbol = 0x8049994;
cap = 0x807f6f9;
border_color = 0x803e709;
border_width = 0x803e72b;
rollout_lamp_back = 0x8082bed;
SECTIONS {
.p0 0x805a2a4 : { sync.o(.text.sync_page) sync.o(.text.input) font.o(.rodata.n_mask_22) font.o(.rodata.n_mask_2) }
.p1 0x80790a8 : { font.o(.rodata.n_body_unicode) sync.o(.text.back) }
.p2 0x807c664 : { font.o(.rodata.n_body_metrics) font.o(.rodata.n_mask_32) }
.p3 0x807ca94 : { sync.o(.text.select_mask) sync.o(.text.combined_back) }
.p4 0x807e030 : { session.o(.text.link_session_action) sync.o(.text.frame) font.o(.rodata.n_quick_meta) session.o(.rodata.fec_table) }
.p5 0x807faf8 : { session.o(.text.target) sync.o(.text.OUTLINED_FUNCTION_1) }
.p6 0x80805bc : { sync.o(.text.key) sync.o(.text.OUTLINED_FUNCTION_0) }
.p7 0x8083854 : { sync.o(.rodata.str1.1) font.o(.rodata.n_mask_14) font.o(.rodata.n_mask_0) session.o(.text.fec_raw) font.o(.rodata.n_mask_26) font.o(.rodata.n_mask_25) font.o(.rodata.n_mask_23) font.o(.rodata.n_mask_17) font.o(.rodata.n_mask_16) font.o(.rodata.n_mask_43) font.o(.rodata.n_mask_44) font.o(.rodata.n_mask_38) font.o(.rodata.n_mask_15) font.o(.rodata.n_mask_10) font.o(.rodata.n_mask_42) }
.p8 0x809d3f4 : { session.o(.text.group_slot) sync.o(.text.resume_link_or_drawer) }
.p9 0x809e6c8 : { sync.o(.text.activate) }
.p10 0x809eba4 : { sync.o(.text.direction_of_touch) sync.o(.text.scope_frame) font.o(.rodata.n_quick_M) session.o(.text.fec_base) }
.p11 0x809f4d0 : { sync.o(.text.value_text) sync.o(.text.next) font.o(.rodata.n_mask_27) sync.o(.text.mark) font.o(.rodata.n_mask_21) font.o(.rodata.n_mask_24) font.o(.rodata.n_mask_7) }
.p12 0x80b9528 : { sync.o(.rodata.large_font) font.o(.rodata.n_mask_9) font.o(.rodata.n_mask_8) font.o(.rodata.n_mask_5) font.o(.rodata.n_mask_3) font.o(.rodata.n_mask_20) font.o(.rodata.n_mask_19) font.o(.rodata.n_mask_18) font.o(.rodata.n_mask_11) font.o(.rodata.n_mask_33) font.o(.rodata.n_mask_30) font.o(.rodata.n_mask_6) font.o(.rodata.n_mask_12) font.o(.rodata.n_mask_13) font.o(.rodata.n_mask_1) sync.o(.rodata.value_text.positions) font.o(.rodata.n_mask_37) font.o(.rodata.n_mask_40) font.o(.rodata.n_mask_36) font.o(.rodata.n_mask_31) font.o(.rodata.n_mask_29) font.o(.rodata.n_mask_28) font.o(.rodata.n_mask_41) font.o(.rodata.n_mask_4) font.o(.rodata.n_mask_39) session.o(.text.OUTLINED_FUNCTION_0) font.o(.rodata.n_mask_35) font.o(.rodata.n_mask_34) sync.o(.text.OUTLINED_FUNCTION_2) }
.p13 0x80bb98c : { font.o(.rodata.n_body_head) font.o(.rodata.n_quick_A) }
/DISCARD/ : { *(.ARM.exidx* .comment* .ARM.attributes*) } }