#define P R2
static unsigned r2_fields(void){return P->fields;}
static void r2_init(void){
    zero_bytes((uint8_t*)0x1000fa00,0x200);
    zero_bytes((uint8_t*)P,sizeof(*P));
    model_rf_init();
    journal_load();
    ttl_set(P->saved[39]==PRESET_VALID_MAGIC?P->saved[0]:1);
    P->fields=3;
}
static unsigned r2_context(void){
    return 0x80000000u|MEM8(0x20000829)|MEM8(0x2000082b)<<8|
        MEM8(0x200000bc)<<16|(MEM8(0x200000c9)&1)<<24;
}
static int r2_master(void){return master() && MEM8(0x20000828)==3 && MEM8(0x200000c9)<=1;}
static void r2_sync(void){
    uint32_t ctx=r2_context();
    if(ctx!=P->ctx){
        P->ctx=ctx;
        model_rf_init();P->mask=R3_INTENT=0;
        uint32_t last;copy_bytes((uint8_t*)&last,P->saved+4,4);
        for(unsigned i=1;i<=16;i++){
            unsigned v=last==ctx?P->saved[7+i]:0;
            P->pct[i]=(v>=10 && v<=100)?v:0;
        }
        P->dirty=0;
    }
    P->pct[0]=model_rf_level();
    if(!P->solo)P->mask=(P->mask&~1U)|model_rf_local();
}
int pref_ttl(unsigned bits){
    uint8_t buf[40];
    copy_bytes(buf,P->saved,40);
    buf[0]=bits;
    if(P->dirty && P->ctx==r2_context()){
        copy_bytes(buf+4,(const uint8_t*)&P->ctx,4);
        copy_bytes(buf+8,P->pct+1,16);
    }
    buf[39]=PRESET_VALID_MAGIC;
    unsigned diff=0;
    for(unsigned i=0;i<40;i++)diff|=buf[i]^P->saved[i];
    if(diff && storage_commit(8,buf,0))return 0;
    copy_bytes(P->saved,buf,40);
    P->dirty=0;ttl_set(bits);
    return 1;
}
static unsigned r2_mask(void){r2_sync();return P->mask;}
unsigned lamps_live(void){
    unsigned m=MEM8(0x200000c9)&&MEM8(0x20000afc)<2;
    for(unsigned i=0;i<16;i++)if(group_active(i))m|=2u<<i;
    return m;
}
unsigned lamps_mask(void){return P->solo?1u<<P->hit:P->mask;}
unsigned lamps_pct(unsigned g){return g<=16?P->pct[g]:0;}
static void r2_send(unsigned mask,unsigned affected,int preview){
    for(unsigned g=0;g<=16;g++)if(affected>>g&1){
        unsigned on=mask>>g&1;
        if(!g && preview)model_rf_preview(on);
        else model_rf_set(g,on,on?P->pct[g]:0);
    }
}
void lamps_toggle(unsigned g){
    unsigned live=lamps_live(),bits=g==17?live:g<17?live&(1u<<g):0;
    R3_INTENT|=bits;
    if((P->mask&bits)==bits)P->mask&=~bits;else P->mask|=bits;
    r2_send(P->mask,bits,0);
}
void lamps_solo(unsigned g){
    if(g>16){
        if(P->solo){
            P->solo=0;
            if(r2_master() && P->ctx==r2_context())r2_send(P->mask,lamps_live()|P->mask,1);
            else {model_rf_preview(P->mask&1);model_rf_init();}
        }
    }else if((lamps_live()>>g)&1){
        P->hit=g;P->solo=1;
        r2_send(1u<<g,lamps_live()|P->mask,1);
    }
}
void lamps_sync(void){
    unsigned live=lamps_live();
    for(unsigned g=1;g<=16;g++)if(live>>g&1){
        unsigned on=P->mask>>g&1;
        model_rf_set(g,on,0);
        if(on && P->pct[g])model_rf_set(g,1,P->pct[g]);
    }
}
void lamps_change(unsigned g,int v){
    if(g>16 || !((lamps_live()&P->mask)>>g&1))return;
    v=bound(v,10,100);
    if(g==0)v=((v+4)/10)*10;
    if(P->pct[g]!=v){
        P->pct[g]=v;R3_INTENT|=1u<<g;
        if(g)P->dirty=1;
        model_rf_set(g,1,v);
    }
}
static void r3_snapshot(void){
    copy_bytes(R3_STAGE,P->pct,17);
    R3_STAGE[17]=MEM8(0x200000c9);
    *(uint32_t*)(R3_STAGE+20)=R3_INTENT;
}
static void r3_recall(unsigned slot,unsigned mask,unsigned ext){
    r2_sync();
    unsigned intent=0x1ffff;
    if(ext){
        const uint8_t *src=R3_SLOT(slot);
        copy_bytes(P->pct+1,src+1,16);
        intent=*(const uint32_t*)(src+20);
        if(src[17] && MEM8(0x200000c9)){
            P->pct[0]=src[0];
            MEM8(0x20000aeb)=(bound(src[0],10,100)-1)/10;
            intent|=1;
        }else intent&=~1U;
    }
    R3_INTENT=intent;
    P->mask=mask&intent;
    unsigned allow=lamps_live()|(MEM8(0x200000c9)?1:0);
    r2_send(P->mask,intent&allow,0);
}
#define CACHE ((volatile uint8_t*)PRESET_BASE_ADDR)
unsigned preset_fields(unsigned slot){
    journal_load();
    if(slot>=8||CACHE[PRESET_OFF_STATE]!=1)return 0;
    const uint8_t *rec=preset_slot_ptr(slot);
    if(rec[39]!=PRESET_VALID_MAGIC)return 0;
    if(!(CACHE[PRESET_OFF_V2_MASK]>>slot&1))return 1;
    return rec[36]?rec[36]&7:3;
}
int preset_save(unsigned slot,unsigned mask){
    if(!r2_master()||slot>=8||!mask||mask>7||CACHE[PRESET_OFF_STATE]!=1)return 1;
    P->fields=mask;CACHE[PRESET_OFF_CONFIRM]=1;
    preset_do_save(CACHE,slot,preset_slot_ptr(slot));
    return CACHE[PRESET_OFF_ERROR];
}
int preset_apply(unsigned slot){
    if(!r2_master() || !preset_fields(slot))return 1;
    preset_do_apply(CACHE,slot,preset_slot_ptr(slot));
    return 0;
}
int preset_delete(unsigned slot){return slot>=8?1:storage_commit(slot,NULL,0);}
int preset_clear(void){
    if(!r2_master())return 1;
    r2_sync();
    r2_send(0,lamps_live()|P->mask,0);P->mask=R3_INTENT=0;
    preset_do_clear_groups(CACHE);
    return 0;
}
void modal_refresh(void){invalidate(top_layer());}
static void r2_open(unsigned page){
    P->page=page;P->scene=MEM8(0x20000be7);P->down=P->key=0;
    STATE->pressed=0;R3_BOOK=0;LINK_RESET->resume_tune=0;
    if(page==DUPLEX)ttl3_open();
    if(page==LAMPS){r2_sync();lamp3_open();}
    if(page==FIELDS)pre3_open();
    modal_refresh();
}
static void r3_scroll(void *obj,int y){
    if(lv_obj_is_valid(obj))NATIVE(void (*)(void*,int,int),0x0804f7cc)(obj,y,0);
}
void modal_close(void){
    unsigned p=P->page;P->page=0;
    if(p==LAMPS){
        lamps_solo(255);
        if(P->dirty)pref_ttl(ttl_get());
    }
    if(p==FIELDS){
        R3_BOOK=pre3_bookmark();
        r3_scroll(PTR(0x20001898),R3_BOOK?172:0);
        if(!R3_BOOK)r3_scroll(PTR(0x20000c88),162);
    }
    modal_refresh();
}
static int r2_live(void){
    if(P->page && (P->scene!=MEM8(0x20000be7) ||
        (P->page==LAMPS && (!r2_master() || P->ctx!=r2_context())))){
        lamps_solo(255);P->page=0;
    }
    return P->page;
}
static int r2_back(void){
    R3_BOOK=0;
    if(!r2_live())return 0;
    modal_close();return 1;
}
static int r2_draw(void *obj,void *ctx){
    if(MEM8(0x20000b88)||!P->page || obj!=top_layer() || !r2_live())return 0;
    if(P->page==DUPLEX)ttl3_draw(ctx);
    else if(P->page==FIELDS)pre3_draw(ctx);
    else lamp3_draw(ctx);
    return 1;
}
static void r3_ttl_enter(void* e){
    (void)e;
    if(!P->page && MEM8(0x20000be7)==3 && !MEM8(0x20000be2))r2_open(DUPLEX);
}
int r2_lamp_card(void){
    if(!r2_master() || STATE->page!=POWER)return 0;
    r2_open(LAMPS);return 1;
}
void r3_shortcut(void){
    if(master()&&STATE->page==POWER)r2_open(FIELDS);
}
void r3_caption(void *label){
    lv_obj_set_text_font(label,(uintptr_t)r3_preset_font);
    lv_label_set_text(label,"Preset");
}
void r3_register(void *group,void *card){
    if(!master())card=R3_STEP;
    if(lv_obj_is_valid(card))NATIVE(void (*)(void*,void*),0x080482b8)(group,card);
}
static void r3_refresh_preset(void){
    void *card=PTR(0x200018ec),*lbl=PTR(0x200018f4);
    if(!lv_obj_is_valid(card)||!lv_obj_is_valid(lbl))return;
    void *role=PTR(0x20001914);
    if(lv_obj_is_valid(role)){lv_obj_set_text_font(role,(uintptr_t)r3_role_font);lv_label_set_text(role,"\xee\x9a\xaa");}
    void *grid=PTR(0x20000c88);
    if(!lv_obj_is_valid(grid))return;
    for(unsigned i=0;i<2;i++){
        void **slot=(void**)(0x1000fb50+4*i);
        void *item=*slot;
        if(item && (!lv_obj_is_valid(item)||*(void**)((uint8_t*)item+4)!=grid))*slot=item=NULL;
        if(master()){
            if(item){NATIVE(void(*)(void*),0x0804c180)(item);*slot=NULL;}
        }else if(!item){
            item=NATIVE(void*(*)(void*,int,int,int,int,int,int),0x080570b0)(grid,0,i?165:10,324,145,54,1);
            if(!item)continue;
            *slot=item;lv_obj_clear_flag(item,0x404);
            const char *name=i?"Step":MEM8(0x1000ff84)==165?"All-Shoot ON":"All-Shoot OFF";
            void *l=NATIVE(void*(*)(void*,int,int,int,unsigned,unsigned,const char*),0x080573e0)(item,9,0,i?2:0,0x0806fd58,0xffff,name);
            if(!i && l){
                lv_obj_clear_flag(item,2);
                lv_obj_set_bg_color(item,0x0841,128);lv_obj_set_local_prop(l,0x55,0x73ae,128);
                lv_obj_add_state(item,128);lv_obj_add_state(l,128);
            }
        }
    }
    if(master()){
        lv_obj_clear_state(card,128);lv_obj_clear_state(lbl,128);
        lv_obj_add_flag(card,2);
    }else{
        lv_obj_clear_flag(card,2);lv_obj_set_bg_color(card,0x0841,128);
        lv_obj_set_local_prop(lbl,0x55,0x73ae,128);
        lv_obj_add_state(lbl,128);lv_obj_add_state(card,128);
    }
}
static int r2_touch(int x,int y,int down){
    if(MEM8(0x20000b88) && P->page){lamps_solo(255);return 1;}
    if(R3_HELD){R3_HELD=down;return 1;}
    if(!r2_live()){
        if(R3_BOOK && master()){
            if(!P->down && down){P->x=x;P->y=y;}
            P->down=down;
            if(down && y-P->y>=30 && y-P->y>magnitude(x-P->x)+6){
                r3_scroll(PTR(0x20001898),0);
                r2_open(FIELDS);R3_HELD=1;return 1;
            }
        }else R3_BOOK=0;
        return 0;
    }
    if(P->page==DUPLEX)ttl3_touch(x,y,down);
    else if(P->page==FIELDS)pre3_touch(x,y,down);
    else lamp3_touch(x,y,down);
    if(!P->page && down)R3_HELD=1;
    return 1;
}
static int r2_encoder(void *driver,void *data){
    if(P->page==LAMPS)lamp3_tick();
    if(P->page && MEM8(0x20000b88)){read_encoder_sample(driver,data,1);*((uint8_t*)data+14)=0;return 1;}
    int d=*(volatile int*)0x20000094;
    if(d && !P->page)r3_unmark();
    if(!r2_live() && (MEM8(0x20000be7)!=3||!R3_CARD||d||
        lv_group_get_focused(PTR(0x20001054))!=R3_CARD)){
        R3_ENTER=0;return 0;
    }
    read_encoder_sample(driver,data,1);
    uint8_t *level=(uint8_t*)data+14;
    int down=*level!=0;*level=0;
    if(!P->page){
        if(!down && R3_ENTER)r3_ttl_enter(NULL);
        R3_ENTER=down;
    }else if(P->page==DUPLEX)ttl3_encoder(d,down);
    else if(P->page==FIELDS)pre3_encoder(d,down);
    else lamp3_encoder(d,down);
    return 1;
}
#undef CACHE
#undef P

