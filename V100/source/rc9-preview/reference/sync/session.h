#ifndef V100_LINK_SESSION_H
#define V100_LINK_SESSION_H
#include <stdint.h>
/* Caller retains this object while returning to the Gr page. BEGIN snapshots native
 * manual and TTL slots. Re-enter BEGIN on a new selection or after changing radio identity. */
struct link_session {
    uint32_t magic, identity, eligible, selected, ttl;
    int16_t units[2]; /* thirtieths of an EV, All then Select */
    uint8_t mixed[2], cap;
    uint8_t base[17], latest[17], anchor[17];
    int16_t anchor_units; /* All offset when the selected scope was committed. */
};
enum link_action { LINK_BEGIN, LINK_ADJUST, LINK_APPLY, LINK_RESET };
/* BEGIN: arg = selection mask, option = cap (70,80,90,100).
 * ADJUST: arg = 0 All / 1 Select, option = signed step in 30ths (+/-3 or +/-10).
 * APPLY: arg = scope. RESET restores uncommitted values still owned by the session.
 * Values 0..17 report participating groups. Negative results leave native power intact. */
int link_session_action(struct link_session *s, unsigned action, unsigned arg, int option);
#endif
