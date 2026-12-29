SECTIONS {
  . = 0x0808d300;
  .radio : { *(.text.hooks) *(.text*) *(.rodata*) }
  /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) }
}
release_busy = 0x080a2dbb;
accept_phase = 0x080a2d91;
tick = 0x080533fd;
spi_byte = 0x0803e485;
native_a9 = 0x08022dbd;
fec_index = 0x080a84d3;
ttl_refresh = 0x0802a1d5;
