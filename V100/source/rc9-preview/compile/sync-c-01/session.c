typedef long long int int64_t;
typedef long long unsigned int uint64_t;
typedef int64_t int_least64_t;
typedef uint64_t uint_least64_t;
typedef int64_t int_fast64_t;
typedef uint64_t uint_fast64_t;
typedef int int32_t;
typedef unsigned int uint32_t;
typedef int32_t int_least32_t;
typedef uint32_t uint_least32_t;
typedef int32_t int_fast32_t;
typedef uint32_t uint_fast32_t;
typedef short int16_t;
typedef unsigned short uint16_t;
typedef int16_t int_least16_t;
typedef uint16_t uint_least16_t;
typedef int16_t int_fast16_t;
typedef uint16_t uint_fast16_t;
typedef signed char int8_t;
typedef unsigned char uint8_t;
typedef int8_t int_least8_t;
typedef uint8_t uint_least8_t;
typedef int8_t int_fast8_t;
typedef uint8_t uint_fast8_t;
typedef int intptr_t;
typedef unsigned int uintptr_t;
typedef long long int intmax_t;
typedef long long unsigned int uintmax_t;
struct link_session {
    uint32_t magic, identity, eligible, selected, ttl;
    int16_t units[2];
    uint8_t mixed[2], cap;
    uint8_t base[17], latest[17], anchor[17];
    int16_t anchor_units;
};
enum link_action { LINK_BEGIN, LINK_ADJUST, LINK_APPLY, LINK_RESET };
int link_session_action(struct link_session *s, unsigned action, unsigned arg, int option);

