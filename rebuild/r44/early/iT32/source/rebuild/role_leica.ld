SECTIONS {
  .seg_80028d2 0x80028d2 : { *(.seg_80028d2) }
  .seg_80028fa 0x80028fa : { *(.seg_80028fa) }
  .seg_800291e 0x800291e : { *(.seg_800291e) }
  .seg_800296c 0x800296c : { *(.seg_800296c) }
  .seg_8002978 0x8002978 : { *(.seg_8002978) }
  .seg_80029ba 0x80029ba : { *(.seg_80029ba) }
  .seg_80029f6 0x80029f6 : { *(.seg_80029f6) }
  .seg_8002a0e 0x8002a0e : { *(.seg_8002a0e) }
  .seg_8002a38 0x8002a38 : { *(.seg_8002a38) }
  .seg_8002f4e 0x8002f4e : { *(.seg_8002f4e) }
  .seg_80061f8 0x80061f8 : { *(.seg_80061f8) }
  .seg_8006a40 0x8006a40 : { *(.seg_8006a40) }
  .seg_8006ac4 0x8006ac4 : { *(.seg_8006ac4) }
  .seg_8008de6 0x8008de6 : { *(.seg_8008de6) }
  .seg_8009300 0x8009300 : { *(.seg_8009300) }
  /DISCARD/ : { *(.ARM.exidx* .ARM.extab* .comment* .note*) }
}
fn_8009300 = 0x8009301;
fn_800930c = 0x800930d;
send_prop = 0x8005f55;
delay_us = 0x80087d1;
