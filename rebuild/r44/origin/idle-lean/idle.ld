ENTRY(fast)
SECTIONS { . = 0x0808de20; .code : { *(.text*) } }
service_zoom = 0x080a3693;
service_gr = 0x080a249d;
tick_get = 0x080533fd;
work_after_tick = 0x0808b67d;
native_poll = 0x080273d1;
ASSERT((fast & ~1) == 0x0808de20, "fast entry moved")
ASSERT((model_idle & ~1) == 0x0808de4a, "model entry moved")
