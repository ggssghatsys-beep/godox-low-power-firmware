#ifndef RC2_GESTURE_ROUTE_H
#define RC2_GESTURE_ROUTE_H

#include <stdbool.h>
#include <stdint.h>

enum rc2_page { RC2_OTHER, RC2_GR, RC2_PRESET, RC2_SYNC_VALUE };
enum rc2_touch { RC2_DOWN, RC2_MOVE, RC2_UP, RC2_CANCEL };
enum rc2_action { RC2_PASS, RC2_PARK, RC2_RESTORE, RC2_ZOOM };

/* The page owner supplies a stable slot/session key, never a widget pointer. */
struct rc2_view {
    enum rc2_page page;
    uint32_t key;
};

/* One zero-initialized router per UI. No allocator, clock or persistent storage. */
struct rc2_router {
    struct rc2_view origin, parked;
    int16_t x0, y0;
    bool tracking;
    enum rc2_action pending;
};

/* Feed once per pointer event. available = sender, unlocked, no modal/panel,
 * no transition, and page/row background owns this press. Latch ownership at
 * DOWN. Setting available=false later relinquishes the entire contact. */
enum rc2_action rc2_feed(struct rc2_router *r, enum rc2_touch event,
                         struct rc2_view view, bool available, int16_t x, int16_t y);

/* For RESTORE read r->parked. For PARK use r->origin. Complete once after
 * navigation success/failure, before accepting another press. */
void rc2_finish(struct rc2_router *r, bool success);
/* Cancel contact, pending navigation and parked view on session invalidation. */
void rc2_reset(struct rc2_router *r);

#endif
