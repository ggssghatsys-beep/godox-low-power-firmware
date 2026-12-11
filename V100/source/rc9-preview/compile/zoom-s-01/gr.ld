gr_bar_style = 0x803ca15;
group = 0x8036c69;
focused = 0x8036c81;
cf5_pixels = 0x808472d;
SECTIONS {
.rc9.gr_bar_hook 0x8026dda : { *(.rc9.gr_bar_hook) }
.overlay 0x8084454 : { *(.text.gr_bar_highlight .text.cf5_decode_run) }
.rc9.cf5_run 0x8084722 : { *(.rc9.cf5_run) }
/DISCARD/ : { *(.rc9.* .text.* .ARM.exidx* .comment* .ARM.attributes*) } }