SECTIONS {
  .seg_80028d8 0x80028d8 : { *(.seg_80028d8) }
  .seg_800292e 0x800292e : { *(.seg_800292e) }
  .seg_8002a5e 0x8002a5e : { *(.seg_8002a5e) }
  .seg_8002e4a 0x8002e4a : { *(.seg_8002e4a) }
  .seg_8005fa4 0x8005fa4 : { *(.seg_8005fa4) }
  .seg_8006a58 0x8006a58 : { *(.seg_8006a58) }
  .seg_8006ace 0x8006ace : { *(.seg_8006ace) }
  .seg_800920e 0x800920e : { *(.seg_800920e) }
  .seg_80097a8 0x80097a8 : { *(.seg_80097a8) }
  /DISCARD/ : { *(.ARM.exidx* .ARM.extab* .comment* .note*) }
}
send_prop = 0x8005d01;
delay_us = 0x8008be7;
