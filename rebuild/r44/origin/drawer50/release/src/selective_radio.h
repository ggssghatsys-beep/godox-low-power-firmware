#ifndef SELECTIVE_RADIO_H
#define SELECTIVE_RADIO_H

#include <stdint.h>

/* Explicit opt-in for selective-radio builds. */
#ifndef SELECTIVE_RADIO_ENABLE
#define SELECTIVE_RADIO_ENABLE 0
#endif

/* Canonical 17-bit mask:
 *   bit 0      : Local M (on-camera master flash, never sent over radio)
 *   bits 1..16 : Remote groups A=1 .. 9=16
 */
#define SELECTIVE_RADIO_LOCAL_M_BIT   (1u << 0)
#define SELECTIVE_RADIO_GROUP_MASK    (0x1FFFEu)
#define SELECTIVE_RADIO_ALL_MASK      (0x1FFFFu)

/* Exported UI interface */
void selective_radio_init(void);
void selective_radio_set_mask(uint32_t mask_17bit);
void selective_radio_begin(void);
void selective_radio_close(void);
uint8_t selective_radio_layout_valid(void);
uint8_t selective_radio_can_enter(void);
uint8_t selective_radio_is_ready(void);
uint8_t selective_radio_is_busy(void);
void selective_radio_service_idle(void);
uint8_t selective_radio_owns_snapshot(uint32_t address);

/* Native hook entry points */
uint32_t selective_radio_gate_trigger(uint32_t trigger_type);
uint32_t selective_radio_gate_local_test(void);
uint32_t selective_radio_filter_a9(int32_t slot, uint32_t opcode, uint32_t *arg_io);

#endif /* SELECTIVE_RADIO_H */
