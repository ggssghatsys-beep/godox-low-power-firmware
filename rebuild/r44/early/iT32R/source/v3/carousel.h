/* Reuse the release carousel and original R card constructor. */
static void *r3_card(void *list,int index,const char *s,unsigned font,void (*cb)(void*)){
    NATIVE(void (*)(void*,int,int),0x08056ff8)(list,64,64);
    void *item=PTR(0x20000ccc),*caption=PTR(0x20000cd0);
    if(!caption || !item)return NULL;
    lv_obj_set_bg_color(item,0x18c3,0);
    lv_obj_set_text_font(caption,font);
    lv_label_set_text(caption,s);
    lv_obj_align(caption,9,0,0);
    lv_obj_align(item,7,128+index*118,0);
    NATIVE(void (*)(void*,void(*)(void*),unsigned,void*),0x0804b678)(item,cb,4,NULL);
    if(PTR(0x20001054))NATIVE(void (*)(void*,void*),0x080482b8)(PTR(0x20001054),item);
    return item;
}
void scene3_construct_hook(void){
    R3_CARD=NULL;R3_ENTER=0;
    NATIVE(void (*)(void),0x0805cf90)();
    void *list=PTR(0x20000cd4);
    unsigned n=lv_obj_get_child_cnt(list);
    if(n<2)return;
    void *spacer=lv_obj_get_child(list,--n);
    if(!spacer)return;
    R3_CARD=r3_card(list,n++,"TTL",0x0806a9d0,r3_ttl_enter);
    if(MEM8(0x20000a23)==1){
        static const uint8_t order[]={6,0,1,3,2,4,5};
        unsigned m=MEM8(0x200000bc);
        r3_card(list,n++,(const char*)(0x0803b468+4*(m>=1&&m<=7?order[m-1]:6)),0x080842b0,scene3_info_cb);
    }
    lv_obj_align(spacer,7,128+n*118,0);
}
static int r3_card_title(void *ctx){
    void *item=R3_CARD;
    if(!lv_obj_is_valid(item))return 0;
    const Area *a=(const Area*)((uint8_t*)item+20);
    if(magnitude(a->x1+a->x2-319)>44)return 0;
    int en=MEM8(0x20001570+MEM8(0x200000d8))==1;
    Area title={2,123,317,159};
    fill(ctx,title,0,0);
    uintptr_t f=en?0x0806a9d0:(uintptr_t)ttl3_font;
    title.y1+=(37-*(const int16_t*)(f+8))/2;
    label_font(ctx,title,en?"TTL Protocol":"TTL协议",WHITE,f);
    return 1;
}
