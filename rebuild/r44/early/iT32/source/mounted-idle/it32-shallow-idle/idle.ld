ENTRY(check_role)
SECTIONS {
  .final 0x0808d6a8 : { *(.final) }
  .wake 0x08093994 : { *(.text*) *(.rodata*) }
  /DISCARD/ : { *(.ARM.exidx* .ARM.extab* .comment* .note*) }
}
ASSERT(ADDR(.final) + SIZEOF(.final) <= 0x0808db00, "final guard exceeds free flash")
ASSERT(ADDR(.wake) + SIZEOF(.wake) <= 0x08093c00, "idle guard exceeds free flash")
native_guard = 0x0808d1b4;
native_nvic = 0x0808d1fe;
native_mask = 0x0808d208;
native_flags = 0x0808d20a;
busy = 0x0808d222;
