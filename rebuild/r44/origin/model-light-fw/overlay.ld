ENTRY(construct)
screen_timeout_store = 0x0800d375;
SECTIONS {
  .model 0x0808b058 : { *(.text*) *(.rodata*) }
  ASSERT(SIZEOF(.model) <= 51200, "scene11 overlay exceeds compressed resource window")
  /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.comment) *(.note*) }
}
