SECTIONS {
  .seg_8015144 0x8015144 : { *(.seg_8015144) }
  .seg_8023a18 0x8023a18 : { *(.seg_8023a18) }
  .seg_80274ce 0x80274ce : { *(.seg_80274ce) }
  .seg_802760c 0x802760c : { *(.seg_802760c) }
  .seg_80276ba 0x80276ba : { *(.seg_80276ba) }
  .seg_80276de 0x80276de : { *(.seg_80276de) }
  .seg_8027700 0x8027700 : { *(.seg_8027700) }
  .seg_8027722 0x8027722 : { *(.seg_8027722) }
  .seg_809e5ea 0x809e5ea : { *(.seg_809e5ea) }
  .seg_809e5f0 0x809e5f0 : { *(.seg_809e5f0) }
  .seg_809e636 0x809e636 : { *(.seg_809e636) }
  .seg_80a238c 0x80a238c : { *(.seg_80a238c) }
  .seg_80a23f4 0x80a23f4 : { *(.seg_80a23f4) }
  /DISCARD/ : { *(.ARM.exidx* .ARM.extab* .comment* .note*) }
}
reset_camera = 0x80a2465;
reset_radio = 0x80a2449;
dispatch_mode = 0x80a2599;
send_if_ready = 0x80a238d;
send_confirmed = 0x80a23a9;
sync_group = 0x80a243d;
flush_pending = 0x80a249d;
mark_pending = 0x80a2481;
radio_send = 0x8022dc9;
fn_8027610 = 0x8027611;
fn_80274e4 = 0x80274e5;
fn_80276be = 0x80276bf;
fn_8027714 = 0x8027715;
fn_80274d2 = 0x80274d3;
send_b1 = 0x80a23c5;
delay_us = 0x8036c29;
fn_80a072c = 0x80a072d;
fn_809f1ec = 0x809f1ed;
