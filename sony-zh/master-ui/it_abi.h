/* iT32 / iT32R ROM externs, MMIO macros, and display refresh helpers. */
// Thumb entry points from IT_ROM in build_master.py.
extern void it_send(unsigned, unsigned, unsigned);
extern void it_wait(unsigned);
extern void *it_display(void);
extern void it_invalidate(void *);
extern int it_valid(void *);
extern int scroll_y(void *);
extern void scroll_to(void *, int, int);
extern void *it_child(void *, int);
extern int it_editing(void *);
extern void *it_focused(void *);
extern void it_focus(void *);
extern void it_clear_flag(void *, unsigned);
extern void it_add_flag(void *, unsigned);
extern void it_refresh_local(void);
extern void it_set_style(void *, unsigned, unsigned, unsigned);

#define TINT 0xfea0
#define DIM 0x73ae
#define SHADE 0x18c3
#define LIT 0xfd20
#define BACK "\xee\x9a\x92"
#define FONT_UI 0x806ffd0
#define FONT_MED 0x8078024
#define FONT_LG 0x807bee4
#define FONT_ICON 0x8087910
#define THIRDS MEM8(0x20000115)
#define SCENE MEM8(0x20000be3)
#define RADIO_MODE MEM8(0x20000828)
#define SLOT_REC(i) ((uint8_t *)(0x1000fde0 + 40 * (i)))
#define PULSE_SLOT(s) MEM8(0x1000ff34 + (s))
static inline int brand_ok(unsigned b) { return b >= 1 && b <= 7 && b != 6; }
#if IS_R
static __attribute__((noinline)) void open_native_page(unsigned page) {
#else
static inline void open_native_page(unsigned page) {
#endif
    NATIVE(void (*)(unsigned), page == 2 ? (IS_R ? 0x8099780 : 0x80a3aca)
                                         : (IS_R ? 0x80a6d6c : 0x80a3aca))(page);
}
static __attribute__((noinline)) void invalidate(void *p) {
    if (p)
        it_invalidate(p);
}
static __attribute__((noinline)) void refresh_area(int x1, int y1, int x2, int y2) {
    uint8_t *display = it_display();
    if (display && PTR(display + 16)) {
        Area a = {x1, y1, x2, y2};
        NATIVE(void (*)(void *, const Area *), 0x804e40c)(PTR(display + 16), &a);
    }
}
static __attribute__((noinline)) void refresh(void) {
    uint8_t *display = it_display();
    if (display) {
        invalidate(PTR(display + 16));
        invalidate(PTR(display + 32));
    }
}
static int dial_delta(int, unsigned, unsigned);
/* Named 8-hex-digit MMIO aliases (RMAP-compatible for iT32R single-pass relocation). */
#define LVGL_GROUP PTR(0x20001058)
#define GR_ROOT PTR(0x200019e8)
#define LOCAL_FIELD MEM8(0x20000b1a)
#define BRAND MEM8(0x200000bc)
#define RF_CH MEM8(0x20000829)
#define RF_ID MEM8(0x2000082b)
#define EXT_DIRTY_MASK MEM16(0x1000ff90)
#define SLOT_PACKED_MASK MEM8(0x1000fdc6)
#define LOCK_FLAG MEM8(0x20000bde)
#define POPUP_FLAG MEM8(0x20000bdd)
