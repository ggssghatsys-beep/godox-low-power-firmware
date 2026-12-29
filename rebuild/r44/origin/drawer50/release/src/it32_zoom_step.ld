ENTRY(logical_touch_hook)

/* Stock iT32 V1.18 Thumb entry points, verified against the pinned base. */
PROVIDE(it32_all_shoot_state = 0x0809f601);
PROVIDE(lv_tick_get = 0x080533fd);
PROVIDE(lv_bar_set_range = 0x0804193d);
PROVIDE(lv_bar_set_value = 0x080419d9);
PROVIDE(stock_lv_obj_is_valid = 0x0804e4b5);
PROVIDE(stock_lv_group_get_focused = 0x0804854d);
PROVIDE(stock_lv_group_get_editing = 0x08048541);
PROVIDE(stock_lv_group_set_editing = 0x080486f5);
PROVIDE(stock_lv_group_focus_freeze = 0x080483ed);
PROVIDE(stock_lv_group_focus_obj = 0x0804842d);
PROVIDE(stock_lv_obj_get_child = 0x0804cbc1);
PROVIDE(stock_lv_obj_get_child_cnt = 0x0804cbe7);
PROVIDE(lv_obj_add_flag = 0x0804b793);
PROVIDE(lv_obj_clear_flag = 0x0804c0bf);
PROVIDE(lv_obj_align = 0x0804b8cb);
PROVIDE(lv_obj_invalidate = 0x0804e399);
PROVIDE(lv_obj_add_state = 0x0804b807);
PROVIDE(lv_obj_clear_state = 0x0804c139);
PROVIDE(lv_obj_set_style_text_font = 0x0804ff05);
PROVIDE(lv_obj_set_style_bg_color = 0x0804fdc9);
PROVIDE(lv_obj_set_local_style_prop = 0x0804f901);
PROVIDE(lv_label_set_text = 0x0804ab8d);

SECTIONS
{
    .reclaim_menu 0x0809db00 : { KEEP(*(.reclaim.menu)) }
    ASSERT(SIZEOF(.reclaim_menu) <= 88, "retired M-focus block overflow")
    .reclaim_receiver 0x0809e8c4 : { KEEP(*(.reclaim.receiver)) }
    ASSERT(SIZEOF(.reclaim_receiver) <= 0x0809ee0c - 0x0809e8c4, "reclaimed receiver bitmap overflow")

    /* Keep the three live preset entry veneers out of the reused spans. */
    .reclaim_drag  0x0809f868 : { KEEP(*(.reclaim.drag)) }
    .reclaim_group 0x0809fbe4 : { KEEP(*(.reclaim.group)) }
    .reclaim_journal   0x0809fca8 : { KEEP(*(.reclaim.journal)) }
    ASSERT(SIZEOF(.reclaim_drag) <= 0x0809fbdc - 0x0809f868, "reclaimed drag overflow")
    ASSERT(SIZEOF(.reclaim_group) <= 0x0809fca4 - 0x0809fbe4, "reclaimed group overflow")
    ASSERT(SIZEOF(.reclaim_journal) <= 0x080a005c - 0x0809fca8, "reclaimed journal overflow")

    . = 0x080a2b00;
    .text : ALIGN(4) {
        *(.text .text.*)
        *(.rodata .rodata.*)
    }
    ASSERT(ADDR(.text) + SIZEOF(.text) <= 0x080ac000, "main patch area overflow")
    /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.comment) *(.note*) }
}

PROVIDE(menu_finish_invalidate = 0x0809db59);
PROVIDE(menu_saved_restore = 0x0809d5a9);
PROVIDE(native_screen_load = 0x08050db5);
PROVIDE(native_load_start = 0x08059f3f);
PROVIDE(native_load_done = 0x08059ee5);
PROVIDE(native_anim_start = 0x08040c99);
PROVIDE(native_schedule_old = 0x080510b5);
PROVIDE(native_load_return = 0x080510bb);
PROVIDE(drawer_close_tail = 0x08015b1f);
PROVIDE(drawer_stock_row = 0x08015af3);
