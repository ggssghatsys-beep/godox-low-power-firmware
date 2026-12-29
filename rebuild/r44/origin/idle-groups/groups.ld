SECTIONS {
  .text 0x0808df20 : { *(.text*) }
  /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) }
}
after_modes = 0x080274f1;
count_branch = 0x080274b5;
ASSERT(SIZEOF(.text) <= 0xe0, "native scan helper exceeds its allocation")
