#include "ui.h"
#include "state.h"
#include "entry.h"
extern void original_scene(void), make_card(Obj,int,int),align_obj(Obj,int,int,int),bg(Obj,unsigned,unsigned),font(Obj,unsigned,unsigned),text(Obj,const char*), info_click(uint8_t*);
extern Obj new_tile(Obj,int,int,int,int,int,int);
extern void del_obj(Obj),prev_touch(void*),prev_encoder(void*,void*),raw_encoder(void*,void*),stock_brand(void);
extern int ttl_save(unsigned);
#define LIST U32(0x20000cd4)
#define GROUP U32(0x20001058)
#define MODE U8(0x200000bc)
#define A(x,y,r,b) ((Area){x,y,r,b})
static const uintptr_t face=0x0806ac48;
static int blocked(void){return U8(0x20000b86)||U8(0x20000b70)||U8(0x20000ab7)||(U8(0x2000009d)&16);}
static void paint_box(void *ctx,Area a,unsigned color,int radius){ fill_rect(ctx,&a,color,radius,255,false); }
extern const char ttl_font[];
static int english(void){return U8(0x2000152c+U8(0x200000d8))==1;}
static void caption(void *ctx,Area a,const char *s,unsigned color,uintptr_t typeface){
 union {uint32_t w[8];uint16_t h[16];uint8_t b[32];} d;
 label_init(&d); d.w[0]=typeface; d.h[6]=color;d.b[28]=2;
 a.y1+=(a.y2-a.y1+1-*(const int16_t*)(typeface+8))/2;
 label_draw(ctx,&d,&a,s,0);
}
enum { BACK = 4 };
static Area option_box(int col,int row){
 int x=10+154*col, y=65+51*row;
 return A(x,y,x+145,y+43);
}
static void draw(void *ctx){
 int en=english(); uintptr_t f=en?face:(uintptr_t)ttl_font;
 paint_box(ctx,A(0,0,319,171),0x1082,0);
 caption(ctx,A(4,1,52,33),"\xee\x9a\x92",TTL->focus==BACK?0xfea0:0xffff,0x08087910);
 caption(ctx,A(54,1,265,33),TTL->failed?"Save failed":en?"TTL Protocol":"TTL协议",0xffff,TTL->failed?face:f);
 for(int col=0;col<2;++col){
  Area a=option_box(col,0); a.y1=34; a.y2=62;
  caption(ctx,a,col?(en?"Transmit":"发射"):(en?"Receive":"接收"),0xffff,f);
  for(int row=0;row<2;++row){
   a=option_box(col,row); int selected=(col?TTL->tx:TTL->mode)==row;
   paint_box(ctx,a,TTL->focus==2*col+row?0xfea0:0x4a69,6);
   inset_area(&a,2);paint_box(ctx,a,selected?0x3983:0x2125,4);
   const char *label=col?(row?(en?"Direct EV":"精准线性协议"):(en?"Stock":"原厂协议"))
                        :(row?(en?"Auto":"自动跟随"):(en?"Stock only":"仅原厂"));
   caption(ctx,a,label,selected?0xfea0:0xffff,f);
  }
 }
}
static void page_event(uint8_t *e){
 if(*(Obj*)e!=TTL->page || *(Obj*)(e+4)!=TTL->page)return;
 if((e[8]&127)==22 && *(void**)(e+16)) draw(*(void**)(e+16));
 if((e[8]&127)==33){TTL->page=0;TTL->pressed=TTL->contact=0;}
}
static void open_page(uint8_t *e){
 (void)e;if(TTL->page||U8(0x20000be3)!=3||U8(0x20000bde)||blocked())return;
 Obj parent=screen_active(0);if(!parent)return;
 Obj p=new_tile(parent,0,0,0,320,172,1);if(!p)return;
 if(!register_event(p,page_event,0,0)){del_obj(p);return;}
 TTL->page=p;TTL->focus=TTL->mode;TTL->pressed=TTL->contact=TTL->failed=0;
 flag_clear(p,0x414);invalidate_obj(p);
}
static void carousel_title(uint8_t *e){
 if(!TTL->card||TTL->page||*(Obj*)e!=*(Obj*)(e+4))return;
 const Area *a=(const Area*)(TTL->card+20);
 int center=a->x1+a->x2;
 if(center<275||center>363)return;
 void *ctx=*(void**)(e+16);
 if(!ctx)return;
 paint_box(ctx,A(2,123,317,159),0,0);
 caption(ctx,A(2,123,317,159),english()?"TTL Protocol":"TTL协议",0xffff,english()?face:(uintptr_t)ttl_font);
}
static unsigned card(Obj list,unsigned index,const char *s,unsigned f,void (*cb)(uint8_t*)){
 make_card(list,64,64);Obj item=U32(0x20000ccc),label=U32(0x20000cd0);if(!item||!label)return 0;
 bg(item,0x18c3,0);font(label,f,0);text(label,s);align_obj(label,9,0,0);align_obj(item,7,128+118*index,0);
 register_event(item,cb,4,0);if(GROUP)group_add(GROUP,item);return item;
}
void construct(void){
 original_scene();TTL->card=0;
 Obj list=LIST;if(!list)return;unsigned n=child_count(list);if(n<2)return;
 Obj spacer=child_at(list,n-1);if(!spacer)return;
 --n;
 TTL->card=card(list,n-1,"TTL",face,open_page);
 if(U8(0x20000a23)==1){
  static const uint8_t order[]={6,0,1,3,2,4,5};unsigned m=MODE;
  const char *glyph=(const char*)(0x0803b4b0+4*(m>=1&&m<=7?order[m-1]:6));
  card(list,n++,glyph,0x0808463c,info_click);
 }
 align_obj(spacer,7,128+n*118,0);
 register_event(U32(0x20000c30),carousel_title,25,0);
}
static void choose(unsigned choice){
 if(choice==BACK){del_obj(TTL->page);return;}
 TTL->focus=choice;TTL->failed=0;
 unsigned rx=choice<2?choice:TTL->mode;
 unsigned tx=choice>=2?choice-2:TTL->tx;
 if(rx!=TTL->mode||tx!=TTL->tx){
  if(ttl_save(rx|(tx<<1))) TTL->failed=1;
  else {unsigned mask;
   __asm volatile("mrs %0, primask\n cpsid i":"=r"(mask)::"memory");
   if(rx!=TTL->mode) stock_brand();
   TTL->mode=rx; TTL->tx=tx;
   __asm volatile("msr primask, %0"::"r"(mask):"memory");
  }
 }
 invalidate_obj(TTL->page);
}
static int target(int x,int y){
 if(x>=0&&x<54&&y>=0&&y<=33)return BACK;
 for(int i=0;i<4;i++){
  Area a=option_box(i/2,i%2);
  if(x>=a.x1&&x<=a.x2&&y>=a.y1&&y<=a.y2)return i;
 }
 return -1;
}
void touch(void *data){
 if(!TTL->page){prev_touch(data);return;}
 uint8_t *pd=(uint8_t*)data+14;int down=*pd;*pd=0;
 if(blocked()){TTL->contact=0;return;}
 int x=((int16_t*)data)[0],y=((int16_t*)data)[1];
 if(down&&!TTL->contact){TTL->x=x;TTL->y=y;TTL->contact=1;}
 if(TTL->contact && (x-TTL->x>12||TTL->x-x>12||y-TTL->y>12||TTL->y-y>12))TTL->contact=2;
 if(!down){int t=target(x,y);if(TTL->contact==1&&t>=0&&t==target(TTL->x,TTL->y))choose(t);TTL->contact=0;}
}
void encoder(void *driver,void *data){
 if(preset_entry_owns_encoder()||blocked()){TTL->pressed=0;prev_encoder(driver,data);return;}
 int delta=(int32_t)U32(0x20000094);
 if(!TTL->page && (U8(0x20000be3)!=3||!TTL->card||!GROUP||group_focused(GROUP)!=TTL->card||delta)){TTL->pressed=0;prev_encoder(driver,data);return;}
 U32(0x20000094)=0;raw_encoder(driver,data);uint8_t *level=(uint8_t*)data+14;
 int down=*level;*level=0;((int16_t*)data)[6]=0;
 if(TTL->page&&delta){TTL->focus=(TTL->focus+(delta>0?1:4))%5;invalidate_obj(TTL->page);}
 if(!down&&TTL->pressed){if(TTL->page)choose(TTL->focus);else open_page(0);}TTL->pressed=down;
}
