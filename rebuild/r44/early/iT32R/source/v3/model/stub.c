void modal_close(void){}
void modal_refresh(void){}
void lamps_sync(void){}
unsigned lamps_live(void){return *(unsigned*)0x20023800;}
unsigned lamps_mask(void){return *(unsigned*)0x20023804;}
unsigned lamps_pct(unsigned i){return ((unsigned char*)0x20023808)[i];}
void lamps_toggle(unsigned i){*(unsigned*)0x20023820=i;}
void lamps_solo(unsigned i){*(unsigned*)0x20023824=i;}
void lamps_change(unsigned i,int v){((unsigned char*)0x20023808)[i]=v;*(unsigned*)0x20023828=i;*(unsigned*)0x2002382c=v;}
