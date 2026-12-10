#include <stdint.h>

typedef void Obj;
#define BYTE(addr) (*(volatile uint8_t *)(addr))
#define OBJECT(addr) (*(Obj *volatile *)(addr))
extern void add_flag(Obj *, unsigned), clear_flag(Obj *, unsigned);
extern void clear_state(Obj *, unsigned), add_state(Obj *, unsigned);
extern void set_bg(Obj *, unsigned, unsigned), prop(Obj *, unsigned, unsigned, unsigned);
extern void add_to_group(Obj *, Obj *), page_open(void);
extern unsigned old_refresh(unsigned);

enum { CLICKABLE = 2, DISABLED = 128 };
static int master(void) { return BYTE(0x20000be3) == 1; }
/* The group-shoot operation and the adjacent virtual Step tile are local
 * drawer controls. Neither needs an identified shoe to open. */
int shoot_available(void) { return master() && (BYTE(0x20000af9) & 3) != 2; }
void preset_click(void) { if (master()) page_open(); }
void preset_focus(Obj *group, Obj *card) { if (master()) add_to_group(group, card); }
unsigned menu_refresh(unsigned arg) {
    Obj *card = OBJECT(0x200018a8), *label = OBJECT(0x200018b0);
    if (card && label && *((Obj **)card + 1) == OBJECT(0x20000c88)) {
        if (master()) {
            clear_state(card, DISABLED);
            clear_state(label, DISABLED);
            add_flag(card, CLICKABLE);
        } else {
            clear_flag(card, CLICKABLE);
            set_bg(card, 0x0841, DISABLED);
            prop(label, 0x55, 0x73ae, DISABLED);
            add_state(label, DISABLED);
            add_state(card, DISABLED);
        }
    }
    return old_refresh(arg);
}
