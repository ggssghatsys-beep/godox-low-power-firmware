#include "state.h"
#define BYTE(a) (*(volatile uint8_t *)(a))
extern void send_prop(unsigned group, unsigned key, unsigned value), delay_us(unsigned);

/* HSS is latched by the OEM shoe parser when the sync byte is 1. Use the
   latched mode even for broadcast B9 sent by a different parser command. */
typedef struct { uint8_t header, normal_zero, hss_zero; } Profile;
static const Profile profiles[] = {
    [1]={0x10,0,0}, [2]={0x30,0x3b,0x4b}, [3]={0x20,0x11,0x11},
    [4]={0x50,10,9}, [5]={0x40,11,2}, [7]={0x60,10,5}
};
static unsigned clamp(int value){return value<0?0:value>255?255:(unsigned)value;}
static unsigned effective(unsigned mount,unsigned b9,unsigned hss,unsigned group){
    if(mount==1){
        /* Canon's shoe supplies linear energy. Use the sample before OEM
           camera-ID offsets, narrowing and group compensation. */
        int raw=BYTE(0x1000ff48u+group);
        int fec=BYTE(0x20000ac5)==0 && BYTE(0x20000828)==3 ? (int8_t)BYTE(0x20000b26u+group):0;
        return clamp(raw-fec);
    }
    int nikon=mount==2;
    if(nikon && hss)b9=(b9+128)&255;
    int x=(int)b9-(hss?profiles[mount].hss_zero:profiles[mount].normal_zero);
    int d=nikon?3:5;
    int n=x*(nikon?2:4);
    return clamp(0x70+(n+(n<0?-d/2:d/2))/d);
}
void tx(unsigned group,unsigned key,unsigned value){
    unsigned mount=BYTE(0x200009f6);
    if(!TTL->tx || mount>=sizeof(profiles)/sizeof(profiles[0]) || !profiles[mount].header){
        send_prop(group,key,value); return;
    }
    unsigned hss=BYTE(0x20000b4a)==0x1a;
    unsigned eff=group==0x50?0:effective(mount,value,hss,group);
    send_prop(0x50,0xe0,profiles[mount].header|hss);
    delay_us(20);
    send_prop(group,key,value);
    if(group!=0x50){delay_us(20);send_prop(group,0xe5,eff);}
}
