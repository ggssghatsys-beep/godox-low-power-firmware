/* The first native row is A on Canon and local M on the other mounts.
 * Leave its Manual control to the stock HSS handler. Remote rows and TTL
 * compensation retain their ordinary Gr controls during an HSS exposure. */
static inline unsigned hss_manual_row(unsigned group) {
    return group == (CANON ? 0u : 16u) && BYTE(SYNC) == 0x1a;
}
