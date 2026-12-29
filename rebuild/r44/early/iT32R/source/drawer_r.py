"""Route the existing drawer tile to Link on a master, Step in local/RX roles."""
def move_step(s):
 def swap(before,after):
  nonlocal s
  assert s.count(before)==1,before
  s=s.replace(before,after)
 start=s.index('    if (!master()) {',s.index('static int step_bounds(Area *a) {'))
 end=s.index('    void *drawer',start)
 s=s[:start]+'    if (!master()) return 0;\n'+s[end:]
 start=s.index('    if (master()) {',s.index('void configure_native_link_card(void) {'))
 end=s.index('    int english',start)
 s=s[:start]+'''    lv_obj_clear_state(card, 0x80U);
    lv_obj_clear_state(lbl, 0x80U);
    lv_obj_add_flag(card, 2U);
    if (!master()) {
        lv_obj_set_text_font(lbl, 0x08078024U);
        lv_label_set_text(lbl, "Step");
        lv_obj_invalidate(card);
        return;
    }
'''+s[end:]
 swap('if (!master() || !MEM8(0x20000db4) || !info || !drawer ||','if (!MEM8(0x20000db4) || !info || !drawer ||')
 swap('if (master()) change_page(LINK);','if (link_bounds(NULL)) change_page(master() ? LINK : STEP);')
 swap('            change_page(LINK);\n        }\n        *pressed = 0;', '            change_page(master() ? LINK : STEP);\n        }\n        *pressed = 0;')
 swap('if (step_bounds(&a) && x >= a.x1 && x <= a.x2 && y >= a.y1 && y <= a.y2) {\n                STATE->lock = OPEN_STEP;\n                invalidate(active_screen());','if (link_bounds(&a) && x >= a.x1 && x <= a.x2 && y >= a.y1 && y <= a.y2) {\n                STATE->lock = OPEN_STEP;\n                invalidate(PTR(0x20000c88));')
 return s
