#include <stdint.h>
/* Keeps native glyph lookup, dimensions, advance and alpha. A glyph is consumed
   immediately by the foreground LVGL software renderer. */
const uint8_t *glyph_read(const void *font,uint32_t cp){
    const uint8_t *p=((const uint8_t*(*)(const void*,uint32_t))0x08047921)(font,cp);
    if(!p)return 0;
    uint8_t *base=(void*)0x1000f720u,*d=base;
    while(*p){
        unsigned code=*p++;
        unsigned n=code<128?code:code-125;
        if(n>480-(unsigned)(d-base))return 0;
        if(code<128){while(n--)*d++=*p++;}
        else{
            unsigned gap=*p++;
            if(!gap||gap>(unsigned)(d-base))return 0;
            while(n--){*d=*(d-gap);d++;}
        }
    }
    return base;
}
