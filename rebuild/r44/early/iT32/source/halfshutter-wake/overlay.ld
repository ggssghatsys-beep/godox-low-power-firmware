SECTIONS
{
    .wake 0x08093220 : { *(.text*) *(.rodata*) }
    /DISCARD/ : { *(.ARM.exidx* .ARM.extab*) }
}
native_reset = 0x0802ede9;
native_tick = 0x08095605;
native_stop_wake = 0x08095919;
monitor_disarm = 0x08095b09;
native_heap = 0x0808b0c9;
canon_group_continue = 0x0801d075;
canon_single_continue = 0x0801d0db;
fuji_single_continue = 0x0801cf57;
sony_single_continue = 0x0801cfa1;
sony_group_input = 0x0801cfe5;
sony_group_continue = 0x0801cfed;
b0_continue = 0x08028e99;
frame_continue = 0x08028e01;
native_touch_read = 0x0803089d;
touch_irq_end = 0x08016ac3;
touch_irq_accept = 0x08016a8f;
key_chord_continue = 0x0808fd59;
canon_group_commit_continue = 0x0801d3c3;
generic_power_limit = 0x0801fde5;
native_hss_limit = 0x0801fda5;
