SECTIONS {
  .linkcode 0x0808d500 : { *(.linkcode) }
  . = 0x0808e000;
  .radio : { *(.text.hooks) *(.text*) *(.rodata*) }
  /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) }
}
r2_boot = 0x0808b0c9;
r2_poll = 0x0808b655;
checked_a9 = 0x0808d327;
finish_tx = 0x08022431;
pack_tail = 0x08022de9;
delay = 0x08036c29;
d5_tail = 0x08023109;
normal_tail = 0x08022dcd;
fast_tail = 0x08022e0d;
pulse_tail = 0x08030c3f;
start_tx = 0x08022455;
r2_fifo_byte = 0x0808d313;
ASSERT(ADDR(.radio) + SIZEOF(.radio) <= 0x0808e800, "RF exceeds 2048 bytes; UI begins at 0x0808e800")
drawer_tail = 0x08015d0d;
refresh_tail = 0x080253b9;
ASSERT(SIZEOF(.linkcode) <= 0x600,"RF link code exceeds R2 hole")
test_local = 0x08030435;
test_sender = 0x0803041b;
