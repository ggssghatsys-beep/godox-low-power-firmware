#include "v100_lvgl.h"

enum rc2_action rc2_v100_event(struct rc2_router *r, struct rc2_view view,
                               bool available, const struct rc2_v100_event *e)
{
    if (e->target != e->current) return RC2_PASS; /* ignore bubbled duplicates */
    enum rc2_touch type;
    switch (e->code) {
    case 1: type = RC2_DOWN; break;
    case 2: type = RC2_MOVE; break;
    case 3: type = RC2_CANCEL; break;
    case 8: type = RC2_UP; break;
    default: return RC2_PASS;
    }
    if (!e->input || type == RC2_CANCEL)
        return rc2_feed(r, RC2_CANCEL, view, false, 0, 0);
    return rc2_feed(r, type, view, available, e->input[4], e->input[5]);
}
