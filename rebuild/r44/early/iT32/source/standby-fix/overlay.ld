SECTIONS
{
    .wake 0x0809368c : { *(.text*) *(.rodata*) }
    /DISCARD/ : { *(.ARM.exidx* .ARM.extab*) }
}
native_init_camera = 0x08093399;
native_brand_fire = 0x080139dd;
native_single_fire = 0x080181f5;
accept_wake = 0x08093495;
accept_continue = 0x080934b1;
native_key_reset = 0x0802ede9;
native_stop_wake = 0x08093669;
native_decision = 0x0809547d;
maintenance = 0x0802ef73;
restore = 0x0802f035;
native_request_stop = 0x080957a1;
role_three_done = 0x080956c5;
role_three_stop = 0x08095711;
native_tick = 0x08095605;
native_green_store = 0x08018801;
shoe_irq_continue = 0x0801689d;
native_delay = 0x08036c29;
native_rtc_disable = 0x0801af0d;
native_rtc_enable = 0x08059e8d;
native_rtc_rearm = 0x08059de1;
nvic_disable = 0x0801a3ed;
nvic_enable = 0x0801a413;
native_wfi = 0x0801a4b9;
