#include <stdint.h>
#define BYTE(x) (*(volatile const uint8_t *)(x))
/* PH0 is active low. During disconnect debounce the OEM flag can remain set. */
int idle_usb(void) {
    return !(*(volatile const uint32_t*)0x40021c10u & 1u) ||
           (BYTE(0x200000a1u) & 8u);
}
/* Deep standby policy from charge-standby. The full optical IRQ predicate
   additionally checks the menu and listener in the shallow-idle route. */
int idle_optical(void) {
    return BYTE(0x20000828u)==0 && (BYTE(0x20000afbu)&3u)==1 &&
           BYTE(0x20000b85u)!=0;
}
