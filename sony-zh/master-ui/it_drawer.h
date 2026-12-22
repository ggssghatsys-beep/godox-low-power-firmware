/* iT32 / iT32R drawer layout, grid parking, and bottom-bar geometry. */
#define DRAWER MEM8(0x20000db4)
#define GRID PTR(0x20000c88)
#define OUTER PTR(0x20001854)
#define ENC_DELTA (*(volatile int *)0x20000094)
static __attribute__((noinline)) int valid(void *o) {
    return o && it_valid(o);
}
static __attribute__((noinline)) void park_grid(void) {
    void *grid = GRID;
    if (!valid(grid)) return;
    // The grid survives scene changes. Reuse its existing local pad_bottom
    // property and move a reused R Step too, before either opening animation.
    int tx = SCENE == 1;
    int pad = !tx ? 10 : (IS_R && MEM8(0x200000bc) == 6 ? 138 : 74);
