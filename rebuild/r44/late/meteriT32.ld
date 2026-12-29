apply_return = 0x801d1aa;
apply_continue = 0x801d1ae;
edge_continue = 0x809352c;
SECTIONS { . = 0x806eb84; .text : { *(.text*) } /DISCARD/ : { *(.comment*) *(.ARM.exidx*) *(.note*) } }
