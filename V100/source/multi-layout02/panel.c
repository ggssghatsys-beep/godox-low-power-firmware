#include <stdint.h>
#include <stddef.h>
#include "cfg.h"
#include "sc.h"
#define U(a) (*(volatile uint8_t*)(uintptr_t)(a))
#define WORD(a) (*(volatile uint32_t*)(uintptr_t)(a))
#define LEGACY 0x1000fe38u
#define S ((Panel*)0x1000fbc0u)
#define SCRATCH ((uint8_t*)0x1000fc70u)
#define LINK 3
#define PAIR 1
#define ZOOM 2
typedef struct { uint8_t p,n,h,z; } Pulse;
typedef struct {
 Pulse row[16]; uint16_t selected,live,dirty,channel;
 uint8_t sel,top,field,page,third,started,active,lock,member,drag,key,head,down,mode,rev,owner;
 int16_t x,y; unsigned tick; uint16_t *lcd;uint8_t menu;
} Panel;
_Static_assert(sizeof(Panel)<=0xb0 && 0xfc70+420<=0xfe18,"CCM reserve");
extern void tx_native(int,unsigned,unsigned),delay(unsigned),legacy_poll(unsigned),invalid(unsigned);
extern unsigned legacy_gate(void),get_mask(void),set_mask(unsigned),now(void);
extern const uint8_t *bitmap(void*,unsigned);
static int clamp(int x,int a,int b){return x<a?a:x>b?b:x;}
static int abs1(int n){return n<0?-n:n;}
static int multi(void){return U(ROLE)==3 && (U(CTRL)&3)==2;}
static unsigned ident(void){return U(ROLE+1)|(U(ROLE+3)<<8);}
extern unsigned child(unsigned,int);
static int grid(void){
 if(!multi() || U(SCREEN+7)!=5 || U(SCREEN+2) || !WORD(SCREEN+0x8c))return 0;
 unsigned tile=child(WORD(SCREEN+0x8c),11);
 return tile && WORD(tile+20)==(169u|128u<<16) && WORD(tile+24)==(310u|231u<<16);
}
static int visible(void){
 if(!multi() || U(SCREEN+7)!=1 || U(SCREEN+2) || !WORD(SCREEN+0x68))return 0;
 // The drawer's notification byte can stay latched after an upward swipe.
 unsigned obj=child(WORD(SCREEN+0x68),-1),attr=obj?WORD(obj+8):0;
 return attr && *(volatile int16_t*)(attr+18)==-360;
}
static const uint8_t focal[]={0,24,28,35,50,70,80,105,135,200};
static unsigned max_count(unsigned p,unsigned hz){
 static const uint8_t limits[]={1,2,3,4,5,7,9,10,11,14,19,59,100};
 unsigned i=0;while(i<12&&hz>limits[i])i++;
 return U(LIMIT+13*(clamp(p/10,2,7)-2)+i);
}
static void back(void);
#define LINK_ROWS 16
#define E ((LinkEdits*)((uint8_t*)S+offsetof(Panel,menu)+1))
#define EDIT_FIELD S->field
#define MEMBERS S->selected
#define ELIGIBLE S->live
#define ZOOM_MASK 65535u
#define HAS_ZOOM(i) 1
#define THIRDS S->third
#define CAP 100
#define BOUND clamp
#define LIMIT_N max_count
static char *num(char*,unsigned);
#define decimal num
static void write_row(int i,int p,int n,int h,int z){
 Pulse*r=S->row+i;
 if(r->p==p&&r->n==n&&r->h==h&&r->z==z)return;
 *r=(Pulse){p,n,h,z};S->dirty|=1u<<i;S->rev++;
}
#define store_row(i,a) write_row(i,(a).power,(a).count,(a).hz,(a).zoom)
#define read_row(i) ((LinkRow){S->row[i].p,S->row[i].n,S->row[i].h,S->row[i].z})
#include "../../../sony-zh/legacy/edit.h"
_Static_assert(offsetof(Panel,menu)+1+sizeof(LinkEdits)<=0xb0,"link snapshot");
static void open_link(void){
 zero_edits();S->page=LINK;S->field=1;S->selected=0;
 for(int i=0;i<16;i++)E->base[i]=read_row(i);
}
static void link_input(int x,int y){
 if(E->pane==PICK){
  if(y>=251){if(x<306)E->pane=VALUE;else select_members(0);}
  else{int k=clamp((y-18)/77,0,2)*6+clamp((x-8)/77,0,5);
   if(k==17)back();else if(k)select_members(S->selected^(1u<<(k-1)));}
 }else if(E->pane==PARAM){S->field=1+(x>=240)+2*(y>=180);E->pane=VALUE;}
 else if(y<80){if(x<105)back();else if(x<315)E->pane=PICK;else undo_edits();}
 else if(y<157)E->scope=x>=240;
 else if(y>=258)offset_edit(x<240?-1:1);
 else if(x<139)E->pane=PARAM;
 else if(x>=325)commit_scope();
}
void zero_pulses(void){for(unsigned i=0;i<sizeof(Panel);i++)U(0x1000fbc0+i)=0;}
static void init(void){
 if(S->started)return;
 S->live=get_mask();S->third=1;
 unsigned p=clamp(U(POWER),20,100),h=clamp(U(HZ),1,100),n=clamp(U(COUNT),1,max_count(p,h));
 for(int i=0;i<16;i++){Pulse*r=S->row+i;r->p=p;r->n=n;r->h=h;r->z=0;}
 S->started=1;
}
static void arm(void){S->dirty=65535;S->mode=1;S->channel=ident();S->active=1;}
static void abandon(void){back();S->page=S->field=S->down=S->key=S->active=S->menu=0;}
/* Suppress OEM shared power/count/rate and group zoom only during sender Multi.
   Our native adapter enters the original A9 writer at the busy test. */
