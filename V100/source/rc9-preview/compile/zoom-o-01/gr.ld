gr_bar_style = 0x803bea9;
group = 0x80360fd;
focused = 0x8036115;
cf5_pixels = 0x8083a59;
SECTIONS {
.rc9.gr_bar_hook 0x8026232 : { *(.rc9.gr_bar_hook) }
.overlay 0x8083780 : { *(.text.gr_bar_highlight .text.cf5_decode_run) }
.rc9.cf5_run 0x8083a4e : { *(.rc9.cf5_run) }
/DISCARD/ : { *(.rc9.* .text.* .ARM.exidx* .comment* .ARM.attributes*) } }