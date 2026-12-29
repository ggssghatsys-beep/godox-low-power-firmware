ENTRY(gr_detach)
SECTIONS {
 .link_gr_detach 0x80922a4 : { *(.text.gr_detach) }
 .link_gr_row 0x80922d0 : { *(.text.gr_row) }
 .link_gr_saved 0x80922f0 : { *(.text.gr_saved) }
 .link_gr_move 0x8092300 : { *(.text.gr_move) }
}