void filter_old(int slot,unsigned cmd,unsigned val){
 if(multi() && (cmd==0xb1 || cmd==0xb2 || (cmd>=0xbd && cmd<=0xbf)))return;
 tx_native(slot,cmd,val);
}
static int eligible(void){return multi() && ident()==S->channel && !(U(0x20000035)&128);}
static void drain(int budget){
 if(S->lock)return;
 init();if(!S->active||S->channel!=ident()||U(LEGACY+6)!=1)arm();
 int head=clamp(U(HEAD)&15,1,9);
 if(S->head!=head){S->head=head;for(int i=0;i<16;i++)if(!S->row[i].z)S->dirty|=S->live&1u<<i;}
 S->lock=1;
 if(S->mode&&eligible()){
  tx_native(80,0xb1,2);delay(500);
  if(eligible() && U(LEGACY+6)==1 && (U(LEGACY+7)&1))S->mode=0;
 }
 while(budget-->0 && !S->mode && S->dirty && eligible()){
  int i=__builtin_ctz(S->dirty),bit=1<<i,slot=((i+10)&15)-10+SHIFT;
  Pulse q=S->row[i];int live=S->live&bit;unsigned rev=S->rev;
  unsigned char val[]={live?q.p:255,q.n,q.h,focal[q.z?q.z:head]};
  for(int j=0;j<(live?4:1);j++){
   if(!eligible())goto done;
   tx_native(slot,j==3?0xb2:0xbd+j,val[j]);delay(500);
  }
  if(eligible()&&S->rev==rev && U(LEGACY+10+((i+10)&15))==val[0])S->dirty&=~bit;
  else break;
 }
done:S->lock=0;
}
void service(unsigned full){
 if(!multi()){abandon();legacy_poll(full);return;}
 if(full)arm();drain(full?16:1);
}
unsigned gate(void){
 if(!multi()){abandon();return legacy_gate();}
 unsigned id=ident();drain(16);
 return eligible() && id==ident() && !S->lock && !S->mode && !S->dirty;
}
static void choose(int i){S->sel=i&15;S->top=clamp(S->top,clamp((int)S->sel-2,0,13),clamp(S->sel,0,13));}
static void toggle(void){S->dirty|=1u<<S->sel;S->live^=1u<<S->sel;set_mask(S->live);S->rev++;}
static void change(int d){
 if(S->page==LINK){offset_edit(d);return;}
 if(!S->field){choose(S->sel+d);return;}
 unsigned mask=S->live & (1u<<S->sel);
 for(int i=0;i<16;i++)if(mask>>i&1){
  Pulse*r=S->row+i;
  if(S->field==1){
   if(S->third){int k=clamp((r->p*3+5)/10-d,6,30);r->p=(k*10+1)/3;}
   else r->p=clamp(r->p-d,20,100);
  }else if(S->field==2)r->n=clamp(r->n+d,1,100);
  else if(S->field==3)r->h=clamp(r->h+d,1,100);
  else r->z=clamp(r->z+d,0,9);
  r->n=clamp(r->n,1,max_count(r->p,r->h));S->dirty|=1u<<i;
 }
 S->rev++;
}
static void back(void){if(S->page==LINK)undo_edits();S->page=S->field=0;}
static void confirm(void){if(S->page==LINK&&E->pane!=VALUE)E->pane=VALUE;else if(S->page||S->field)back();else toggle();}
static void long_key(void){
 if(S->page==PAIR)S->field=5-S->field;
 else if(S->page==LINK)S->field=S->field%4+1;
 else if(!S->page && (S->live>>S->sel&1)){S->field=(S->field+1)%5;}
}
static void tap(int x,int y){
 if(S->page==LINK){link_input(x,y);return;}
 if(y<42){
  if(x>=267 && x<392){if(S->page)back();else open_link();}
  else if(x>=58 && x<178)S->third^=1;
  return;
 }
 if(y>=302){
  if(x<160){if(S->live>>S->sel&1){S->page=ZOOM;S->field=4;}}
  else if(x<266 || x>=374)change(x<266?-1:1);
  else confirm();
  return;
 }
 if(S->page){if(S->page==PAIR)S->field=2+(x>=240);if(y<129||y>=215)change(y<129?-1:1);return;}
 int i=S->top+clamp((y-42)/86,0,2);
 if(x<48 && i==S->sel&&!S->field)toggle();
 choose(i);S->field=0;
 if(x>=48 && (S->live>>i&1)){
  if(x<270)S->field=1;
  else {S->page=PAIR;S->field=2+(x>=365);}
 }
}
static void touch(int x,int y,int down){
 if(!S->down){if(!down)return;S->down=1;S->drag=0;S->x=x;S->y=y;return;}
 int dx=x-S->x,dy=S->y-y;
 if(down){
  if(!S->drag && S->y>=42 && S->y<302){
   if(S->page==LINK){if(E->pane==VALUE && S->y>=157&&S->y<258&&S->x>=139&&S->x<325&&abs1(dx)>=18&&abs1(dx)>abs1(dy))S->drag=2;else if(abs1(dy)>32||abs1(dx)>32)S->drag=4;}
   else if(S->page){if(abs1(dy)>=18){S->drag=3;if(S->page==PAIR)S->field=2+(S->x>=240);}}
   else if(abs1(dy)>=32 && abs1(dy)>abs1(dx)){S->drag=1;S->field=0;}
   else if(S->x>=48&&S->x<270&&abs1(dx)>=14){choose(S->top+clamp((S->y-42)/86,0,2));S->field=1;S->drag=2;}
  }
  int v=S->drag==1?dy/42:S->drag==2?dx/14:S->drag==3?dy/18:0;
  if(v){if(S->drag==1){S->top=clamp(S->top+v,0,13);choose(clamp(S->sel+v,S->top,S->top+2));}else change(v);S->x=x;S->y=y;}
 }else {
  if(S->page==LINK&&S->drag!=2){
   if(abs1(dy)>48&&abs1(dy)>abs1(dx)){if(E->pane==PICK&&dy>0)E->pane=VALUE;else if(E->pane==VALUE&&dy<0)E->pane=PICK;}
   else if(abs1(dx)>48&&abs1(dx)>2*abs1(dy)){
    if(S->x>=448&&dx<0&&E->pane==PICK)E->pane=VALUE;
    if(S->x<32&&dx>0){if(E->pane==PICK)back();else E->pane=PICK;}
   }
  }
  if(!S->drag && abs1(dx)<18&&abs1(dy)<20)tap(S->x,S->y);S->down=0;}
}
typedef struct {int16_t x,y;uint32_t key,button;int16_t diff;uint8_t down,more;} Data;
extern unsigned old_read(unsigned,Data*);
unsigned read_input(unsigned device,Data*d){
 unsigned result=old_read(device,d);
 int g=grid();
 if(!g && S->menu){S->menu=0;back();S->down=S->key=S->owner=0;}
 if(g && !S->menu){
  if(device==WORD(GROUP-12)){
   if(!S->owner && d->down){S->x=d->x;S->y=d->y;S->owner=d->x>=169&&d->x<=310&&d->y>=128&&d->y<=231?3:2;}
   if(S->owner>=3){
    if(abs1(d->x-S->x)>15||abs1(d->y-S->y)>15)S->owner=4;
    if(!d->down){
     if(S->owner==3){init();S->down=S->key=0;S->menu=1;open_link();invalid(WORD(SCREEN+0x8c));}
     S->owner=0;
    }
    d->down=0;
   }else if(!d->down)S->owner=0;
  }
  return result;
 }
 if(!g && !visible()){S->owner=S->down=S->key=0;if(!multi())abandon();else if(U(SCREEN+7)!=1)back();return result;}
 init();int dirty=0;
 if(device==WORD(GROUP-8)){
  dirty=d->diff || d->down!=!!S->key;
  if(d->diff)change(clamp(d->diff,-100,100));
  if(d->down){if(!S->key){S->key=1;S->tick=now();}else if(S->key==1 && now()-S->tick>=500){long_key();S->key=2;dirty=1;}}
  else {if(S->key==1){if(now()-S->tick>=500)long_key();else confirm();}S->key=0;}
  d->diff=d->down=0;
 }else if(device==WORD(GROUP-12)){
  if(!S->owner&&d->down)S->owner=!g&&S->page!=LINK&&(d->x<13||d->y<10)?2:1;
  if(S->owner==1){int x=clamp(d->x,0,479),y=clamp(d->y,0,359);dirty=!d->down||!S->down||abs1(S->x-x)>=14||abs1(S->y-y)>=18;touch(x,y,d->down);d->down=0;if(!S->down)S->owner=0;}
  else if(!d->down)S->owner=0;
 }
 if(g && S->page!=LINK){S->menu=S->owner=S->key=S->down=0;dirty=1;}
 if(dirty)invalid(WORD(SCREEN+(g?0x8c:0x68)));return result;
}
/* The original 32 px face still uses its own Unicode lookup and metrics. */
static const uint8_t *unpack(const uint8_t *p){
 if(!p)return 0;
 uint8_t *d=SCRATCH;
 while(*p){unsigned k=*p++,n=k<128?k:k-125;if(n>420-(d-SCRATCH))return 0;
  if(k<128)while(n--)*d++=*p++;
  else {int gap=*p++;if(!gap || gap>d-SCRATCH)return 0;while(n--){*d=*(d-gap);d++;}}
 }
 return SCRATCH;
}
const uint8_t *decode(void*face,unsigned cp){return unpack(bitmap(face,cp));}
#define WHITE 0xffff
#define GREY 0xce59
#define DIM 0x7bef
#define ORANGE 0xfd00
#define FILL 0x2945
#define TILE 0x528a
static void rect(int x,int y,int w,int h,unsigned c){
 if(x<0||y<0||x+w>480||y+h>360||w<=0||h<=0)return;
 uint16_t *d=S->lcd+480*y+x;
 unsigned value=c|(c<<16);
 for(;h;h--,d+=480){int i=0;if(x&1)d[i++]=c;
  for(;i+8<=w;i+=8){uint32_t*t=(void*)(d+i);t[0]=t[1]=t[2]=t[3]=value;}
  for(;i<w;i++)d[i]=c;
 }
}
static void edge(int x,int y,int w,int h,unsigned c){rect(x,y,w,2,c);rect(x,y+h-2,w,2,c);rect(x,y,2,h,c);rect(x+w-2,y,2,h,c);}
static void cn(int x,int y,int start,int len,int scale,int c){
 int w=scale==2?32:22;x-=w*len/2;y-=w/2;
 if(x<0||y<0||x+w*len>480||y+w>360)return;
 for(int k=0;k<len;k++,x+=w){
  const uint8_t*p=unpack(sc_data+sc_idx[scale==2?26:start+k]);uint16_t*d=S->lcd+480*y+x;
  for(int j=0,a=0;j<w;j++,d+=480)for(int i=0;i<w;i++,a++){
   unsigned v=(p[a/4]>>(6-2*(a&3)))&3;
   if(v==3)d[i]=c;else if(v){v*=5;unsigned b=d[i],r=(((b&0xf81f)*(16-v)+(c&0xf81f)*v)>>4)&0xf81f;d[i]=r|((((b&2016)*(16-v)+(c&2016)*v)>>4)&2016);}
  }
 }
}
typedef struct {unsigned v;uint8_t w,h;int8_t x,y;} Glyph;
static int glyph(int x,int y,char ch,int sz,int c){
 int i=ch>='a'?ch-'a'+44:ch>='A'?ch-'A'+18:ch>='0'?ch-'0'+(sz==2?3:7):ch=='/'?6:ch=='.'?5:ch=='-'?4:ch=='+'?3:1;
 const Glyph *g=(const Glyph*)(sz==2?LARGE:sz?MED:SMALL)+i;
 const uint8_t *p=(const uint8_t*)(sz==2?LGBITS:sz?MEBITS:SMBITS)+(g->v&1048575);
 if(c>=0){x+=g->x;y+=(sz==2?18:sz?10:9)-g->h-g->y;
  if(x>=0&&y>=0&&x+g->w<=480&&y+g->h<=360){
   uint16_t *d=S->lcd+y*480+x;unsigned a=0;
   for(int j=0;j<g->h;j++,d+=480)for(int k=0;k<g->w;k++,a++){
    int v=(a&1)?p[a/2]&15:p[a/2]>>4;
    if(v==15)d[k]=c;else if(v){unsigned bg=d[k],rb=((c&0xf81f)*v+(bg&0xf81f)*(16-v))>>4;d[k]=(rb&0xf81f)|((((c&2016)*v+(bg&2016)*(16-v))>>4)&2016);}
   }
  }
 }
 return ((g->v>>20)+8)>>4;
}
static int text(int x,int y,const char*t,int sz,int c){int start=x;while(*t)x+=glyph(x,y,*t++,sz,c);return x-start;}
static void center(int x,int y,const char*t,int sz,int c){text(x-text(0,0,t,sz,-1)/2,y,t,sz,c);}
static char* num(char*t,unsigned n){if(n>=10)t=num(t,n/10);*t++='0'+n%10;*t=0;return t;}
static void number(int x,int y,int n,int s,int c){char t[6];num(t,n);center(x,y,t,s,c);}
static void power(int x,int y,int v,int c){
 int s=(v+9)/10,trim=s*10-v;char t[6],e[]="+0.0";e[3]+=trim;num(t,1<<s);
 int w=text(0,0,t,2,-1),left=text(0,0,"1/",0,-1)+3,right=trim?text(0,0,e,0,-1)+3:0;
 x-=(w+left+right)/2;text(x,y+8,"1/",0,c);x+=left;text(x,y,t,2,c);if(trim)text(x+w+3,y+8,e,0,c);
}
static void zoom(int x,int y,int z,int col){
 if(!z)cn(x,y,12,2,1,col);else{char t[10];char*p=num(t,focal[z]);*p++=' ';*p++='m';*p++='m';*p=0;center(x,y,t,0,col);}
}
static void badge(int x,int y,int i,int c){char t[2]={"ABCDEF0123456789"[i],0};center(x,y,t,1,c);}
static void title(void){
 rect(58,0,329,41,0);center(106,20,S->third?"1/3":"1/10",0,GREY);
 cn(210,20,S->page==LINK?2:0,2,1,WHITE);badge(256,20,S->sel,GREY);
 rect(288,3,88,34,FILL);cn(332,20,S->page?4:2,2,1,WHITE);
}
static void footer(void){
 rect(0,304,156,56,FILL);rect(162,304,318,56,FILL);
 {cn(30,317,10,2,1,DIM);zoom(83,340,S->row[S->sel].z,S->field==4?ORANGE:GREY);}
 rect(185,330,26,4,WHITE);rect(311,322,20,20,WHITE);rect(430,330,26,4,WHITE);rect(441,319,4,26,WHITE);
}
static void list(void){
 for(int j=0;j<3;j++){
  int y=42+j*86,i=S->top+j,on=(S->live>>i)&1,sel=i==S->sel;Pulse r=S->row[i];
  rect(0,y+2,46,78,TILE);rect(46,y+2,222,78,FILL);rect(272,y+2,208,78,FILL);
  badge(23,y+37,i,on?GREY:DIM);rect(16,y+61,14,4,on?(i%3==0?0xf800:i%3==1?0x07e0:0x555f):DIM);
  // Pinned Layout02. sony-zh/native_off.py replaces only this call with center(157,y+41,"OFF",1,DIM).
  if(!on)cn(157,y+41,14,1,2,DIM);
  else{
   power(157,y+41,r.p,sel&&S->field==1?ORANGE:WHITE);
   number(311,y+41,r.n,1,sel&&S->field==2?ORANGE:WHITE);rect(348,y+40,15,3,GREY);
   number(398,y+41,r.h,1,sel&&S->field==3?ORANGE:WHITE);center(448,y+42,"Hz",0,GREY);
   rect(46,y+72,(100-r.p)*215/80,8,sel&&S->field==1?ORANGE:0x39c7);
  }
  if(sel)edge(0,y,480,82,WHITE);
 }
}
static void detail(void){
 Pulse r=S->row[S->sel];
 for(int f=S->page==PAIR?2:4;f<=(S->page==PAIR?3:4);f++){
  int x=f==2?120:f==3?360:240,w=f==4?480:236,v=f==2?r.n:f==3?r.h:r.z;
  int max=f==2?max_count(r.p,r.h):f==3?100:9;
  rect(x-w/2,130,w,82,0x39c7);if(f==3){cn(x-w/2+18,147,0,1,1,GREY);cn(x-w/2+40,147,7,1,1,GREY);}else cn(x-w/2+31,147,f==2?8:10,2,1,GREY);
  for(int j=-1;j<2;j++)if(v+j>=(f!=4)&&v+j<=max){int c=j?DIM:S->field==f?ORANGE:WHITE,y=171+j*83;
   if(f==4)zoom(x,y,v+j,c);else{number(x-10,y,v+j,j?1:2,c);if(f==3)center(x+66,y+6,"Hz",0,c);}
  }
 }
}
static void field_name(int x,int y,int f,int c){
 if(f==3){cn(x-11,y,0,1,1,c);cn(x+11,y,7,1,1,c);}
 else cn(x,y,f==1?6:f==2?8:10,2,1,c);
}
static void link_grid(void){
 char buf[12];rect(0,0,480,360,0);
 if(E->pane==PICK){
  for(int j=0;j<18;j++){
   int x=12+j%6*77,y=23+j/6*77;
   rect(x,y,71,69,FILL);
   if(!j){center(x+36,y+34,"M",1,DIM);continue;}
   if(j==17){cn(x+36,y+34,4,2,1,WHITE);continue;}
   unsigned bit=1u<<(j-1);int on=S->selected&bit,live=S->live&bit;
   if(on)edge(x,y,71,69,ORANGE);
   badge(x+36,y+34,j-1,!live?DIM:on?ORANGE:WHITE);
   if(live)rect(x+54,y+9,8,8,on?ORANGE:WHITE);
  }
  rect(12,265,299,69,FILL);field_name(162,299,S->field,WHITE);
  rect(319,265,149,69,FILL);cn(394,299,16,2,1,S->selected?WHITE:DIM);
 }else if(E->pane==PARAM){
  for(int i=0;i<4;i++){int x=12+i%2*232,y=12+i/2*172,on=i+1==S->field;
   rect(x,y,224,164,FILL);if(on)edge(x,y,224,164,ORANGE);field_name(x+112,y+82,i+1,on?ORANGE:WHITE);}
 }else{
  int s=E->scope,ok=enabled_field();
  rect(12,18,87,56,FILL);cn(55,46,4,2,1,WHITE);
  rect(107,18,202,56,FILL);cn(198,46,18,2,1,WHITE);
  for(int j=0;j<7;j++)rect(236-j,41+j,3+j*2,1,WHITE);
  rect(317,18,151,56,FILL);cn(392,46,20,2,1,pending(0)||pending(1)?WHITE:DIM);
  for(int j=0;j<2;j++){
   int x=12+j*232;rect(x,87,224,62,FILL);edge(x,87,224,62,s==j?ORANGE:TILE);
   cn(x+112,118,j?18:22,2,1,s==j?ORANGE:GREY);
   rect(x,266,224,70,FILL);rect(x+98,299,28,5,ok?WHITE:DIM);if(j)rect(x+110,288,5,27,ok?WHITE:DIM);
  }
  rect(12,174,124,62,FILL);field_name(74,205,S->field,WHITE);
  center(230,205,ok?edit_text(buf):"--",1,ok?WHITE:DIM);
  rect(329,174,139,62,FILL);cn(399,205,24,2,1,pending(s)?WHITE:DIM);
 }
}
typedef void (*Flush)(void*,const int16_t*,uint16_t*);
void display(void*driver,const int16_t*a,uint16_t*p,Flush flush){
 if(p && !a[0] && !a[1] && a[2]==479 && a[3]==359){
  int g=grid();
  if(!g && S->menu){S->menu=S->owner=S->down=S->key=0;back();}
  if(g && !S->menu){
   // Recover the original antialiased caption from the disabled foreground ramp.
   for(int y=156;y<204;y++)for(int x=190;x<290;x++){
    uint16_t *pixel=p+y*480+x;int v=clamp(((*pixel>>11)-7)*5+7,7,31);if(v>7)*pixel=v*2113+(v>=16?32:0);
   }
  }else if(g||visible()){
   init();S->lcd=p;if(g)rect(0,0,480,41,0);rect(0,41,480,319,0);if(S->page==LINK)link_grid();else{title();footer();if(!S->page)list();else detail();}
  }
 }
 flush(driver,a,p);
}
