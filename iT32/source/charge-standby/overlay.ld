SECTIONS
{
    .wake 0x08093880 : { *(.text*) *(.rodata*) }
    /DISCARD/ : { *(.ARM.exidx* .ARM.extab*) }
}

native_charge_activity = 0x0808fb41;
enter_stop = 0x0802ee4f;
native_off_request = 0x080954f9;
off_decision = 0x0802f225;
native_stop_wake = 0x08093669;
native_rtc_off = 0x08095517;
native_rtc_suspend = 0x08057a61;
