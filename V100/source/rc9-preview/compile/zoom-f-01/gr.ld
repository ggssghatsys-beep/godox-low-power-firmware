gr_bar_style = 0x803c9a5;
group = 0x8036bf9;
focused = 0x8036c11;
cf5_pixels = 0x808479d;
SECTIONS {
.rc9.gr_bar_hook 0x8026d5a : { *(.rc9.gr_bar_hook) }
.overlay 0x80844c4 : { *(.text.gr_bar_highlight .text.cf5_decode_run) }
.rc9.cf5_run 0x8084792 : { *(.rc9.cf5_run) }
/DISCARD/ : { *(.rc9.* .text.* .ARM.exidx* .comment* .ARM.attributes*) } }