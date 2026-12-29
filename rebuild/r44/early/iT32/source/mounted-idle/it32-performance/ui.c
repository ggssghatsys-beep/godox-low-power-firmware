#include <stdint.h>

typedef void Obj;
extern unsigned refresh(unsigned);
extern unsigned local_prop(Obj *, unsigned property, uint32_t *value, unsigned selector);
extern void set_prop(Obj *, unsigned property, uint32_t value, unsigned selector);
extern void set_bg(Obj *, unsigned color, unsigned selector);
extern void add_flag(Obj *, unsigned), clear_flag(Obj *, unsigned);
extern void add_state(Obj *, unsigned), clear_state(Obj *, unsigned);

#define BYTE(a) (*(volatile uint8_t *)(a))
#define OBJ(a) (*(Obj *volatile *)(a))
#define GRID OBJ(0x20000c88)
#define SCENE BYTE(0x20000be3)
enum { DISABLED = 128, CLICK = 2 };

/* Query the exact local selector. A theme/inherited value may look identical
   now and change later. A missing or independently changed property is repaired. */
__attribute__((section(".menu"))) unsigned menu_refresh(unsigned arg) {
    Obj *card = OBJ(0x200018a8), *label = OBJ(0x200018b0);
    if (card && label && ((Obj **)card)[1] == GRID) {
        if (SCENE == 1) {
            clear_state(card, DISABLED);
            clear_state(label, DISABLED);
            if (!(((uint32_t *)card)[7] & CLICK)) add_flag(card, CLICK);
        } else {
            if (((uint32_t *)card)[7] & CLICK) clear_flag(card, CLICK);
            uint32_t value;
            if (local_prop(card, 0x20, &value, DISABLED) != 1 || (uint16_t)value != 0x0841)
                set_bg(card, 0x0841, DISABLED);
            if (local_prop(label, 0x55, &value, DISABLED) != 1 || (uint16_t)value != 0x73ae)
                set_prop(label, 0x55, 0x73ae, DISABLED);
            add_state(label, DISABLED);
            add_state(card, DISABLED);
        }
    }
    /* Drop the local-property scratch slot before entering the full drawer traversal. */
    __attribute__((musttail)) return refresh(arg);
}
