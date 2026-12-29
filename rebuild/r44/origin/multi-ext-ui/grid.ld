SECTIONS {
 . = 0x0808e800;
 .grid : { *(.text*) *(.rodata*) }
 /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) }
}
