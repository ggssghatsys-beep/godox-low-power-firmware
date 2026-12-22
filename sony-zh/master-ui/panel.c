#include "cfg.h"
#include "vfont.h"
#include <stddef.h>
#include <stdint.h>
#include "../flash_math.h"
#include "vabi.h"

#include "v100_state.h"
static inline unsigned ui_lang(void) { return U(LANGUAGE); }
#include "v100_rf.h"
#include "v100_nav.h"
#include "v100_input.h"
#include "v100_render.h"
#include "v100_presets.h"

enum { LINE = 1, VBR = 2, ERR = 6, RELOAD = 8 };
extern void native_ready(unsigned);

static __attribute__((noinline)) void ltdc_complete(void) {
    IER &= ~RELOAD;
    U(LCD_FLAGS) = U(LCD_FLAGS + 1) = 1;
    native_ready(WORD(LCD_FLAGS + 4));
}

// Called at the refresh timer's tick read, before layout and invalidation
// collection. Never move rows, recenter a throw or change focus while drawing.
unsigned refresh_tick(void) {
    unsigned t = now();
    if ((!U(LCD_FLAGS) || !U(LCD_FLAGS + 1)) && !(SRCR & VBR)) {
        if (!FLUSH_TICK)
            FLUSH_TICK = (uint16_t)(t | 1);
        else if ((uint16_t)(t - FLUSH_TICK) >= 120) {
            unsigned mask;
            __asm volatile("mrs %0, primask\n cpsid i\n dsb" : "=r"(mask) :: "memory");
            if ((!U(LCD_FLAGS) || !U(LCD_FLAGS + 1)) && !(SRCR & VBR)) {
                ICR = RELOAD;
                ltdc_complete();
            }
            FLUSH_TICK = 0;
            __asm volatile("dsb\n msr primask, %0" :: "r"(mask) : "memory");
        }
    } else
        FLUSH_TICK = 0;
    check_list();
    if (multi_surface(WORD(SCREEN + 0x68))) {
        init();
        if (!S->page) {
            sync_ring(!S->down);
            int n = 16 + SHIFT, k = ((int)S->top + (S->offset >= HALF_ROW)) % n;
            int rel = (ordinal(S->sel) - k + n) % n;
            if (rel >= 3) {
                S->sel = row_id(rel > n / 2 ? k : (k + 2) % n);
                S->field = 0;
            }
        }
    }
    return t;
}

static void paint_multi(uint16_t *p, int buttons) {
    S->lcd = p;
    TRAVEL->clip_top = 0;
    S->clip = 0;
    if (buttons) {
        rect(0, FOOTER_TOP, 480, 2, 0);
        rect(156, 304, 6, 56, 0);
        if (!S->page)
            footer();
        else
            return_button();
        return;
    }
    rect(0, 41, 480, 1, 0);
    title();
    if (!S->page) {
        list();
        rect(0, LIST_END, 480, FOOTER_TOP - LIST_END, 0);
    } else {
        rect(0, LIST_TOP, 480, 88, 0);
        rect(0, 212, 480, 90, 0);
        rect(0, 130, 2, 82, 0);
        rect(238, 130, 4, 82, 0);
        rect(478, 130, 2, 82, 0);
        detail();
    }
}

void ltdc_irq(void) {
    unsigned err = ISR & ERR;
    unsigned events = ISR & IER & (LINE | RELOAD);
    if (events | err)
        ICR = events | err;
    // Read VBR after W1C so a concurrent reload is either observed here
    // or remains pending. The CFBAR shadow alone does not prove scanout.
    if ((events & RELOAD) && !(SRCR & VBR))
        ltdc_complete();
    __asm volatile("dsb" ::: "memory");
}

typedef void (*Flush)(void *, const int16_t *, uint16_t *);
void display(void *driver, const int16_t *a, uint16_t *p, Flush flush) {
    unsigned mask;
    if (p && full_frame(a)) {
        int mode = U(SCREEN + 7);
        // Navigation queues the new root before LVGL replaces the outgoing screen.
        if ((mode == 1 || mode == 5) && WORD(native_display() + 16) !=
            WORD(SCREEN + (mode == 1 ? 0x68 : 0x64)))
            goto submit;
        if (U(LOCKED) && (WORD(SCREEN + 0x84) || !multi() || !master() || in_zoom()))
            goto submit;
        if (mode == 5 && S->page == LINK) link_fields(p);
        else if (mode == 5 && S->page != SELECT && !grid() && U(ROLE) == 3)
            preset_caption(p);
        int dy;
        if (master() && !multi() && !in_zoom() && S->page != LINK && (dy = drawer_y()) < 0) {
            S->lcd = p;
            TRAVEL->clip_top = dy > -360 ? 360 + dy : 0;
            title();
            unsigned l = WORD(GR_LIST);
            unsigned attr = l && WORD(l + 4) == WORD(SCREEN + 0x68) ? WORD(l + 8) : 0;
            if (attr && WORD(attr + 4) == 16 + SHIFT) {
                gr_place_rows(l, 1);
                unsigned *rows = (unsigned *)WORD(attr);
                if (rows) {
                    for (int i = 0; i < 16 + SHIFT; i++) {
                        unsigned mode_addr =
                            i < 5 + SHIFT ? CTRL + 1 + i : EXT_SLOT_BASE + i - (5 + SHIFT);
                        if (rows[i] && U(mode_addr) < 2) {
                            int ry = *(volatile int16_t *)(rows[i] + 22);
                            if (ry + ROW_STEP > LIST_TOP && ry < LIST_END)
                                bright_badge(ry);
                        }
                    }
                }
            }
            TRAVEL->clip_top = 0;
        }
    }
submit:
    // LVGL already set flushing/last and waits before drawing the next frame.
    // Clear stale peripheral status before CFBAR, never after requesting VBR.
    __asm volatile("mrs %0, primask\n cpsid i\n dsb" : "=r"(mask) :: "memory");
    ICR = LINE | RELOAD;
    flush(driver, a, p);
    if (SRCR & VBR)
        IER |= RELOAD;
    else if (ISR & RELOAD) {
        ICR = RELOAD;
        ltdc_complete();
    } else
        IER &= ~RELOAD;
    __asm volatile("dsb\n msr primask, %0" :: "r"(mask) : "memory");
}
