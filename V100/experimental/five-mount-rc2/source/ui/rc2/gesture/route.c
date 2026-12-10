#include "route.h"

/* V100 logical coordinates after touch rotation. Outer strips belong to OEM. */
static bool starts_on_body(enum rc2_page page, int x, int y)
{
    if (x < 0 || y < 0 || x >= 480 || y >= 360) return false;
    if (page == RC2_GR) return x >= 32 && x < 456 && y >= 32 && y < 304;
    return page == RC2_PRESET || page == RC2_SYNC_VALUE;
}

void rc2_finish(struct rc2_router *r, bool success)
{
    if (success && r->pending == RC2_PARK) r->parked = r->origin;
    if (success && r->pending == RC2_RESTORE) r->parked = (struct rc2_view){0};
    r->pending = RC2_PASS;
}

void rc2_reset(struct rc2_router *r)
{
    r->tracking = false;
    r->pending = RC2_PASS;
    r->parked = (struct rc2_view){0};
    r->origin = (struct rc2_view){0};
}

enum rc2_action rc2_feed(struct rc2_router *r, enum rc2_touch event,
                         struct rc2_view view, bool available, int16_t x, int16_t y)
{
    if (r->pending != RC2_PASS) return RC2_PASS;
    if (event == RC2_DOWN) {
        r->tracking = available && starts_on_body(view.page, x, y);
        r->origin = view;
        r->x0 = x;
        r->y0 = y;
        return RC2_PASS;
    }
    if (!r->tracking) return RC2_PASS;
    if (!available || view.page != r->origin.page || view.key != r->origin.key ||
        (event != RC2_MOVE && event != RC2_UP)) {
        r->tracking = false;
        return RC2_PASS;
    }
    int dx = (int)x - r->x0, dy = (int)y - r->y0;
    int ax = dx < 0 ? -dx : dx, ay = dy < 0 ? -dy : dy;
    if (event == RC2_UP) r->tracking = false;
    if (ax < 48 && ay < 48) return RC2_PASS;

    /* First decisive motion wins. A list scroll cannot turn into navigation. */
    r->tracking = false;
    if (ax < 48 || ax < 2 * ay) return RC2_PASS;
    if (view.page == RC2_GR && dx > 0)
        r->pending = r->parked.page == RC2_OTHER ? RC2_ZOOM : RC2_RESTORE;
    else if (view.page != RC2_GR && dx < 0)
        r->pending = RC2_PARK;
    return r->pending;
}
