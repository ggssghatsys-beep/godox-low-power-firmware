SECTIONS {
  .seg_80030f6 0x80030f6 : { *(.seg_80030f6) }
  .seg_8006ab8 0x8006ab8 : { *(.seg_8006ab8) }
  .seg_8007c52 0x8007c52 : { *(.seg_8007c52) }
  .seg_8007cca 0x8007cca : { *(.seg_8007cca) }
  .seg_800b8b6 0x800b8b6 : { *(.seg_800b8b6) }
  .seg_800bd64 0x800bd64 : { *(.seg_800bd64) }
  /DISCARD/ : { *(.ARM.exidx* .ARM.extab* .comment* .note*) }
}
send_prop = 0x8006809;
delay_us = 0x800b155;
