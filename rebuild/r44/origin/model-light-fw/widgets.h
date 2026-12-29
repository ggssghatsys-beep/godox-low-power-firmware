#ifndef MODEL_LIGHT_WIDGETS_H
#define MODEL_LIGHT_WIDGETS_H

#include <stdint.h>

/* Draw the caption inside bounds(key) after drawing the HOME tile.
 * key: INTER_KEY, SYNC_KEY, LEVEL_KEY or BACK_KEY.
 * text_font: use the small footer face for Chinese and the stock 24px face for English.
 * BACK_KEY selects its own icon face and also accepts zero.
 * color: current RGB565 foreground, including disabled and selected states. */
void model_footer_label(void *ctx, int key, uintptr_t text_font, uint16_t color);

#endif
