ENTRY(configure)
SECTIONS {
  . = 0x0808dc00;
  .text : { *(.text*) }
  ASSERT(. <= 0x0808e000, "step overlay exceeds reservation")
}
disable_card_continue = 0x080a3ecd;
clear_state = 0x0804c139;
add_flag = 0x0804b793;
style_label_continue = 0x080a3f33;
link_bounds = 0x080a7c83;
bounds_continue = 0x080a7cb1;
link_click = 0x080a8f53;
change_page = 0x080a3acb;
language = 0x080aaf09;
