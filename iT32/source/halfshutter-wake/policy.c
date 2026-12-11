#include <stdint.h>

#define BYTE(address) (*(volatile uint8_t *)(address))
#define HALF(address) (*(volatile uint16_t *)(address))
#define WORD(address) (*(volatile uint32_t *)(address))
#define ROLE BYTE(0x20000828)
#define GROUP_MODE ((volatile uint8_t *)0x20000afa)
#define SINGLE_MODE (BYTE(0x20000af9) & 3)
#define FLAGS BYTE(0x2000009d)
#define DISPLAY_JOB BYTE(0x20000ab7)
#define STANDBY_AGE HALF(0x1000fa60)
#define AUTO_OFF_AGE WORD(0x1000fa6c)
#define CONTACTS BYTE(0x1000fa62)
#define RTC_ALARM HALF(0x20000ac0)

enum { SILENCE_TICKS = 100, TICKS_PER_SECOND = 50, MANUAL = 1 };
enum { CANON_GROUP, CANON_SINGLE, FUJI_SINGLE, SONY_SINGLE, SONY_GROUP };

struct camera_state {
    uint8_t last_cam_pwr[5];
    uint8_t role;
    uint8_t active_ticks;
    uint8_t valid_touch;
};
_Static_assert(sizeof(struct camera_state) == 8, "CCM reservation");
static volatile struct camera_state *const camera = (void *)0x1000fa38;

extern void native_reset(void);
extern unsigned native_tick(void);
extern unsigned native_stop_wake(void);
extern void monitor_disarm(void);

static void set_role(uint8_t role)
{
    for (unsigned i = 0; i < sizeof(camera->last_cam_pwr); ++i)
        camera->last_cam_pwr[i] = 0xff;
    camera->active_ticks = 0;
    camera->role = role;
}

void init_camera(void)
{
    set_role(0xff);  /* The first observed role may be the on-camera role (0). */
    camera->valid_touch = 0;
}

static void synchronize_role(uint8_t role)
{
    if (camera->role != role)
        set_role(role);
}

uint8_t filter_cam_power(uint8_t incoming, uint8_t local, uint8_t slot_key, int local_is_m)
{
    if (incoming > 100)
        incoming = 100;
    uint8_t previous = camera->last_cam_pwr[slot_key];
    camera->last_cam_pwr[slot_key] = incoming;

    if (local_is_m && local <= 100 && local > incoming) {
        if (incoming == 90 ||
            (incoming == 80 && previous != 90) ||
            (incoming == 70 && (previous <= 70 || previous > 100)))
            return local;
    }
    return incoming;
}

uint8_t camera_power(uint8_t incoming, unsigned slot, unsigned site, uint8_t old_group_mode)
{
    uint8_t role = ROLE;
    synchronize_role(role);
    unsigned mode;
    if (site == CANON_GROUP)
        mode = GROUP_MODE[slot];
    else if (role == 0)
        mode = SINGLE_MODE;
    else if (site == SONY_GROUP)
        mode = old_group_mode;
    else if (site == SONY_SINGLE || role == 3)
        mode = GROUP_MODE[slot];
    else
        mode = 0;
    return filter_cam_power(incoming, BYTE(0x1000ff20 + slot), slot < 5 ? slot : 0, mode == MANUAL);
}

static void reset_timers(void)
{
    STANDBY_AGE = 0;
    AUTO_OFF_AGE = 0;
    native_reset();
}

void accept_wake(void)
{
    unsigned mask;
    __asm volatile("mrs %0, primask\ncpsid i" : "=r"(mask) :: "memory");
    reset_timers();
    uint8_t flags = FLAGS;
    if (flags & 0x10) {
        DISPLAY_JOB = 0xa7;
        FLAGS = flags | 0x20;
    }
    __asm volatile("msr primask, %0" :: "r"(mask) : "memory");
}

void camera_b0(const uint8_t *frame)
{
    uint8_t role = ROLE;
    synchronize_role(role);
    if ((role != 0 && role != 3) || BYTE(0x20000b73))
        return;
    uint8_t previous = camera->active_ticks;
    if (frame[8] & 0x40) {
        camera->active_ticks = SILENCE_TICKS;
        if (!previous)
            accept_wake();
    } else {
        camera->active_ticks = 0;
    }
}

static void age_camera(unsigned elapsed)
{
    uint8_t left = camera->active_ticks;
    if (left)
        camera->active_ticks = left > elapsed ? left - elapsed : 0;
}

/* The native wrappers serialize both counters and the RTC marker with IRQs masked. */
unsigned tick_camera(void)
{
    synchronize_role(ROLE);
    age_camera(1);
    return native_tick();
}

void account_stop_camera(void)
{
    if (RTC_ALARM)
        age_camera(TICKS_PER_SECOND);
    monitor_disarm();
}

static unsigned touch_contacts(const uint8_t *packet, unsigned previous, unsigned *next)
{
    unsigned count = packet[2];
    if (!count) {
        *next = 0;
        return previous != 0;
    }
    if (count > 2)
        return 0;

    unsigned down = 0, lifted = 0;
    for (unsigned i = 0; i < count; ++i) {
        const uint8_t *p = packet + 3 + 6 * i;
        unsigned id = p[2] >> 4, event = p[0] >> 6;
        unsigned y = ((p[0] & 15) << 8) | p[1], x = ((p[2] & 15) << 8) | p[3];
        if (id >= 2 || y >= 172 || x >= 320)
            continue;
        if (event == 0 || event == 2)
            down |= 1u << id;
        if (event == 1)
            lifted |= (1u << id) & previous;
    }
    *next = down | (previous & ~lifted);
    return down | lifted;
}

void touch_sample(const uint8_t *packet)
{
    unsigned next;
    if (touch_contacts(packet, CONTACTS, &next)) {
        CONTACTS = next;
        camera->valid_touch = 1;
        accept_wake();
    }
}

unsigned stop_touch(const uint8_t *packet)
{
    unsigned next;
    return touch_contacts(packet, CONTACTS, &next);
}

unsigned stop_wake(void)
{
    unsigned decision = native_stop_wake();
    /* Decision 1 is now exclusively a debounced key or validated touch report. */
    if (decision == 1)
        reset_timers();
    return decision;
}