static inline unsigned hss_manual_row(unsigned group) {
    return group == (0x1 ? 0u : 16u) && (*(volatile uint8_t *)(uintptr_t)(0x20000562)) == 0x1a;
}
static const uint8_t fec_table[19] = {
    24,21,19,16,13,11,8,5,3,0,253,251,248,245,243,240,237,235,232
};
static int fec_base(unsigned raw) {
    for (unsigned i=0; i<19; i++) if (fec_table[i] == raw) return 60 - (int)(10*i+1)/3;
    return -1;
}
__attribute__((noinline)) static int fec_raw(int value) { return fec_table[((60-value)*3+5)/10]; }
static volatile uint8_t *group_slot(unsigned group, unsigned ttl) {
    uintptr_t mode, value;
    if (group == 16) {
        if (0x1) return 0;
        mode = 0x20000512 - 1;
        value = 0x2000051e - 1;
    } else if (group < 5) {
        mode = 0x20000512 + group;
        value = 0x2000051e + group;
    } else {
        mode = 0x1000ff88 + group - 5;
        value = 0x1000ff98 + group - 5;
    }
    if (ttl) {
        unsigned slot = group == 16 ? 0 : group + !0x1;
        if (slot >= 5 || (*(volatile uint8_t *)(uintptr_t)(mode)) != 0) return 0;
        return (volatile uint8_t *)(0x2000053e + slot);
    }
    return (*(volatile uint8_t *)(uintptr_t)(mode)) == 1 && !hss_manual_row(group) ? (volatile uint8_t *)value : 0;
}
__attribute__((noinline)) static int target(int base, int units, unsigned mixed, unsigned cap) {
    if (!units) return base;
    if (!mixed && units % 10 == 0) {
        int index = ((int)(cap - base)*3 + 5)/10 + units/10;
        if (index < 0 || index > (int)(cap*3/10)) return -1;
        return (int)cap - (index*10+1)/3;
    }
    return base - (units >= 0 ? (units+1)/3 : -((1-units)/3));
}
static int perform(struct link_session *s, unsigned action, unsigned arg, int option) {
    unsigned role = (*(volatile uint8_t *)(uintptr_t)(0x2000038c));
    unsigned identity = role | (*(volatile uint8_t *)(uintptr_t)(0x2000038c +1))<<8 | ((unsigned)(*(volatile uint8_t *)(uintptr_t)(0x2000038c +3))<<16);
    if (role != 3 || ((*(volatile uint8_t *)(uintptr_t)(0x20000511))&3)==2) {
        s->magic = 0;
        return -2;
    }
    if (action == LINK_BEGIN) {
        if (arg & ~0x1ffffu || option < 70 || option > 100 || option % 10) return -1;
        s->magic = 0x314b4e4cu;
        s->identity = identity;
        s->eligible = s->ttl = 0;
        s->selected = arg;
        s->cap = option;
        s->anchor_units = 0;
        s->units[0] = s->units[1] = s->mixed[0] = s->mixed[1] = 0;
        for (unsigned i=0; i<17; i++) {
            volatile uint8_t *p = group_slot(i,0);
            int value;
            if (p) {
                value = *p;
                if (value > option) continue;
            } else {
                p = group_slot(i,1);
                if (!p || (value = fec_base(*p)) < 0) continue;
                s->ttl |= 1u << i;
            }
            s->base[i] = value;
            s->latest[i] = *p;
            s->eligible |= 1u << i;
        }
        return 0;
    }
    if (s->magic != 0x314b4e4cu || identity != s->identity) { s->magic = 0; return -2; }
    unsigned reselect = action == 4;
    unsigned members = reselect ? arg : s->selected;
    if (reselect) {
        if (members & ~s->eligible) return -1;
        arg = 0;
    } else if (action > LINK_RESET || arg > 1) return -1;
    int all = s->units[0], selected = s->units[1];
    unsigned mixed_all = s->mixed[0], mixed_select = s->mixed[1];
    if (action == LINK_ADJUST) {
        if (option != 3 && option != -3 && option != 10 && option != -10) return -1;
        if (arg) { selected += option; mixed_select |= option % 10 != 0; }
        else { all += option; mixed_all |= option % 10 != 0; }
    }
    uint8_t plan[17], rebased[17], anchor[17];
    unsigned added = members & ~s->selected;
    uint32_t active = s->eligible;
    unsigned count = 0;
    for (unsigned i=0; i<17; i++) {
        unsigned bit = 1u << i;
        if (!(active & bit)) continue;
        unsigned ttl = s->ttl & bit;
        int cap = ttl ? 60 : s->cap;
        volatile uint8_t *p = group_slot(i,ttl);
        if (!p || *p != s->latest[i]) {
            if (action != LINK_RESET) {
                if (!arg || (s->selected & bit)) return -3;
                continue;
            }
            active &= ~bit;
            continue;
        }
        int picked = !!(members & bit);
        if (arg && !picked && action != LINK_RESET) continue;
        int base = s->base[i];
        int output = base;
        if (action != LINK_RESET) {
            int origin = base, delta = all;
            if (picked && (s->selected & bit) && all && s->anchor_units) {
                origin = s->anchor[i];
                delta -= s->anchor_units;
            }
            unsigned fractional = ttl && fec_base(fec_raw(origin)) != origin;
            output = target(origin, delta, mixed_all || fractional, cap);
            if (output < 0 || output > cap) return -3;
            if (action == LINK_APPLY && !arg) base = output;
            if (picked) {
                fractional = ttl && fec_base(fec_raw(output)) != output;
                output = target(output, selected, mixed_select || fractional, cap);
            }
            if (output < 0 || output > cap) return -3;
            if (action == LINK_APPLY && arg) {
                fractional = ttl && fec_base(fec_raw(base)) != base;
                base = target(base, selected, mixed_select || fractional, cap);
                if (base < 0 || base > cap) base = output;
            }
        }
        if (output < 0 || output > cap || base < 0 || base > cap) return -3;
        plan[i] = ttl ? fec_raw(output) : output;
        rebased[i] = base;
        anchor[i] = output;
        if ((added & bit) && s->anchor_units) {
            int a = target(base,s->anchor_units,mixed_all || (ttl && fec_base(fec_raw(base)) != base),cap);
            if (a < 0 || a > cap) return -3;
            anchor[i] = a;
        }
        count++;
    }
    s->eligible = active;
    s->selected = members;
    if (!count && action == LINK_ADJUST) return 0;
    for (unsigned i=0; i<17; i++) {
        unsigned bit = 1u << i;
        if (!(active & bit) || (arg && !(s->selected & bit) && action != LINK_RESET)) continue;
        s->base[i] = rebased[i];
        if ((action == LINK_APPLY && arg) || (added & bit)) s->anchor[i] = anchor[i];
        if (action != LINK_APPLY) *group_slot(i,s->ttl & bit) = plan[i];
        s->latest[i] = plan[i];
    }
    if (action == LINK_RESET || (action == LINK_APPLY && !arg)) all = 0;
    if (action == LINK_RESET || (action == LINK_APPLY && arg)) selected = 0;
    if (!all) s->anchor_units = 0;
    else if (action == LINK_APPLY && arg) s->anchor_units = all;
    s->units[0] = all;
    s->units[1] = selected;
    s->mixed[0] = all && mixed_all;
    s->mixed[1] = selected && mixed_select;
    return count;
}
int link_session_action(struct link_session *s, unsigned action, unsigned arg, int option) {
    if (!s) return -1;
    uint32_t prior;
    __asm__ volatile("mrs %0, primask\ncpsid i" : "=r"(prior) :: "memory");
    int result = perform(s, action, arg, option);
    __asm__ volatile("msr primask, %0" :: "r"(prior) : "memory");
    return result;
}
