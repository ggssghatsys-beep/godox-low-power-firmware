/* R43 / C23-01 共用状态。on、off 见宿主的 08020b72 和 08020bde。
   普通自研扩展在 0808d4d6 弹栈返回，下一段从 0808d500 开始。
   R 延续 C22 本机造型自研段，接 0809238c + 48。 */
ENTRY(normal)
normal_probe = 0x1000fa34;
round_probe = 0x1000f900;
normal_on = 0x08020b77;
normal_off = 0x08020bb9;
round_on = 0x08020be5;
round_off = 0x08020c71;
SECTIONS {
 .link_normal 0x0808d4dc : { *(.text.normal) }
 .link_round 0x080923bc : { *(.text.round) }
}
ASSERT(SIZEOF(.link_normal)<=24 && SIZEOF(.link_round)<=24, "overflow")
