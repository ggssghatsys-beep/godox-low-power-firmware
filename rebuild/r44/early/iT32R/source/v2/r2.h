#include "model_rf.h"
extern unsigned ttl_get(void);
extern void ttl_set(unsigned);
#define R2_PREF 0x53540310u
typedef struct {
    uint32_t ctx,mask,started;
    uint8_t saved[40],pct[17];
    int16_t x,y;
    uint8_t page,focus,fields,down,key,solo,hit,scene,error,edit,dirty,drag,local,ask,notice;
} R2State;
#define R2 ((R2State*)0x1000fc90U)
_Static_assert(sizeof(R2State)<=0x98,"R2 CCM");
static unsigned r2_fields(void),r2_mask(void);
static void r2_apply(unsigned),r2_init(void),r2_open(unsigned);
static int r2_draw(void*,void*),r2_touch(int,int,int),r2_encoder(void*,void*),r2_back(void);
