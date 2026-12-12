ENTRY(master_enter)
SECTIONS {
  .dispatch_hook 0x08055d7e : { *(.dispatch_hook) }
  .master 0x0808d78c : { *(.master) }
  .sender 0x0808f55c : { *(.sender) }
  .mounted 0x08093c2c : { *(.mounted) }
  /DISCARD/ : { *(.ARM.exidx* .ARM.extab* .comment* .note*) }
}
ASSERT(SIZEOF(.dispatch_hook) == 4, "idle dispatch is one Thumb branch")
ASSERT(ADDR(.master) + SIZEOF(.master) <= 0x0808db00, "master section overflow")
ASSERT(ADDR(.sender) + SIZEOF(.sender) <= 0x0808f6d4, "sender section overflow")
ASSERT(ADDR(.mounted) + SIZEOF(.mounted) <= 0x08094000, "mounted section overflow")
dispatcher = 0x08055d3e;
fast_task = 0x08055d46;
maintenance_task = 0x08055d82;
native_mask = 0x0808d208;
busy = 0x0808d222;
native_timer = 0x0801bcb2;
common_inputs = 0x080939b0;
previous_route = 0x08093998;
previous_final = 0x0808d6ac;
redispatch = 0x08055d3e;
original_busy = 0x0808d222;
