#include <stdint.h>
typedef struct {
 uint32_t card, page;
 int16_t x,y;
 uint8_t mode, focus, pressed, contact, failed, brand_saved, brand, hdr, wire, mask, tx;
} TtlState;
#define TTL ((volatile TtlState *)0x1000fa40)
_Static_assert(sizeof(TtlState)<=32,"TTL allocation");
