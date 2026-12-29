SECTIONS {
  .seg_8003372 0x8003372 : { *(.seg_8003372) }
  .seg_80065b0 0x80065b0 : { *(.seg_80065b0) }
  .seg_8006f34 0x8006f34 : { *(.seg_8006f34) }
  .seg_80070a2 0x80070a2 : { *(.seg_80070a2) }
  .seg_800a668 0x800a668 : { *(.seg_800a668) }
  .seg_800ab4c 0x800ab4c : { *(.seg_800ab4c) }
  /DISCARD/ : { *(.ARM.exidx* .ARM.extab* .comment* .note*) }
}
send_prop = 0x800630d;
delay_us = 0x8009feb;
