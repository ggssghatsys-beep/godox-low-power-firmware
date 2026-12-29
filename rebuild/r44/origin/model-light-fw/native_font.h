#ifndef MODEL_LIGHT_NATIVE_FONT_H
#define MODEL_LIGHT_NATIVE_FONT_H

#include <stdint.h>

/* Six Chinese footer glyphs, uniformly reduced offline from the OEM face. */
extern const struct NativeFont native_font_footer_zh;
#define NATIVE_FONT_FOOTER_ZH ((uintptr_t)&native_font_footer_zh)
/* Original iT32 24 px face for English labels. */
#define NATIVE_FONT_24 ((uintptr_t)0x0806ffd0u)

#endif
