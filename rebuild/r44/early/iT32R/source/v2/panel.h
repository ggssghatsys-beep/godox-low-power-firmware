/* A modal drawn on the R's existing LVGL top layer. No new heap objects. */
enum { DUPLEX=1, LAMPS, LEVEL_A, LEVEL_B, FIELDS };
#define P R2
static unsigned r2_fields(void){return P->fields;}
static void r2_init(void){
    zero_bytes((uint8_t *)P,sizeof(*P));
    model_rf_init();
    journal_load();
    int ok=P->saved[39]==PRESET_VALID_MAGIC;
    ttl_set(ok?P->saved[0]:1);
    P->fields=ok && P->saved[1] && P->saved[1]<8 ? P->saved[1] : 3;
}
static unsigned r2_context(void){
    return 0x80000000u | MEM8(0x20000829) | MEM8(0x2000082b)<<8 |
        MEM8(0x200000bc)<<16 | (MEM8(0x200000c9)&1)<<24;
}
static int r2_master(void){return master() && MEM8(0x20000828)==3 && MEM8(0x200000c9)<=1;}
static void r2_sync(void){
    uint32_t ctx=r2_context();
    if(ctx!=P->ctx){
        P->ctx=ctx;
        model_rf_init();
        P->mask=0;
        uint32_t last;
        copy_bytes((uint8_t*)&last,P->saved+4,4);
        for(unsigned i=1;i<=16;i++){
            unsigned v=last==ctx?P->saved[7+i]:0;
            P->pct[i]=(v>=10 && v<=100)?v:100;
        }
        P->dirty=0;
    }
    if(!P->solo)P->mask=(P->mask&~1U)|model_rf_local();
}
static int r2_save(unsigned bits,unsigned fields){
    uint8_t buf[40];
    copy_bytes(buf,P->saved,40);
    buf[0]=bits;
    buf[1]=fields;
    if(P->dirty && P->ctx==r2_context()){
        copy_bytes(buf+4,(const uint8_t*)&P->ctx,4);
        copy_bytes(buf+8,P->pct+1,16);
    }
    buf[39]=PRESET_VALID_MAGIC;
    unsigned diff=0;
    for(unsigned i=0;i<40;i++) diff|=buf[i]^P->saved[i];
    P->error=diff && storage_commit(8,buf,0);
    if(P->error)return 0;
    copy_bytes(P->saved,buf,40);
    P->dirty=0;P->fields=fields;
    ttl_set(bits);
    return 1;
}
static unsigned r2_mask(void){r2_sync();return P->mask;}
static unsigned r2_available(void){
    unsigned mask=MEM8(0x200000c9)?1:0;
    for(unsigned g=1;g<=16;g++)if(group_active(g-1))mask|=1u<<g;
    return mask;
}
static void r2_send(unsigned mask,unsigned affected,int preview){
    for(unsigned g=0;g<=16;g++)if((affected>>g)&1){
        unsigned on=mask>>g&1;
        if(!g && preview)model_rf_preview(on);
        else model_rf_set(g,on,on?P->pct[g]:0);
    }
}
static void r2_apply(unsigned mask){
    if(!r2_master())return;
    r2_sync();
    unsigned live=r2_available();
    r2_send(mask&live,live|P->mask,0);
    P->mask=mask&live;
}
static void r2_restore(void){
    if(P->solo){
        P->solo=0;
        if(r2_master() && P->ctx==r2_context())r2_send(P->mask,r2_available()|P->mask,1);
        else {model_rf_preview(P->mask&1);model_rf_init();}
    }
}
static void r2_open(unsigned page){
    r2_restore();
    P->ask=P->notice=P->error=0;P->page=page;P->focus=0;P->edit=0;P->down=P->key=P->drag=0;
    P->scene=MEM8(0x20000be7);
    STATE->pressed=0;
    if(page==DUPLEX)P->focus=(ttl_get()&1)?2:0;
    if(page==LAMPS){
        r2_sync();
        unsigned mask=r2_available();
        if(mask)P->focus=__builtin_ctz(mask);
    }
    invalidate(top_layer());
}
static int r2_live(void){
    if(!P->page)return 0;
    if(P->scene!=MEM8(0x20000be7) || (P->page>=LAMPS && (!r2_master() || (P->page!=FIELDS && P->ctx!=r2_context())))){
        r2_restore();P->page=P->key=P->down=0;return 0;
    }
    return 1;
}
static int r2_back(void){
    if(!r2_live())return 0;
    r2_restore();
    if(P->error && P->dirty)P->dirty=0;
    if(P->dirty && !r2_save(ttl_get(),P->fields)){invalidate(top_layer());return 1;}
    unsigned next=P->page==FIELDS?(STATE->page==STEP?DUPLEX:0):
        P->page==LEVEL_A || P->page==LEVEL_B?LAMPS:
        P->page==LAMPS && STATE->page==STEP?DUPLEX:0;
    P->error=0;
    r2_open(next);
    return 1;
}
static unsigned r2_count(void){
    return P->page==DUPLEX?(r2_master()?7:5):P->page==LAMPS?21:10;
}
static Area r2_box(unsigned i){
    int x,y;
    if(P->page==DUPLEX && i<4){
        x=3+160*(i&1);y=31+48*(i>>1);
        return (Area){x,y,x+152,y+43};
    }
    if(P->page==LAMPS && i<18)return link_btn_bounds(i);
    if(P->page==FIELDS){
        if(i<2){x=i?242:3;return (Area){x,3,x+74,39};}
        if(i<=4){x=3+(i-2)*106;return (Area){x,44,x+101,82};}
        if(i<=6){x=3+(i-5)*160;return (Area){x,87,x+153,128};}
        x=3+(i-7)*106;return (Area){x,133,x+101,168};
    }
    if((P->page==LEVEL_A || P->page==LEVEL_B) && i<8){
        x=5+(i/4)*162;y=3+(i%4)*32;
        return (Area){x,y,x+147,y+28};
    }
    unsigned n=P->page==LAMPS || (P->page==DUPLEX && r2_master())?3:P->page==FIELDS||P->page==DUPLEX?1:2;
    int w=320/n;
    x=3+w*(int)(i+n-r2_count());
    return (Area){x,133,x+w-7,168};
}
static unsigned r2_group(unsigned i){return i+1+(P->page==LEVEL_B?8:0);}
static void r2_cell(void *ctx,unsigned i,const char *name,int sel,int enabled){
    Area a=r2_box(i);
    if(P->focus==i){
        fill(ctx,a,YELLOW,7);a.x1+=2;a.x2-=2;a.y1+=2;a.y2-=2;
    }
    fill(ctx,a,sel?0x39a4:SHADE,6);
    a.y1+=(a.y2-a.y1-21)/2;
    label(ctx,a,name,enabled?(sel?YELLOW:WHITE):GRAY);
}
#include "slots.h"
int r2_lamp_card(void){
    if(!r2_master() || STATE->page!=POWER)return 0;
    r2_open(LAMPS);return 1;
}
static int r2_draw(void *obj,void *ctx){
    if(!r2_live() || obj!=top_layer())return 0;
    static const char *const names[]={"M","A","B","C","D","E","F","0","1","2","3","4","5","6","7","8","9","All"};
    unsigned n=r2_count(),live=r2_available();
    fill(ctx,(Area){0,0,319,171},0,0);
    if(P->page==DUPLEX){
        static const char *const items[]={"Godox","Godox","Auto","Direct EV","Lamp","Preset"};
        label(ctx,(Area){0,3,159,29},P->error?"Error":"TTL RX",P->error?0xf800:WHITE);
        label(ctx,(Area){160,3,319,29},"TTL TX",WHITE);
        for(unsigned i=0;i<n-1;i++)r2_cell(ctx,i,items[i],i<4 && ((ttl_get()>>(i&1))&1)==(i>>1),1);
    }else if(P->page==FIELDS){
        r2_slots_draw(ctx);
    }else if(P->page==LAMPS){
        unsigned mask=P->solo?1u<<P->hit:P->mask;
        for(unsigned i=0;i<18;i++)r2_cell(ctx,i,names[i],i==17?live && (mask&live)==live:(mask>>i)&1,i==17 || ((live|mask)>>i&1));
        r2_cell(ctx,18,"Level",0,1);
        r2_cell(ctx,19,"Sync",0,1);
    }else{
        for(unsigned i=0;i<8;i++){
            unsigned g=r2_group(i),v=P->pct[g];
            int on=(P->mask&live)>>g&1;
            Area a=r2_box(i);
            if(i==P->focus){fill(ctx,a,YELLOW,6);a.x1+=2;a.x2-=2;a.y1+=2;a.y2-=2;}
            fill(ctx,a,SHADE,4);
            if(on)fill(ctx,(Area){a.x1,a.y1,a.x1+(a.x2-a.x1)*v/100,a.y2},P->edit&&P->focus==i?0x8b00:0x340c,4);
            char val[5]={'1','0'+v/10%10,'0'+v%10,'%',0};
            a.y1+=(a.y2-a.y1-21)/2;
            label(ctx,(Area){a.x1,a.y1,a.x1+32,a.y2},names[g],on?WHITE:GRAY);
            label(ctx,(Area){a.x1+35,a.y1,a.x2,a.y2},on?val+(v<100):"OFF",on?WHITE:GRAY);
        }
        r2_cell(ctx,8,P->page==LEVEL_A?"1 / 2":"2 / 2",0,1);
    }
    r2_cell(ctx,n-1,P->error&&P->dirty?"Exit":"Back",P->error,1);
    return 1;
}
static void r2_change(unsigned g,int v){
    if(!((r2_available()&P->mask)>>g&1))return;
    v=bound(v,10,100);
    if(P->pct[g]!=v){
        P->pct[g]=v;P->dirty=1;
        model_rf_set(g,1,v);
        invalidate(top_layer());
    }
}
static void r2_switch(void){r2_open(P->page==LEVEL_A?LEVEL_B:LEVEL_A);}
static void r2_action(unsigned i){
    unsigned n=r2_count();
    if(i>=n)return;
    P->focus=i;
    if(i==n-1){r2_back();return;}
    if(P->page==DUPLEX){
        if(i>=4)r2_open(i==4?LAMPS:FIELDS);
        else{
            unsigned m=1u<<(i&1),v=(ttl_get()&~m)|(i<2?0:m);
            if(v!=ttl_get()||P->error)r2_save(v,P->fields);
        }
    }else if(P->page==FIELDS){
        r2_slots_action(i);
    }else if(P->page==LAMPS){
        unsigned available=r2_available(),bit=1u<<i;
        if(i==18)r2_open(LEVEL_A);
        else if(i==19){
            for(unsigned g=1;g<=16;g++)if(((P->mask|available)>>g)&1){
                unsigned on=(P->mask&available)>>g&1;
                model_rf_set(g,on,0);
                if(on)model_rf_set(g,1,P->pct[g]);
            }
            P->mask&=available;
        }
        else if(i==17)r2_apply((P->mask&available)==available?0:available);
        else if(bit&(available|P->mask)){
            P->mask^=bit;
            r2_send(P->mask,bit,0);
        }
    }else if(i==8)r2_switch();
    else P->edit^=1;
    invalidate(top_layer());
}
static void r2_hold(void){
    if(P->page==LAMPS && P->hit<17 && !P->solo && !P->drag && lv_tick_get()-P->started>=500){
        unsigned bit=1u<<P->hit,live=r2_available();
        if(bit&live){
            P->solo=1;r2_send(bit,live|P->mask,1);
            invalidate(top_layer());
        }
    }
}
static unsigned r2_hit(int x,int y){
    for(unsigned i=0;i<r2_count();i++)if(in_area(r2_box(i),x,y))return i;
    return 255;
}
static int r2_touch(int x,int y,int down){
    if(!r2_live())return 0;
    if(P->key)return 1;
    if(!P->down){
        if(down){
            P->down=1;P->x=x;P->y=y;P->drag=0;
            P->started=lv_tick_get();
            P->hit=r2_hit(x,y);
            if(P->hit!=255)P->focus=P->hit;
            if((P->page==LEVEL_A || P->page==LEVEL_B)&&P->hit<8)P->local=P->pct[r2_group(P->hit)];
            invalidate(top_layer());
        }
        return 1;
    }
    int dx=x-P->x,dy=P->y-y;
    if(magnitude(dx)>8||magnitude(dy)>8)P->drag=1;
    int level=P->page==LEVEL_A || P->page==LEVEL_B;
    if(level && P->hit<8 && P->drag)r2_change(r2_group(P->hit),P->local+(magnitude(dx)>magnitude(dy)?dx:dy));
    if(down){r2_hold();return 1;}
    P->down=0;
    r2_hold();
    if(P->solo)r2_restore();
    else if(P->drag){
        if(P->page==LAMPS && dy>30)r2_open(LEVEL_A);
        else if(level && P->hit>=8){
            if(magnitude(dx)>35)r2_switch();
            else if(dy< -25 || (P->page==LEVEL_B && dy>25))r2_back();
        }
    }else if(P->hit==r2_hit(x,y))r2_action(P->hit);
    P->drag=0;
    invalidate(top_layer());return 1;
}
static int r2_encoder(void *driver,void *data){
    if(!r2_live())return 0;
    int d=*(volatile int*)0x20000094;
    read_encoder_sample(driver,data,1);
    uint8_t *level=(uint8_t*)data+14;
    int down=*level!=0;*level=0;
    if(P->down)return 1;
    if(d && !P->key){
        if(P->edit && P->focus<8 && (P->page==LEVEL_A || P->page==LEVEL_B)){
            unsigned g=r2_group(P->focus);r2_change(g,P->pct[g]+d);
        }else{
            int n=r2_count();P->focus=(P->focus+n+d%n)%n;
        }
        invalidate(top_layer());
    }
    if(down){
        if(!P->key){P->key=1;P->drag=0;P->started=lv_tick_get();P->hit=P->focus;}
        r2_hold();
    }else if(P->key){
        P->key=0;
        r2_hold();
        if(P->solo){r2_restore();invalidate(top_layer());}
        else r2_action(P->hit);
    }
    return 1;
}
#undef P
