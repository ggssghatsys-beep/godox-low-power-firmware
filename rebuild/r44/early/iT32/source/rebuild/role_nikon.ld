SECTIONS {
  .seg_80028fa 0x80028fa : { *(.seg_80028fa) }
  .seg_800294e 0x800294e : { *(.seg_800294e) }
  .seg_8002ce6 0x8002ce6 : { *(.seg_8002ce6) }
  .seg_8005ec8 0x8005ec8 : { *(.seg_8005ec8) }
  .seg_800660a 0x800660a : { *(.seg_800660a) }
  .seg_800667e 0x800667e : { *(.seg_800667e) }
  .seg_8008d58 0x8008d58 : { *(.seg_8008d58) }
  .seg_8009264 0x8009264 : { *(.seg_8009264) }
  /DISCARD/ : { *(.ARM.exidx* .ARM.extab* .comment* .note*) }
}
send_prop = 0x8005c25;
delay_us = 0x8008759;
