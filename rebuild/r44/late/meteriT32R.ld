apply_return = 0x801d14e;
apply_continue = 0x801d152;
edge_continue = 0x80a8742;
SECTIONS { . = 0x80921c4; .text : { *(.text*) } /DISCARD/ : { *(.comment*) *(.ARM.exidx*) *(.note*) } }
