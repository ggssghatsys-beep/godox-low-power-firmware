#include <stdint.h>
#define B(x) (*(volatile uint8_t*)(x))
#define H(x) (*(volatile uint16_t*)(x))
#define W(x) (*(volatile uint32_t*)(x))
#define TIME W(0x20001104)
typedef struct {unsigned id; uint8_t values[4],pending,phase,repeat,pad;unsigned tx,last[4];} Fec;
#define S ((volatile Fec*)0x1000fa04)
_Static_assert(sizeof(Fec)==32,"tx state");
extern unsigned busy(void),send_slot(unsigned,unsigned,unsigned,unsigned);
// Reuse the application quiet-state gate; avoid pending selective,
// modeling, hotshoe and radio work. One frame per foreground pass.
__attribute__((section(".extra"),noinline)) static int radio_busy(void){
 return busy() || H(0x1000ff90) || B(0x1000fd16) || B(0x1000fc62)
 || W(0x1000fc94) || W(0x1000fc98) || W(0x1000fc9c)
 || B(0x20000a05)||B(0x20000b70)||B(0x20000b73)||B(0x20000112)
 || B(0x20000ae3) || (B(0x2000009c)&1) || H(0x20000840)
 || (W(0x40003808)&129);
}
__attribute__((section(".tx"))) void service(void){
 unsigned m=B(0x200000c9);
 if(B(0x20000be3)!=1||B(0x20000828)!=3||m>1||(B(0x20000af9)&3)==2){
   S->id=0;return;
 }
 unsigned id=(m+1)<<24|B(0x200000bc)<<16|B(0x2000082b)<<8|B(0x20000829);
 unsigned now=TIME, same=id==S->id;
 if(!same){S->pending=S->phase=S->repeat=0;S->id=id;S->tx=now;}
 for(unsigned i=0;i<4;i++){
   unsigned j=m+i,bit=1<<i;
   int v=j<4 && !B(0x20000afa+j)?B(0x20000b26+j):255;
   int old=S->values[i]; S->values[i]=v;
   if(same && old!=v){
     S->phase&=~bit; S->repeat&=~bit;
     if(v==255)S->pending&=~bit;
     else {S->pending|=bit;S->last[i]=now;}
   }
 }
 unsigned mask=S->pending;
 if(!mask||now-S->tx<5||radio_busy())return;
 while(mask){
   unsigned i=__builtin_ctz(mask),bit=1<<i,j=m+i;mask&=~bit;
   if(now-S->last[i]>1500){S->pending&=~bit;continue;}
   if(now-S->last[i]<((S->repeat&bit)?65u:25u))continue;
   if(j>=4||B(0x20000afa+j))return;
   int v=(int8_t)S->values[i];
   int direct=B(0x1000fa56)&&v>=-18&&v<=18&&!(v&1);
   int ext=direct&&(S->phase&bit);
   S->tx=now;
   if(!send_slot(j,ext?0xe6:0xb1,ext?0xa0+(18-v)/2:0,10+i))return;
   if(!ext&&direct){S->phase|=bit;return;}
   S->phase&=~bit;
   if(S->repeat&bit)S->pending&=~bit;
   else{S->repeat|=bit;S->last[i]=now;}
   return;
 }
}
extern void bounds(void*,int*,int*,int*),restore(unsigned),dirty(void),tint(void*,int);
extern unsigned index_of(unsigned);
__attribute__((section(".drag"))) int drag(uint8_t *proc,unsigned idx,int press,void *row){
 void *bar=*(void**)(0x20001a50+idx*28);
 if(!bar)return 0;
 if(!(B(0x1000fda9)&1)){
   int l,r,span;bounds(bar,&l,&r,&span);
   if(press<l||press>=r)return 0;
   proc[0x41]|=128;*(void**)(proc+0x34)=row;
   B(0x1000fda9)=3;H(0x1000fdb8)=press;H(0x1000fdba)=0;
 }
 int x=*(int16_t*)(proc+4),dx=x-(int16_t)H(0x1000fdb8);
 if(!dx)return 1;
 unsigned now=TIME,fast=__builtin_abs(dx)*2>=(uint16_t)(now-H(0x1000fdbc));
 int carry=(int16_t)H(0x1000fdba);
 if((carry^dx)<0)carry=0;
 int total=carry+dx*(fast?2:1);
 H(0x1000fdbc)=now;H(0x1000fdb8)=x;
 int cur=index_of(B(0x20000b26+idx)),next=cur+total/16;
 if(next<0)next=0;if(next>18)next=18;
 H(0x1000fdba)=(!next&&total<0)||(next==18&&total>0)?0:total%16;
 if(next!=cur){
   B(0x20000b26+idx)=B(0x200000de + next);B(0x20000e20+idx)=next;
   B(0x20000aea)=idx;restore(idx);dirty();tint(bar,0xfce1);
 }
 return 1;
}
