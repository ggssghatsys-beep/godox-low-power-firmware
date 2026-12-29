SECTIONS {
 .perf 0x0808fe24 : { *(.menu) *(.label) *(.caption) *(.charge) *(.off) }
 .tick 0x08093538 : { *(.tick) }
 /DISCARD/ : { *(.ARM.exidx* .ARM.extab* .comment* .note*) }
}
ASSERT(SIZEOF(.perf) <= 394, "retired drawer font exceeded")
ASSERT(SIZEOF(.tick) <= 54, "old camera tick exceeded")
refresh = 0x0808dc01;
new_label = 0x08049e05; set_color = 0x0804feed; set_font = 0x0804ff05;
set_static_text = 0x0804ac73; align_caption = 0x0805748d;
local_prop = 0x0804ce03; set_prop = 0x0804f901; set_bg = 0x0804fdc9;
add_flag = 0x0804b793; clear_flag = 0x0804c0bf; add_state = 0x0804b807; clear_state = 0x0804c139;
tick_probe = 0x08093805; native_charge_activity = 0x0808fb41;
clear_usb_ages = 0x08093899; off_decision = 0x0802f225; native_off_request = 0x080954f9;
