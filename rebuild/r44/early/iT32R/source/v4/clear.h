extern unsigned qs_send(int slot,unsigned opcode,unsigned value,unsigned wire);
int preset_clear(void){
    if(!r2_master() || qs_session() || P->saved[24]==0x71)return 1;
    r2_sync();
    unsigned mount=MEM8(RAM_MOUNT_IDX),live=lamps_live()>>1;
    for(unsigned i=0;i<16;i++){
        if(!(live&(1u<<i)))continue;
        if((MEM8(0x200000a5)&128) || MEM16(0x1000ff90))return 1;
        unsigned j=i+mount,wire=(i+10)&15;
        int slot=(int)j-(i>=6?16:0);
        if(!qs_send(slot,0xb1,1,wire))return 1;
        NATIVE(void(*)(unsigned),0x08036be0)(200);
        if(!qs_send(slot,0xbc,255,wire))return 1;
        NATIVE(void(*)(unsigned),0x08036be0)(200);
        if(i<4){
            MEM8(RAM_MODE_BASE+j)=MODE_OFF;
            MEM8(RAM_MODE_MIRROR+j*MIRROR_STRIDE)=MODE_OFF;
            MEM8(RAM_POWER_BASE+j)=70;
            MEM8(RAM_FEC_BASE+j)=0x12;
        }else{
            MEM8(RAM_EXTRA_BASE+2*(i-4))=MODE_OFF;
            MEM8(RAM_EXTRA_BASE+2*(i-4)+1)=70;
        }
        unsigned bit=2u<<i;
        if(P->mask&bit)model_rf_set(i+1,0,0);
        P->mask&=~bit;
        R3_INTENT&=~bit;
    }
    r2_send(0,lamps_live()|P->mask,0);
    P->mask=R3_INTENT=0;
    preset_do_clear_groups(CACHE);
    return 0;
}
