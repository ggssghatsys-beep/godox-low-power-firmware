ENTRY(get_bitmap)
lookup = 0x0803d2a5;
raster_letter = 0x08038855;
lv_mem_alloc = 0x0804b18d;
lv_mem_free = 0x0804b33d;
lv_mem_buf_get = 0x0804b20d;
stock_open = 0x080488ed;
stock_read = 0x08048b1d;
stock_close = 0x080487fd;
stock_draw_decide = 0x08036977;
decoder_close = 0x08048ed9;
SECTIONS {
  .text 0x08086d10 : { *(.text*) *(.rodata*) }
  ASSERT(SIZEOF(.text) <= 0x080873d0 - 0x08086d10, "runtime exceeds donor hole")
  /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.comment) *(.note*) }
}
stock_assert = 0x0803b7cd;
lv_mem_buf_release = 0x0804b319;
glyph_mask_continue = 0x08038993;
color_buffer_continue = 0x080457c9;
alpha_buffer_continue = 0x080457d1;
image_raster_return = 0x08045811;
stock_cache_open = 0x080325b1;
decoder_open = 0x08048f65;
