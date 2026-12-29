/* 两机各自在 R42 完整镜像内的既有 Thumb 符号。普通 all_groups 与
   targets 见 6102c25 it32-solo/solo.ld、it32-ui-work/src/model_draw.c。
   R 见 v3/bridge_impl.h:48 和灯屏调用 807af24。保留原函数入口。 */
ENTRY(normal_draw)
normal_live = 0x0808b059;
single_target = 0x0808b825;
slider_mask = 0x0808ee6d;
round_live = 0x080a7e09;
mount_slot = 0x200000c9;
SECTIONS {
 .link_draw 0x0808c1d4 : { *(.text.normal_draw) }
 .link_row 0x0808eea0 : { *(.text.normal_row) }
 /* R 窗 [08091660,08092cfb)，接 C21 的 [08092310,0809238c)。 */
 .link_round 0x0809238c : { *(.text.round_rows) }
}
ASSERT(SIZEOF(.link_draw)==8 && SIZEOF(.link_row)==20 && SIZEOF(.link_round)<=48, "overflow")
