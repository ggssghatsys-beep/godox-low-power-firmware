# Selective Radio Implementation Result (Sender-Only)

## Code Fixes Completed
1. **Canon `c9=0` Legal**: Replaced `sr_rf_master_mounted()` with `sr_rf_master_valid()` (`MEM8(0x20000be3) == 1 && (MEM8(0x20000af9) & 3) != 2`), no longer rejecting `c9 == 0`.
2. **O(1) Foreground-Cached `cached_excl_mask`**: `sr_refresh_cached_excl()` updates `SR_STATE->cached_excl_mask` only in foreground (`set_mask`, `set_session`, `service_idle`). `selective_radio_gate_trigger()`, `selective_radio_is_ready()`, and `selective_radio_filter_a9()` read `cached_excl_mask` in O(1) with zero 16-group loops.
3. **Ledger Preservation & No Permanent D5 Lockout**: On leaving master mode or CH/ID (`0x20000829` / `0x2000082b`) change during `closing`, `muted_mask` is preserved for ordered restore rather than dropped, while `active` and `closing` clear so normal `D5` is not permanently suppressed. Restoration status only claims packets sent (no receiver ACK).

## Local M Gate Blocker (Per Codex Independent Review)
- Physical TEST (`0x0801826c` loads `0x20000afa`, `0x08018286` reads `0x200000c8` index, `0x0801828e` `cmpne #2` -> `0x08018330` / `0x0801672c`; `0x080182b8`/`0x08018300` skip `0x0801f20c` on OFF) and hotshoe (`0x08013b20` reads `0x20000afa + [c9]`, which is group A when `c9=1`) have not yet been unified across multi-brand OEM `c8`/`c9` M-OFF paths.
- `SELECTIVE_RADIO_ENABLE` remains **0 (OFF)** in any packaged baseline.

## Integrated ELF Compilation Proof
Compiled `it32_zoom_step.c` + `selective_radio.c` + `it32_zoom_step_hooks.S` against `it32_zoom_step.ld` using `zig cc` (`-target thumb-freestanding-eabi -mcpu=cortex_m4 -Oz`):
- `SELECTIVE_RADIO_ENABLE=0`: `.text = 34570 B`, `free = 3574 B`.
- `SELECTIVE_RADIO_ENABLE=1`: `.text = 35234 B`, `free = 2910 B`.
- **SRAM**: `16 bytes` at `0x1000fd10..0x1000fd1f`.
