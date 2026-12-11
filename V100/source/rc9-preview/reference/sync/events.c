/* RC9 Sync display using the same N source geometry, fonts and one-decimal positions. */
static void value_text(State *s) {
    static const uint8_t positions[22] = {152,156,152,152,152,152,152,153,152,152,128,
                                          154,158,154,154,153,154,154,154,154,154,130};
    int units=s->session.units[s->scope];
    unsigned n=((unsigned)(units<0 ? -units : units)+1)/3;
    unsigned wide=n>=100, idx=wide?10:n%10;
    char buf[6], *p=buf;
    *p++=(units<0 && n) ? '-' : '+';
    if (wide) *p++='0'+n/100;
    *p++='0'+n/10%10; *p++='.'; *p++='0'+n%10; *p=0;
    Obj ev=child(s->panel,7);
    text(ev,buf);
    align(ev,7,positions[idx+(*buf=='-' ? 11 : 0)],23);
}
static void next(State *s) {
    if (s->session.units[1] || link_session_action(&s->session,LINK_BEGIN,s->draft,cap())>=0) {
        s->scope=1;
        sync_page(s,VALUE);
    }
}
static void back(State *s) {
    if (s->view==PICK) {
        link_session_action(&s->session,LINK_RESET,0,0);
        close_panel(s);
    } else if (sync_page(s,PICK)) {
        link_session_action(&s->session,LINK_RESET,0,0);
    }
}
static int magnitude(int dx) { return dx<0?-dx:dx; }
static int direction_of_touch(State *s,Event *e) {
    struct rc2_router *r=&s->router;
    uint8_t *flags=(uint8_t *)&r->tracking;
    int16_t *peak=(int16_t *)(flags+2);
    int x=e->input[4], y=e->input[5];
    unsigned point=(uint16_t)x|((unsigned)(uint16_t)y<<16);
    if ((unsigned)x>=480 || (unsigned)y>=360 || e->code==3) goto cancel;
    if (e->code==1) {
        r->x0=x;r->y0=y;r->origin.key=point;
        flags[0]=1;flags[1]=0;*peak=0;
        r->pending=RC2_PASS;
        return 0;
    }
    if (!flags[0]) return 0;
    if (e->code==8) {
        if (r->origin.key!=point) goto cancel;
        flags[0]=0;
    } else r->origin.key=point;
    int dx=x-r->x0, ax=magnitude(dx), ay=magnitude(y-r->y0);
    if (ax>14 || ay>14) flags[1]=1;
    if (ay>=32 && ay>ax) goto cancel;
    int progress=*peak<0 ? *peak-dx : dx-*peak;
    if (*peak && progress<-14) goto cancel;
    if ((!*peak || progress>0) && ax>14) *peak=dx;
    if (e->code!=8 || ax<48 || ax<2*ay) return 0;
    if (dx>0 && r->x0<32) return -1;
    if (dx<0 && r->x0>=456) return 1;
    return 0;
cancel:
    flags[0]=0;flags[1]=1;*peak=0;
    return 0;
}
static void select_mask(State *s,unsigned newmask) {
    if (s->session.units[1] && link_session_action(&s->session,4,newmask,0)<0) return;
    unsigned changed=s->draft^newmask;
    s->draft=newmask;
    for (unsigned i=0;i<17;i++) {
        unsigned bit=1u<<group_id(i);
        if (changed&bit) mark(child(s->panel,i),!!(newmask&bit));
    }
}
static __attribute__((noinline)) void activate(State *s,Event *e,unsigned id) {
    if (id==BACK) {back(s);return;}
    if (s->view==PICK) {
        if (id<17 && (s->session.eligible & (1u<<id))) select_mask(s,s->draft^(1u<<id));
        else if (id==NEXT) next(s);
        else if (id==CLEAR) select_mask(s,0);
        return;
    }
    if (id==ALL || id==SELECT) {
        unsigned scope=id==SELECT;
        if (scope==s->scope) {
            if (scope && s->session.units[1]) sync_page(s,PICK);
            return;
        }
        scope_frame(child(s->panel,2+s->scope),0);
        s->scope=scope;
        scope_frame(e->current,1);
    } else if (id==PLUS || id==MINUS) {
        int step=BYTE(0x2000005a)?10:3;
        link_session_action(&s->session,LINK_ADJUST,s->scope,id==PLUS?step:-step);
    } else if (id==APPLY || id==RESET) {
        link_session_action(&s->session,id==APPLY?LINK_APPLY:LINK_RESET,s->scope,0);
    }
    value_text(s);
}
static void input(Event *e) {
    State *s=STATE;
    if (!s || !s->panel || e->target!=e->current) return;
    if (e->code==33) {
        if (e->target==s->panel) {s->panel=0;s->view=0;}
        return;
    }
    if (BYTE(UI+2) || BYTE(UI+7)!=5) return;
    unsigned id=(unsigned)e->user_data;
    if (id==BODY ? e->current!=s->panel : ((Obj*)e->current)[1]!=s->panel) return;
    if (!valid(s)) {s->session.magic=0;s->draft=0;close_panel(s);return;}
    struct rc2_router *r=&s->router;
    uint8_t *flags=(uint8_t *)&r->tracking;
    unsigned pointer=e->input && e->input==HANDLE(TOUCH);
    if (pointer && (e->code==1 || e->code==2 || e->code==3 || e->code==8)) {
        int d=direction_of_touch(s,e);
        if (d<0) back(s);
        if (d>0) {
            if (s->view==PICK) next(s);
            else {
                r->origin.page=RC2_SYNC_VALUE;r->origin.key=s->session.identity;r->pending=RC2_PARK;
                close_panel(s);s->view=PARKED;nav(1,5);rc2_finish(r,BYTE(UI+7)==1);
            }
        }
        return;
    }
    if (!pointer && e->code==1) flags[1]=0;
    if (e->code!=4 || id==BODY || (pointer && flags[1])) return;
    activate(s,e,id);
}
extern int rollout_lamp_back(void);
int combined_back(void) {
    if (rollout_lamp_back()) return 1;
    State *s=STATE;
    if (BYTE(UI+7)!=5 || !s || !s->panel || child(SCREEN,-1)!=s->panel || !valid(s)) return 0;
    back(s);
    return 1;
}
void resume_link_or_drawer(unsigned scene,unsigned mode) {
    State *s=STATE;
    if (s && s->view==PARKED && s->router.parked.page==RC2_SYNC_VALUE)
        s->router.pending=RC2_RESTORE;
    nav(scene,mode);
}
