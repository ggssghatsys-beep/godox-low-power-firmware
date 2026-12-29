#include "model.h"
#include "slider_layout.h"

/* During a navigation gesture, pointer holds its direction in place of a key. */
enum { SWIPE_UP=PAGE_KEY+1, SWIPE_DOWN, SWIPE_LEFT, SWIPE_RIGHT };
enum { INTENT_PX=6, NAV_PX=28, EDGE_PX=8, LEVEL_SPAN_PX=48 };

static int magnitude(int value) { return value<0?-value:value; }
uint32_t targets(int id) {
    if (id==ALL) return all_groups();
    return id>=0 && id<17 ? bit(id)&all_groups() : 0;
}
int visible(int id) {
    if (S->page==HOME) return id<=BACK_KEY;
    if (id<17) return id/10==S->half;
    return id==BACK_KEY || id==PAGE_KEY;
}
static int enabled(int id) {
    if (!visible(id)) return 0;
    if (id<17) return (all_groups() & bit(id))!=0;
    if (id==INTER_KEY) return local_capable();
    return 1;
}
Area bounds(int id) {
    if (S->page==HOME) {
        if (id<=ALL) return link_cell(id);
        static const int16_t edges[]={2,72,142,272,320};
        int index=id-INTER_KEY;
        return (Area){edges[index],132,edges[index+1]-3,169};
    }
    if (id<17) {
        int n=id%(GRID_ROWS*GRID_COLS), x=CELL_W*(n/GRID_ROWS), y=GRID_TOP+CELL_H*(n%GRID_ROWS);
        return (Area){x,y,x+CELL_W-1,y+CELL_H-1};
    }
    if (id==BACK_KEY) return (Area){0,0,159,30};
    return (Area){160,0,319,30};
}
int key_at(int x,int y) {
    for (int id=0;id<=PAGE_KEY;id++) if (visible(id)) {
        Area a=bounds(id);
        if (x>=a.x1 && x<=a.x2 && y>=a.y1 && y<=a.y2) return id;
    }
    return NONE;
}
static void pane(int page,int half) {
    boundary();
    S->page=page; S->half=half;
    S->transition_start=tick();
    S->transition_frame=1;
    S->focus=page==HOME?LEVEL_KEY:PAGE_KEY;
    invalidate();
}
void control(int id) {
    if (id==NONE || !enabled(id)) return;
    if (id==BACK_KEY) {
        if (S->page==LEVELS) pane(HOME,0);
        else { leave(); FN(0x080a3f50,void (*)(unsigned))(11); }
    } else if (id==LEVEL_KEY) pane(LEVELS,0);
    else if (id==PAGE_KEY) pane(LEVELS,!S->half);
    else if (id==INTER_KEY) toggle_inter();
    else if (id==SYNC_KEY) sync_all();
    else if (S->page==HOME) switch_power(targets(id));
    else if (id<17) {
        if (S->editing && S->dragged) set_strength(targets(id),S->preview,LEVEL_COMMIT);
        S->editing^=1;
        S->dragged=0;
        S->preview=strength(targets(id));
    }
    invalidate();
}
static int relative_level(int id,int dx) {
    int value=clamp(S->press_level + dx*90/LEVEL_SPAN_PX,10,100);
    return id==0?10*((value+5)/10):value;
}
/* Return true once a navigation action consumes this contact. An ineligible
 * direction stays locked even if the finger doubles back to its starting key. */
