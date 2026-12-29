SECTIONS {
  .seg_8003372 0x8003372 : { *(.seg_8003372) }
  .seg_80066d4 0x80066d4 : { *(.seg_80066d4) }
  .seg_8007058 0x8007058 : { *(.seg_8007058) }
  .seg_80071c6 0x80071c6 : { *(.seg_80071c6) }
  .seg_800ab44 0x800ab44 : { *(.seg_800ab44) }
  .seg_800b030 0x800b030 : { *(.seg_800b030) }
  /DISCARD/ : { *(.ARM.exidx* .ARM.extab* .comment* .note*) }
}
send_prop = 0x8006431;
delay_us = 0x800a4c3;
