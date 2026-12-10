#ifndef V100_SELECT_LIGHT_BACKEND_H
#define V100_SELECT_LIGHT_BACKEND_H
#include <stdint.h>

/* A single zero-initialized object per modal menu, retained across retries.
 * Private fields. Do not copy a live session. Call from the foreground. */
struct select_light_session {
    uint16_t identity, excluded;
    uint8_t mode[16], enable[5], local_test, phase, cursor;
};
enum select_light_result {
    SELECT_LIGHT_OK = 0, SELECT_LIGHT_INVALID = -1,
    SELECT_LIGHT_CONTEXT = -2, SELECT_LIGHT_RETRY = -3
};
/* Bits 0..15 = A..F,0..9. Set = keep its live mode/power/FEC, even if OFF.
 * Zero = mute all remotes. A new mask replaces the previous selection.
 * On RETRY, keep the page and retry the same operation on a foreground tick.
 * On CONTEXT, local overrides have been released. No transmission to a new link.
 * Exit on every close path, before changing role/channel/ID or saving a preset. */
int select_light_enter(struct select_light_session *s, unsigned mask);
int select_light_exit(struct select_light_session *s);
/* Page TEST dispatch uses this predicate, then the ordinary OEM TEST handler. */
int select_light_ready(const struct select_light_session *s);
#endif
