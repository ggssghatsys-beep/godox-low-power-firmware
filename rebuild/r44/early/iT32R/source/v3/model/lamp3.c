/* iT32 V1.18 release model scene. Geometry and positions from 0808b88c,
   model_draw.c, caption_layout.inc, paint.c and final level-touch overlay. */
#include <stdint.h>
#include "lamp3_font.h"
extern void modal_close(void),modal_refresh(void),lamps_sync(void);
extern unsigned lamps_live(void),lamps_mask(void),lamps_pct(unsigned);
extern void lamps_toggle(unsigned),lamps_solo(unsigned),lamps_change(unsigned,int);
#define U(x) (*(volatile uint8_t*)(x))
#define NOW (*(volatile uint32_t*)0x20001100)
typedef struct {int16_t x,y,r,b;} A;
typedef struct {
 uint32_t start;
 int16_t x,y;
 uint8_t page,half,focus,edit,pointer,held,key,drag,solo,initial,value,moved;
 uint32_t changed;
 uint8_t frame;
} Lamp;
_Static_assert(sizeof(Lamp)<=128,"CCM bounds");
#define S ((Lamp*)0x1000fb80)
enum {WHITE=65535,GRAY=0x8410,YELLOW=0xfd20,SHADE=0x18c3,TRACK=0x4208,
 ALL=17,INTER,SYNC,LEVEL,BACK,PAGE,NONE=255};
