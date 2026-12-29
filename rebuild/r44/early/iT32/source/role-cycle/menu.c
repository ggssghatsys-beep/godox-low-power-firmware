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
/* 986298c 在 master 为真时直接返回 1。历史链接布局在这个返回之后仍
 * 留有十个不可达字节，保持所有后续入口地址不变。 */
__attribute__((naked)) int shoot_available(void) {
    __asm__ volatile(
        "movw r0, #0xaf9\n"
        "movt r0, #0x2000\n"
        "ldrb.w r1, [r0,#0xea]\n"  /* 0x20000be3 */
        "cmp r1, #1\n"
        "itt ne\n"
        "movne r0, #0\n"
        "bxne lr\n"
        "movs r0, #1\n"
        "bx lr\n"
        /* 旧的模式判断残留于返回之后。 */
        "movs r3, r0\n"
        "subs r0, #2\n"
        "it ne\n"
        "movne r0, #1\n"
        "bx lr\n"
    );
}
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
