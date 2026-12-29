#pragma once
/* All API calls are foreground only, except the optional TX observation.
   id 0 = body, 1..16 = A..F, 0..9. on 0/1. pct 0 = switch only.
   pct 10..100 is applied when turning on. No receiver acknowledgement. */
void model_rf_init(void);
int model_rf_set(unsigned id, unsigned on, unsigned pct);
void model_rf_poll(void);
void model_rf_note_tx(void);
unsigned model_rf_busy(void);
unsigned model_rf_local(void);
unsigned model_rf_level(void);
void model_rf_preview(unsigned on);
