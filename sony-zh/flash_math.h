#ifndef FLASH_MATH_H
#define FLASH_MATH_H
#include <stdint.h>

static __attribute__((noinline)) int bound(int x, int lo, int hi) {
    return x < lo ? lo : x > hi ? hi : x;
}
// Wire power is attenuation in tenths. Round nonnegative thirds to .0/.3/.7.
static int deci_to_third(int v) { return (v * 3 + 5) / 10; }
static int third_to_deci(int k) { return (k * 10 + 1) / 3; }
static __attribute__((noinline)) int step_power(int raw, int delta, int cap, int thirds) {
    if (!thirds) return bound(raw - delta, 20, cap);
    return third_to_deci(bound(deci_to_third(raw) - delta, 6, deci_to_third(cap)));
}
static inline unsigned times_limit(uintptr_t rom, int p, unsigned hz) {
    static const uint8_t upper[] = {1, 2, 3, 4, 5, 7, 9, 10, 11, 14, 19, 59};
    enum { COLS = sizeof upper + 1 };
    _Static_assert(COLS == 13, "six ROM power rows, thirteen frequency bands");
    unsigned col = 0;
    while (col < sizeof upper && hz > upper[col]) col++;
    return ((const volatile uint8_t *)rom)[(bound(p / 10, 2, 7) - 2) * COLS + col];
}
static __attribute__((noinline)) char *write_decimal(char *t, unsigned n) {
    if (n >= 10) t = write_decimal(t, n / 10);
    *t++ = '0' + n % 10;
    *t = 0;
    return t;
}
// iT32 also stores preformatted native labels. V100 only needs millimetres.
#define FOCAL_VALUES(F) F(24), F(28), F(35), F(50), F(70), F(80), F(105), F(135), F(200)
enum { ZOOM_MAX = 9 };
static unsigned zoom_index(unsigned z) { return z <= ZOOM_MAX ? z : 0; }

// Shared Godox 2.4 GHz Multi/Gr RF command IDs & wire range constants.
enum {
    RF_MODE = 0xb1, RF_ZOOM = 0xb2, RF_GR_POWER = 0xbc,
    RF_POWER = 0xbd, RF_COUNT = 0xbe, RF_HZ = 0xbf,
    PWR_MIN = 20, PWR_MAX = 100, PWR_OFF = 255,
    CNT_MIN = 1, CNT_MAX = 100, HZ_MIN = 1, HZ_MAX = 100,
    ZOOM_UNSAVED = 15
};
static inline unsigned zpack_get(const uint8_t *p, unsigned i) {
    return (p[i >> 1] >> ((i & 1) * 4)) & 15;
}
static inline void zpack_set(uint8_t *p, unsigned i, unsigned v) {
    int s = (i & 1) * 4;
    p[i >> 1] = (uint8_t)((p[i >> 1] & ~(15u << s)) | ((v & 15u) << s));
}
static inline int zpack_valid(unsigned z) { return z <= ZOOM_MAX || z == ZOOM_UNSAVED; }
#endif
