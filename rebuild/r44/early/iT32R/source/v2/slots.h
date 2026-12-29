/* Preserve R1 journal compatibility while displaying each slot's saved fields. */
static unsigned r2_stored(void){
    unsigned slot=MEM8(PRESET_BASE_ADDR)&7;
    const uint8_t *rec=preset_slot_ptr(slot);
    if(rec[39]!=PRESET_VALID_MAGIC)return 0;
    if(!(MEM8(PRESET_BASE_ADDR+PRESET_OFF_V2_MASK)&(1U<<slot)))return 1;
    return rec[36]?rec[36]&7:3;
}
static void r2_slots_draw(void *ctx){
    static const char *const controls[]={"Prev","Next","Power","Zoom","Lamp","Go","Save","Del","Clear"};
    unsigned f=r2_stored();
    char title[]="P1   - - -";
    title[1]+=MEM8(PRESET_BASE_ADDR)&7;
    if(f&1)title[5]='P';
    if(f&2)title[7]='Z';
    if(f&4)title[9]='L';
    const char *status=P->error?"Error":P->notice==1?"Saved":P->notice==2?"Applied":P->notice==3?"Deleted":P->notice==4?"Cleared":title;
    label(ctx,(Area){81,10,238,39},status,P->error?0xf800:f||P->notice?YELLOW:WHITE);
    for(unsigned i=0;i<9;i++){
        int sel=i>=2 && i<=4 && (P->fields>>(i-2)&1);
        int confirm=i==P->ask && i>=6;
        r2_cell(ctx,i,confirm?"OK":controls[i],sel||confirm,f||(i!=5 && i!=7));
    }
}
static void r2_slots_action(unsigned i){
    unsigned ask=P->ask;
    P->ask=P->notice=P->error=0;
    volatile uint8_t *base=(volatile uint8_t*)PRESET_BASE_ADDR;
    unsigned slot=base[PRESET_OFF_SLOT]&7;
    base[PRESET_OFF_CONFIRM]=0;
    if(i<2){
        base[PRESET_OFF_SLOT]=(slot+(i?1:7))&7;
    }else if(i<=4){
        unsigned f=P->fields^(1U<<(i-2));
        if(f)r2_save(ttl_get(),f);
    }else{
        unsigned stored=r2_stored();
        if(!stored && (i==5||i==7))return;
        if((i>=7 || (i==6 && stored)) && ask!=i){P->ask=i;return;}
        base[PRESET_OFF_ERROR]=0;
        if(i==6){
            base[PRESET_OFF_CONFIRM]=1;
            preset_do_save(base,slot,preset_slot_ptr(slot));
            base[PRESET_OFF_CONFIRM]=0;
        }else{
            if(i==8)r2_apply(0);
            preset_handler(i==5?ACT_APPLY:i==7?ACT_DELETE:ACT_CLEAR_GROUPS);
        }
        if(base[PRESET_OFF_ERROR] || base[PRESET_OFF_STATE]!=1)P->error=1;
        else P->notice=i==5?2:i==6?1:i==7?3:4;
    }
}