static int move_touch(int dx,int dy) {
    int id=S->pointer;
    if (!S->dragged && (id<=PAGE_KEY || id==NONE)) {
        int ax=magnitude(dx), ay=magnitude(dy);
        if (ay>=INTENT_PX && 2*ay>=3*ax) S->pointer=dy<0?SWIPE_UP:SWIPE_DOWN;
        else if (ax>=INTENT_PX && ax>=ay+4) {
            if (S->page!=LEVELS || S->start_x<EDGE_PX || S->start_x>=320-EDGE_PX ||
                id>=17 || !enabled(id)) S->pointer=dx<0?SWIPE_LEFT:SWIPE_RIGHT;
        } else return 0;
    }
    switch (S->pointer) {
    case SWIPE_UP:
        if (dy>-NAV_PX) return 0;
        control(S->page==LEVELS?BACK_KEY:LEVEL_KEY);
        break;
    case SWIPE_DOWN:
        return 0;
    case SWIPE_LEFT:
        if (dx>-NAV_PX || S->page!=LEVELS || S->half) return 0;
        control(PAGE_KEY);
        break;
    case SWIPE_RIGHT:
        if (dx<NAV_PX || S->page!=LEVELS || !S->half) return 0;
        control(PAGE_KEY);
        break;
    default:
        if (enabled(id)) {
            int pct=relative_level(id,dx);
            if (!S->dragged || pct!=S->preview) {
                S->dragged=1;
                S->preview=pct;
                set_strength(bit(id),pct,LEVEL_SLIDE);
                invalidate();
            }
        }
        return 0;
    }
    return 1;
}
static void touch_sample(int x,int y,int down) {
    if (S->wait_touch || S->transition_frame || R8(0x20000bdd) || R8(0x20000bde)) {
        S->wait_touch=down; S->touch_down=0;
        return;
    }
    if (down && !S->touch_down) {
        /* SET may still be physically held even before its next encoder poll. */
        S->wait_set |= S->key_down || !(R32(0x40020810) & (1u<<12));
        S->key_down=0;
        S->pointer=key_at(x,y);
        S->start_x=x; S->start_y=y;
        S->editing=S->dragged=0;
        if (S->pointer!=NONE && enabled(S->pointer)) {
            S->focus=S->pointer;
            if (S->page==LEVELS && S->pointer<17)
                S->press_level=clamp(strength(bit(S->pointer)),10,100);
        }
        invalidate();
    }
    int dx=x-S->start_x, dy=y-S->start_y;
    if (S->touch_down && move_touch(dx,dy)) {
        S->wait_touch=!!down;
        S->touch_down=0;
        return;
    }
    if (!down && S->touch_down) {
        int id=S->pointer;
        S->touch_down=0;
        if (!S->dragged && id<=PAGE_KEY && id==key_at(x,y) && magnitude(dx)<=8 && magnitude(dy)<=10 && enabled(id)) {
            if (S->page!=LEVELS || id>=17) control(id);
        }
        S->dragged=0; S->pointer=NONE;
        invalidate();
    }
    S->touch_down=down;
}
void touch(void *data) {
    uint8_t *down=(uint8_t *)data+14;
    if (session()) {
        touch_sample(((int16_t *)data)[0],((int16_t *)data)[1],*down);
        *down=0;
    } else if (S->wait_touch) {
        S->wait_touch=!!*down;
        *down=0;
    } else {
        S->touch_down=!!*down;
        FN(0x080a5e56,void (*)(void *))(data);
    }
}
static void rotate(int delta) {
    if (S->editing) {
        int inc=S->focus==0?10:1;
        int value=S->preview?S->preview:10;
        S->preview=clamp(value+inc*clamp(delta,-100,100),10,100);
        S->dragged=1;
    } else {
        int dir=delta>0?1:-1;
        int steps=clamp(magnitude(delta),1,25);
        while (steps--) do {
            S->focus=(S->focus+dir+PAGE_KEY+1)%(PAGE_KEY+1);
        } while (!enabled(S->focus));
    }
    invalidate();
}
/* Replace the mask at the OEM screen timeout boundary, immediately before
 * its STRB. Bit 5 is the wake request. Bit 6 holds a status change that
 * the periodic worker would otherwise promote to a new wake after timeout.
 * Preserve the OEM register snapshot across the page check. The continuation
 * owns the original store, including its ordinary read/modify/write order. */
__attribute__((naked)) void link_expire_display_request(void) {
    __asm__ volatile(
        "push {r2}\n"
        "ldr r2, =0x1000fda3\n"
        "ldrb r2, [r2]\n"
        "sub.w r2, r2, #3\n"
        "cbnz r2, 1f\n"
        "bic.w r1, r1, #0x40\n"
        "1: bic.w r1, r1, #0x20\n"
        "pop {r2}\n"
        "b.w screen_timeout_store\n");
}

/* Sleep entry and LCD-on are separate boundaries. LVGL can resume before
 * the LCD command, or its next poll can arrive after the display is on. */
void link_display_on(void) {
    if (R8(0x1000fda3)==3 || (S->active && R8(0x20000be3)==11))
        R32(0x20000094)=0;
    FN(0x080156a0,void (*)(void))();
}
void encoder(void *driver,void *data) {
    uint8_t *down=(uint8_t *)data+14;
    int model=session();
    /* The wake detent can reach the input poll before LCD-on, or remain in
     * the raw accumulator until LCD-on. Drain it at whichever runs first. */
    if ((model || R8(0x1000fda3)==3) &&
        ((R8(0x2000009d)&0x10) || R8(0x20000b70) || R8(0x20000ab7)))
        R32(0x20000094)=0;
    if (!model && !S->wait_set) {
        FN(0x0809eaf0,void (*)(void *,void *))(driver,data);
        return;
    }
    int delta=(int32_t)R32(0x20000094);
    R32(0x20000094)=0;
    FN(0x080ab124,void (*)(void *,void *))(driver,data);
    ((int16_t *)data)[6]=0;
    int pressed=*down;
    *down=0;
    if (S->transition_frame || S->wait_set || S->wait_touch || S->touch_down || R8(0x20000bdd) || R8(0x20000bde)) {
        S->wait_set=pressed; S->key_down=0;
        return;
    }
    if (!pressed && S->key_down) { S->key_down=0; control(S->focus); }
    else if (!pressed && delta && !S->touch_down) rotate(delta);
    S->key_down=pressed;
}