static unsigned bit(unsigned i){return 1u<<i;}
static int limit(int v){return v<10?10:v>100?100:v;}
static int mag(int n){return n<0?-n:n;}
static A bounds(unsigned i) {
 int x,y;
 if(S->page) {
  if(i>=BACK){x=(i-BACK)*160;return (A){x,0,x+159,30};}
  x=(i%10>=5)*160;y=32+i%5*28;
  return (A){x,y,x+159,y+27};
 }
 if(i>=INTER){
  static const int16_t starts[]={2,72,142,272,320};
  return (A){starts[i-18],132,starts[i-17]-3,169};
 }
 x=2+52*(i%6);y=4+42*(i/6);
 return (A){x,y,x+49,y+39};
}
static int visible(unsigned i){
 return S->page ? (i<=16 && i/10==S->half)||i==BACK||i==PAGE : i<=BACK;
}
static int enabled(unsigned i){
 if(!visible(i))return 0;
 if(i>16)return i!=INTER || U(0x200000c9)==1;
 return (lamps_live()&bit(i)) && (!S->page || (lamps_mask()&bit(i)));
}
static int hit(int x,int y){
 for(unsigned i=0;i<=PAGE;i++)if(visible(i)){
  A a=bounds(i);
  if(x>=a.x && x<=a.r && y>=a.y && y<=a.b)return i;
 }
 return NONE;
}
static void fill(void*c,A a,unsigned rgb,unsigned radius,unsigned opacity){
 uint32_t style[14];
 ((void(*)(void*,int))0x804b5a1)(style,56);
 style[0]=(opacity<<24)|radius;style[1]=rgb;
 (*(void(**)(void*,void*,A*))((char*)c+16))(c,style,&a);
}
static void rect(void*c,A a,unsigned rgb,unsigned radius){fill(c,a,rgb,radius,255);}
static A inset(A a,int d){return (A){a.x+d,a.y+d,a.r-d,a.b-d};}
static void tile(void*c,A a,unsigned id){
 if(S->focus==id){
  int lit=S->page && id<=16 && (S->edit || (S->held && S->pointer==id)) && enabled(id);
  rect(c,a,lit?0xffe0:WHITE,6);a=inset(a,2);
 }
 rect(c,a,SHADE,5);
}
static void label(void*c,A a,const char*t,unsigned rgb,uintptr_t font,int align){
 union {uint32_t w[8];uint16_t h[16];uint8_t b[32];} d;
 ((void(*)(void*))0x8043aed)(&d);
 d.w[0]=font;d.h[6]=rgb;d.b[28]=align;
 ((void(*)(void*,void*,A*,const char*,void*))0x8043525)(c,&d,&a,t,0);
}
#define TEXT24 0x0806fd58
#define TEXT17 0x08064f34
#define ARROW (*(const unsigned*)0x0805aca4)
typedef struct {const void*f;uint16_t advance,w,h;int16_t dx,dy;uint8_t bpp,pad;} Glyph;
typedef struct {
 int (*metric)(const void*,Glyph*,unsigned,unsigned);
 const uint8_t *(*bitmap)(const void*,unsigned);
 int16_t h,base;
 uint32_t flags,data,fallback,user;
} Font;
static int source(const void*f,Glyph*g,unsigned code,unsigned next) {
 (void)next;
 if(code<0x4eae)return 0;
 g->bpp=4;g->pad=0;g->dx=0;g->dy=-2;g->advance=g->w=g->h=18;
 if(code==0xe692){g->advance=64;g->w=25;g->h=21;g->dx=20;g->dy=2;}
 if(code==0xe694||code==0xe695){g->advance=15;g->w=10;g->h=14;g->dx=code-0xe692;g->dy=-1;}
 return 1;
}
static const uint8_t *bitmap(const void*f,unsigned code){
 (void)f;
 static const uint16_t chars[]={0x4eae,0x540c,0x5ea6,0x6b65,0x706d,0x95ea};
 for(int i=0;i<6;i++)if(code==chars[i])return ink+162*i;
 return ink+(code==0xe692?1112:code==0xe695?1042:972);
}
static const Font zh={source,bitmap,20,4,0x1ff00,0,0x8067778,0};
static const Font back={source,bitmap,21,-2,0,0,0,0},pages={source,bitmap,14,1,0,0,0,0};
static const char names[][2]={"M","A","B","C","D","E","F","0","1","2","3","4","5","6","7","8","9"};
static void home(void*c,unsigned live,unsigned on){
 static const uint8_t cap[18][2]={{15,19},{17,14},{18,14},{17,14},{17,14},{18,13},
 {18,12},{18,12},{20,12},{18,12},{19,12},{19,12},{18,12},{18,12},{19,12},{18,12},{19,12},{6,38}};
 for(unsigned i=0;i<=ALL;i++){
  A a=bounds(i);
  unsigned mask=i==ALL?live:live&bit(i);
  int lit=mask && (mask&on)==mask;
  int color=lit?YELLOW:!mask && i!=ALL?GRAY:WHITE;
  if(lit||i==S->focus){
   int w=lit && i==S->focus?3:1;
   rect(c,a,lit?YELLOW:WHITE,8);rect(c,inset(a,w),SHADE,8-w);
  }else rect(c,a,SHADE,8);
  if(mask && i!=ALL)rect(c,(A){a.r-8,a.y+5,a.r-4,a.y+9},color,2);
  a.x+=cap[i][0];a.r=a.x+cap[i][1];a.y+=9;
  label(c,a,i==ALL?"ALL":names[i],color,TEXT24,1);
 }
 int en=U(0x20001570+U(0x200000d8))==1;
 uintptr_t f=en?TEXT24:(uintptr_t)&zh;
 for(unsigned i=INTER;i<=BACK;i++)tile(c,bounds(i),i);
 label(c,en?(A){14,139,57,162}:(A){18,141,53,160},en?"Inter":"闪灭",
       U(0x200000c9)!=1?GRAY:U(0x20000af3)?YELLOW:WHITE,f,2);
 label(c,en?(A){82,139,128,162}:(A){88,141,123,160},en?"Sync":"同步",WHITE,f,2);
 label(c,en?(A){171,139,222,162}:(A){179,141,214,160},en?"Level":"亮度",WHITE,f,1);
 label(c,en?(A){228,145,240,154}:(A){219,145,231,154},"\xee\x9a\xbe",WHITE,ARROW,1);
 label(c,(A){263,140,326,160},"\xee\x9a\x92",WHITE,(uintptr_t)&back,2);
}
static void row(void*c,unsigned i,unsigned mask,unsigned on){
 static const uint8_t left[]={5,7,7,7,7,7,7,8,9,7,8,8,7,8,8,8,8};
 static const uint8_t right[]={1,3,0,1,0,0,1,0,1,1,1,0};
 A a=bounds(i);
 tile(c,inset(a,1),i);
 int active=!!(mask&bit(i));
 int val=active?lamps_pct(i):0;
 if(S->focus==i && (S->edit||(S->drag&&S->pointer==i)))val=S->value;
 int color=active && (on&bit(i))?YELLOW:GRAY;
 int l=a.x+25,r=a.x+116,y=a.y+13;
 label(c,(A){a.x+left[i],a.y+6,l-1,a.b},names[i],color,TEXT17,1);
 rect(c,(A){l,y-1,r,y+1},TRACK,1);
 char buf[6],*t=buf;
 int v=i?val:(val+9)/10;
 if(val){
  int p=l+(val-10)*91/90;
  rect(c,(A){l,y-1,p,y+1},color,1);
  if(p<l+2)p=l+2;if(p>r-2)p=r-2;
  rect(c,(A){p-2,y-4,p+2,y+4},color,2);
  if(v>=100)*t++='1';
  if(v>=10)*t++='0'+v/10%10;
  *t++='0'+v%10;
  if(i)*t++='%';
 }else *t++='-';
 *t=0;
 label(c,(A){r+1,a.y+6,a.x+155+right[!v?11:i?10:v%10],a.b},buf,color,TEXT17,3);
}
static void scene(void*c){
 unsigned live=lamps_live(),on=lamps_mask();
 rect(c,(A){0,0,319,171},0,0);
 if(!S->page){home(c,live,on);return;}
 A a={0,0,158,30},b={161,0,319,30};
 tile(c,a,BACK);a.y=10;label(c,a,"\xee\x9a\xbf",WHITE,ARROW,2);
 tile(c,b,PAGE);b.y=8;label(c,b,S->half?"\xee\x9a\x95":"\xee\x9a\x94",WHITE,(uintptr_t)&pages,2);
 for(unsigned i=0;i<17;i++)if(visible(i))row(c,i,live,on);
}
void lamp3_draw(void*c){
 static const uint8_t fade[]={0,106,60,29};
 scene(c);
 if(S->frame)fill(c,(A){0,0,319,171},0,0,fade[S->frame]);
}
void lamp3_tick(void){
 if(!S->frame)return;
 uint32_t ms=NOW-S->changed;
 unsigned frame=ms<90 ? 1+ms/30 : 0;
 if(frame!=S->frame){S->frame=frame;modal_refresh();}
}
void lamp3_open(void){
 unsigned live=lamps_live();
 *S=(Lamp){.pointer=NONE,.focus=live?__builtin_ctz(live):SYNC};
}
static void action(unsigned i){
 if(!enabled(i))return;
 if(i==BACK && !S->page){modal_close();return;}
 if(i==BACK || i==PAGE || i==LEVEL){
  S->half=i==PAGE?!S->half:0;
  S->page=i!=BACK;S->focus=S->page?PAGE:LEVEL;
  S->edit=0;S->changed=NOW;S->frame=1;
 }else if(i==INTER){
  U(0x2000158c)=U(0x20000af3)=!U(0x20000af3);
 }else if(i==SYNC)lamps_sync();
 else if(!S->page)lamps_toggle(i);
 else {
  if(S->edit && S->drag)lamps_change(i,S->value);
  S->edit^=1;S->drag=0;S->value=lamps_pct(i);
 }
 modal_refresh();
}
static int hold(unsigned id,int down){
 if(!S->page && id<17 && !S->moved && NOW-S->start>=500){
  if(!S->solo && down && enabled(id)){lamps_solo(id);S->solo=1;modal_refresh();}
  if(!down && S->solo){lamps_solo(255);S->solo=0;modal_refresh();}
  return 1;
 }
 return 0;
}
void lamp3_encoder(int delta,int down){
 if(S->held)return;
 if(down||S->key){
  if(!S->key) {S->start=NOW;S->moved=0;}
  S->key=down;
  if(!hold(S->focus,down)&&!down)action(S->focus);
 }else if(delta){
  if(S->edit){
   S->value=limit((S->value?S->value:10)+delta*(S->focus?1:10));
   S->drag=1;
  }else{
   int n=mag(delta);if(n>25)n=25;
   while(n--){
    do S->focus=(S->focus+(delta>0?24:22))%23;
    while(!enabled(S->focus));
   }
  }
  modal_refresh();
 }
}
void lamp3_touch(int x,int y,int down){
 if(down && !S->held){
  if(S->solo){lamps_solo(255);S->solo=0;}
  unsigned i=hit(x,y);
  S->key=S->edit=S->drag=S->moved=0;
  S->x=x;S->y=y;S->start=NOW;S->held=1;S->pointer=i;
  if(enabled(i)){S->focus=i;if(i<17)S->initial=limit(lamps_pct(i));}
  modal_refresh();return;
 }
 if(!S->held)return;
 S->held=down;
 unsigned i=S->pointer;
 int dx=x-S->x,dy=y-S->y,ax=mag(dx),ay=mag(dy);
 if(!S->solo && (ax>=6 || ay>=6))S->moved=1;
 if(hold(i,down)){if(!down)S->pointer=NONE;return;}
 if(i==254)return;
 if(S->page && i<17 && S->x%160>=25 && S->x%160<=116){
  if(!S->drag) {
   if(ay>=6 && 2*ay>=3*ax)S->drag=2;
   else if(ax>=6 && ax>=ay+4)S->drag=1;
  }
  if(S->drag && enabled(i)){
   int v=limit(S->initial+(S->drag==2?-dy:dx)*90/48);
   S->value=i?v:(v+5)/10*10;
   if(!down){lamps_change(i,S->value);S->drag=0;S->pointer=NONE;}
   modal_refresh();
  }
 }else if(ay>=28 && 2*ay>=3*ax){
  S->pointer=254;
  if(dy>0)action(BACK);
  else if(!S->page)action(LEVEL);
  else if(S->half)action(PAGE);
  return;
 }else if(S->page && ax>=28 && ax>=ay){
  S->pointer=254;action(PAGE);return;
 }
 if(!down){
  S->pointer=NONE;
  if(ax<=8 && ay<=10 && hit(x,y)==i && (!S->page||i>=17))action(i);
  else modal_refresh();
 }
}
