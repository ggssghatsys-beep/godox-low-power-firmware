ENTRY(gr_detach)
SECTIONS {
 .link_gr_move 0x808c818 : { *(.text.gr_move) }
 .link_gr_saved 0x808d19c : { *(.text.gr_saved) }
 .link_gr_row 0x808f4e0 : { *(.text.gr_row) }
 .link_gr_detach 0x809138c : { *(.text.gr_detach) }
}
