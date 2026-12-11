gr_bar_style = 0x803c8c9;
group = 0x8036b19;
focused = 0x8036b31;
cf5_pixels = 0x80847b1;
SECTIONS {
.rc9.gr_bar_hook 0x8026c02 : { *(.rc9.gr_bar_hook) }
.overlay 0x80844d8 : { *(.text.gr_bar_highlight .text.cf5_decode_run) }
.rc9.cf5_run 0x80847a6 : { *(.rc9.cf5_run) }
/DISCARD/ : { *(.rc9.* .text.* .ARM.exidx* .comment* .ARM.attributes*) } }