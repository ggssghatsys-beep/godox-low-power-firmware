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
#endif
