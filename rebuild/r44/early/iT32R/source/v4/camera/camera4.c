/* Test3 already owns the five B0 power slots. Synchronize role changes on
 * accepted B0, including Nikon frames with no power writes of their own. */
#include <stdint.h>
void camera4_note(void) {
    volatile uint8_t *const history=(volatile uint8_t*)0x1000fd28;
    const uint8_t role=*(volatile uint8_t*)0x20000828;
    if(history[5] != role) {
        for(unsigned i=0;i<5;i++) history[i]=0xff;
        history[5]=role;
    }
}
