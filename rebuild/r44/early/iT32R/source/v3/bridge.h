#include "r2.h"
#define R3_LAMP 0x53540320u
#define R3_SLOT(i) ((uint8_t*)(0x1000fa00u+24*(i)))
#define R3_STAGE R3_SLOT(8)
#define R3_CARD (*(void* volatile*)0x1000fae0)
#define R3_INTENT (*(volatile unsigned*)0x1000fae4)
#define R3_ENTER (*(volatile uint8_t*)0x1000fae8)
#define R3_BOOK (*(volatile uint8_t*)0x1000fae9)
#define R3_HELD (*(volatile uint8_t*)0x1000faea)
enum { DUPLEX=1,LAMPS=2,FIELDS=5 };
extern void ttl3_open(void),ttl3_draw(void*),ttl3_touch(int,int,int),ttl3_encoder(int,int);
extern void pre3_open(void),pre3_draw(void*),pre3_touch(int,int,int),pre3_encoder(int,int);
extern unsigned pre3_bookmark(void);
extern void lamp3_tick(void),lamp3_open(void),lamp3_draw(void*),lamp3_touch(int,int,int),lamp3_encoder(int,int);
extern int chord_read(void*,void*);
extern const char ttl3_font[],r3_preset_font[];
static void r3_refresh_preset(void),r3_snapshot(void),r3_recall(unsigned,unsigned,unsigned);
void modal_refresh(void),modal_close(void);
static void r3_ttl_enter(void* e);

#define MARK (*(void* volatile*)0x1000faf0)
#define MARK_ROOT (*(void* volatile*)0x1000faf4)
extern const char r3_role_font[];
static void r3_mark(void*),r3_unmark(void);

#define MARK_EXT (*(uint8_t* volatile*)0x1000faf8)

#define R3_STEP PTR(0x1000fb54)