static void r3_mark(void *bar){
    if(!bar || !master() || STATE->page!=POWER)return;
    MARK_ROOT=PTR(0x20001a2c);MARK=bar;
    set_bar_color(bar,0xfce1);
}
static void r3_unmark(void){
    uint8_t *rec=MARK_EXT;MARK_EXT=NULL;
    if(rec && master() && STATE->page==POWER && lv_obj_is_valid(*(void**)rec))
        NATIVE(void (*)(void*,int,int),0x0809e4e8)(rec,4,0);
    void *bar=MARK; MARK=NULL;
    if(bar && master() && STATE->page==POWER && MARK_ROOT==PTR(0x20001a2c) &&
       !editing_power() && lv_obj_is_valid(bar))set_bar_color(bar,0x2945);
}
void r3_gr_lit(void *bar,unsigned color,unsigned part){
    if(master() && STATE->page==POWER && !MEM8(0x20000db0)){
        MARK_ROOT=PTR(0x20001a2c);MARK=bar;
    }
    lv_obj_set_bg_color(bar,color,part);
}
void r3_gr_reset(void *bar,unsigned color,unsigned part){
    if(bar==MARK && MARK_ROOT==PTR(0x20001a2c) && master() &&
       STATE->page==POWER && !MEM8(0x20000db0))color=0xfce1;
    lv_obj_set_bg_color(bar,color,part);
}
