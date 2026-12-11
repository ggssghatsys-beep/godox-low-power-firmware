event = 0x803a0ad;
obj = 0x803ab95;
size = 0x803e465;
label = 0x803881d;
font = 0x803e8cd;
align = 0x803a283;
text = 0x8039591;
child = 0x803b575;
group_add = 0x8036a6d;
color = 0x8031225;
bg = 0x803e757;
button = 0x803032d;
delete_obj = 0x803abad;
clear_flag = 0x803aa73;
add_flag = 0x803a14b;
dev = 0x8037ee9;
direction = 0x8037ef5;
nav = 0x801d15d;
allocate = 0x804211b;
pool_init = 0x804202f;
previous = 0x80bfb5d;
focus = 0x8036b61;
release = 0x804207b;
room = 0x807fc69;
valid = 0x807ffa1;
close_panel = 0x807fe9d;
gesture_state = 0x807fed1;
rc2_finish = 0x807ffc3;
page_caption = 0x8082c65;
page_surface = 0x808629d;
group_codes = 0x8082d9c;
ink = 0x803e8b5;
back_font = 0x8079b58;
back_symbol = 0x80499c8;
cap = 0x807f689;
border_color = 0x803e779;
border_width = 0x803e79b;
rollout_lamp_back = 0x8082b7d;
SECTIONS {
.p0 0x805a234 : { sync.o(.text.sync_page) sync.o(.text.input) font.o(.rodata.n_mask_22) font.o(.rodata.n_mask_2) }
.p1 0x8079038 : { font.o(.rodata.n_body_unicode) sync.o(.text.back) }
.p2 0x807c5f4 : { font.o(.rodata.n_body_metrics) font.o(.rodata.n_mask_32) }
.p3 0x807ca24 : { sync.o(.text.select_mask) sync.o(.text.combined_back) }
.p4 0x807dfc0 : { session.o(.text.link_session_action) sync.o(.text.frame) font.o(.rodata.n_quick_meta) session.o(.rodata.fec_table) }
.p5 0x807fa88 : { session.o(.text.target) sync.o(.text.OUTLINED_FUNCTION_1) }
.p6 0x808054c : { sync.o(.text.key) sync.o(.text.OUTLINED_FUNCTION_0) }
.p7 0x80837e4 : { sync.o(.rodata.str1.1) font.o(.rodata.n_mask_14) font.o(.rodata.n_mask_0) session.o(.text.fec_raw) font.o(.rodata.n_mask_26) font.o(.rodata.n_mask_25) font.o(.rodata.n_mask_23) font.o(.rodata.n_mask_17) font.o(.rodata.n_mask_16) font.o(.rodata.n_mask_43) font.o(.rodata.n_mask_44) font.o(.rodata.n_mask_38) font.o(.rodata.n_mask_15) font.o(.rodata.n_mask_10) font.o(.rodata.n_mask_42) }
.p8 0x809d384 : { session.o(.text.group_slot) sync.o(.text.resume_link_or_drawer) }
.p9 0x809e658 : { sync.o(.text.activate) }
.p10 0x809eb34 : { sync.o(.text.direction_of_touch) sync.o(.text.scope_frame) font.o(.rodata.n_quick_M) session.o(.text.fec_base) }
.p11 0x809f460 : { sync.o(.text.value_text) sync.o(.text.next) font.o(.rodata.n_mask_27) sync.o(.text.mark) font.o(.rodata.n_mask_21) font.o(.rodata.n_mask_24) font.o(.rodata.n_mask_7) }
.p12 0x80b9108 : { sync.o(.rodata.large_font) font.o(.rodata.n_mask_9) font.o(.rodata.n_mask_8) font.o(.rodata.n_mask_5) font.o(.rodata.n_mask_3) font.o(.rodata.n_mask_20) font.o(.rodata.n_mask_19) font.o(.rodata.n_mask_18) font.o(.rodata.n_mask_11) font.o(.rodata.n_mask_33) font.o(.rodata.n_mask_30) font.o(.rodata.n_mask_6) font.o(.rodata.n_mask_12) font.o(.rodata.n_mask_13) font.o(.rodata.n_mask_1) sync.o(.rodata.value_text.positions) font.o(.rodata.n_mask_37) font.o(.rodata.n_mask_40) font.o(.rodata.n_mask_36) font.o(.rodata.n_mask_31) font.o(.rodata.n_mask_29) font.o(.rodata.n_mask_28) font.o(.rodata.n_mask_41) font.o(.rodata.n_mask_4) font.o(.rodata.n_mask_39) session.o(.text.OUTLINED_FUNCTION_0) font.o(.rodata.n_mask_35) font.o(.rodata.n_mask_34) sync.o(.text.OUTLINED_FUNCTION_2) }
.p13 0x80bb91c : { font.o(.rodata.n_body_head) font.o(.rodata.n_quick_A) }
/DISCARD/ : { *(.ARM.exidx* .comment* .ARM.attributes*) } }