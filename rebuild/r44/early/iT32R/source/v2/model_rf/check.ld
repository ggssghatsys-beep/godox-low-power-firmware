ENTRY(model_rf_poll)
SECTIONS {
 .text 0x080f0000 : { *(.text*) *(.rodata*) }
 /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.comment*) *(.note*) }
}
