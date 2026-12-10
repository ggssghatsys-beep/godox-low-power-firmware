#include "v100_lvgl.h"
/* Router storage is appended to the Sync allocation, which the OEM pool reset
 * already invalidates. Eligible events may create it on first use. */
struct rc2_router *gesture_state(void);
