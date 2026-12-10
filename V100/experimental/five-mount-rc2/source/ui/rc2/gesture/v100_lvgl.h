#ifndef RC2_V100_LVGL_H
#define RC2_V100_LVGL_H

#include "route.h"

/* Prefix used by the V100 firmware's 32-bit LVGL listen() callbacks.
 * For an LVGL SDK build, map its named events/point accessor to rc2_feed(). */
struct rc2_v100_event {
    void *target, *current;
    uint8_t code, padding[3];
    void *user_data;
    const int16_t *input;
};

enum rc2_action rc2_v100_event(struct rc2_router *r, struct rc2_view view,
                               bool available, const struct rc2_v100_event *e);

#endif
