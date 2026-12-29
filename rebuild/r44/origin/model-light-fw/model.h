#include <stdint.h>
#include <stddef.h>
#define R8(a) (*(volatile uint8_t *)(uintptr_t)(a))
#define R16(a) (*(volatile uint16_t *)(uintptr_t)(a))
#define R32(a) (*(volatile uint32_t *)(uintptr_t)(a))
#define FN(a,t) ((t)(uintptr_t)((a)|1))
#define ROOT R32(0x20000c3c)
#define LOCAL_ON R8(0x20000ae8)
#define LOCAL_LEVEL R8(0x20000ae9)
#define INTER R8(0x20000af1)
enum { HOME, LEVELS };
enum { ALL = 17, INTER_KEY, SYNC_KEY, LEVEL_KEY, BACK_KEY, PAGE_KEY, NONE=255 };
enum { UNKNOWN, OFF, ON };
enum LevelInput { LEVEL_COMMIT, LEVEL_SLIDE };
typedef struct {
    uint32_t context, pending_power, pending_level, sync;
    uint32_t last_rf, last_edit;
    uint8_t sent[16], desired[16], pct[16], sent_pct[16];
    uint8_t active, page, half, focus, editing, key_down, touch_down;
    uint8_t wait_set, wait_touch, pointer, preview, dragged, last_local, seen, sending, tx_opcode, context_valid;
    int16_t start_x, start_y;
    uint8_t press_level, transition_frame;
    uint32_t transition_start;
} Model;
#define S ((Model *)0x1000fc90u)
_Static_assert(sizeof(Model)<=128,"heap reservation");
typedef struct { int16_t x1,y1,x2,y2; } Area;
/* Addresses of the existing LINK grid in the pinned, byte-verified menu2. */
static inline Area link_cell(unsigned id) {
    return FN(0x080a70ac,Area (*)(unsigned))(id);
}
#define LINK_GROUP_NAMES ((const char (*)[2])0x080abb60u)
static inline int clamp(int x,int lo,int hi) { return x<lo?lo:(x>hi?hi:x); }
static inline uint32_t tick(void) { return FN(0x080533fc,uint32_t (*)(void))(); }
static inline uint32_t bit(int id) { return 1u << id; }
static inline int local_capable(void) { return R8(0x200000c9)==1; }
static inline int has_local(void) { return local_capable() && R8(0x20000afa)<2; }
uint32_t all_groups(void);
static inline int english(void) { return R8(0x2000152c+R8(0x200000d8))==1; }
int session(void);
int check_context(void);
void invalidate(void);
void boundary(void);
void leave(void);
void switch_power(uint32_t mask);
void set_strength(uint32_t mask, unsigned pct, enum LevelInput input);
int strength(uint32_t mask);
int switch_state(uint32_t mask);
void toggle_inter(void);
void sync_all(void);
Area bounds(int id);
int key_at(int x,int y);
int visible(int id);
uint32_t targets(int id);
void control(int id);
void advance_transition(uint32_t now);
void draw_model(void *ctx);
