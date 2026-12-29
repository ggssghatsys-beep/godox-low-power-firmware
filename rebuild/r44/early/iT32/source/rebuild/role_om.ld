SECTIONS {
  .seg_800288a 0x800288a : { *(.seg_800288a) }
  .seg_800289a 0x800289a : { *(.seg_800289a) }
  .seg_80028aa 0x80028aa : { *(.seg_80028aa) }
  .seg_80028dc 0x80028dc : { *(.seg_80028dc) }
  .seg_80028ec 0x80028ec : { *(.seg_80028ec) }
  .seg_8002a18 0x8002a18 : { *(.seg_8002a18) }
  .seg_8002a32 0x8002a32 : { *(.seg_8002a32) }
  .seg_8002a48 0x8002a48 : { *(.seg_8002a48) }
  .seg_8002a5a 0x8002a5a : { *(.seg_8002a5a) }
  .seg_8002e42 0x8002e42 : { *(.seg_8002e42) }
  .seg_8005efc 0x8005efc : { *(.seg_8005efc) }
  .seg_8006044 0x8006044 : { *(.seg_8006044) }
  .seg_80060be 0x80060be : { *(.seg_80060be) }
  .seg_80088ae 0x80088ae : { *(.seg_80088ae) }
  .seg_8008e64 0x8008e64 : { *(.seg_8008e64) }
  /DISCARD/ : { *(.ARM.exidx* .ARM.extab* .comment* .note*) }
}
send_prop = 0x8005c59;
delay_us = 0x800829b;
