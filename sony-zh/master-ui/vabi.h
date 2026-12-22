#ifndef V100_ABI_H
#define V100_ABI_H
// Plain integers for the Thumb assembler and C. The native stack allocation
// and checksum hooks in build_master.py require the exact extension sizes.
#define PANEL_BASE 0x1000fbc0
#define PANEL_DRAG 81
#define PANEL_OWNER 87
#define LOCAL_SLIDER 8
#define FLUSH_TICK_ADDR 0x1000fe16
#define PRESET_CACHE 0x1000fe90
#define PRESET_INDEX 0
#define PRESET_SLOTS 8
#define SLOT_MASK (PRESET_SLOTS - 1)
#define SLOT_BYTES 28
#define ZOOM_BYTES 8
#define EXT_NATIVE 156
#define EXT_TAIL 11
#define EXT_BYTES 244
#define MULTI_SAVE 128
#define RF_BUSY_ADDR 0x20000035
#define STEP_DIRTY_ADDR 0x1000fe14
#define EXT_SLOT_BASE 0x1000ff88
#define SHOOT_ALL_ADDR 0x1000ffe4
#define LAMP_PENDING_ADDR 0x1000fff8
#define LAMP_FLAG_ADDR 0x1000ffff
#define LEGACY_ADDR 0x1000fe38u
#define LINK_SCRATCH_BASE 0x1000fc7cu
#define LINK_CTX_ADDR 0x1000fe84u
#define THIRD_ADDR 0x2000005au
#define LTDC_BASE 0x40016800u
#define LTDC_SRCR_OFF 0x24u
#define LTDC_IER_OFF 0x34u
#define LTDC_ISR_OFF 0x38u
#define LTDC_ICR_OFF 0x3cu
#endif
