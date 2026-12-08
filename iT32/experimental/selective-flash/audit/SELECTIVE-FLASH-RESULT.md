# Selective Flash Assessment & UI Status (iT32 V1.18)

## RF Protocol Assessment
- **Baseline**: Rebased onto `Link-Repeat-Tune-Test` (`iT32_V1.18.bin` SHA-256 `17b7e1d6f2c6c1f3a21295633121fefc468e1f8b5582aa68e193f75f5023309f`, `4070` contiguous overlay flash bytes free, `136` reserved RAM bytes).
- **Broadcast Trigger (`D5`)**:
  - Physical `TEST` (`0x0803042A` prep, `0x08030430` `bl 0x080230f8` with `r0=9`) and camera hotshoe (`19` callers of `0x080230f8`, e.g. `0x08010582`, `0x08013AC2`) funnel into `0x080230f8` → `0x08030d40` (`tx_D5_pkt`), which transmits a 2-byte broadcast trigger `[0xD5, trigger_type]` with **no on-air group field**.
  - Receiver `0x08022F74` / `0x08022F78` dispatches `D5 09`/`19` directly without group matching.
- **Mode vs. OFF (`A9 B1` vs `A9 BC`)**:
  - `A9 [group, B1, 0/1/2]` sets **TTL / M / Multi** (`0x08026964`), **not** OFF.
  - Stock OFF sends `A9 [group, BC, FF]` after mode M (`0x08027360`).
  - **Receiver `0x0803175C` behavior**: **TTL ignores `FF`**, whereas **M obeys `FF`**.
- **Viable RF Options**:
  1. **Stock working-state sync/suppression with ACKless restore** (using `A9 [group, BC, FF]` for M groups, noting TTL ignores `FF` and All Shoot `B1`/`BC` + preset sync interactions).
  2. **Coordinated receiver group mask** (different compatibility scope, requiring matching receiver firmware).

## Focus Flash UI Implementation (Guarded)
- Implemented in [it32_zoom_step.c](file:///G:/Codex/projects/shine/TEMP/it32-selective-flash-dev/it32_zoom_step.c) behind `#define ENABLE_FOCUS_FLASH_UI 0`:
  - **RAM**: `FOCUS_STATE` (`8` bytes at `0x1000fd30..0x1000fd37`, initialized in `init_settings()`, zero `.bss`).
  - **Input**: `logical_touch` tracks `OPEN_FOCUS` on `POWER` (`!STATE->page && master() && swipe_root_visible(root)`) at left `40px` (`x < ZOOM_LEFT_EDGE`) using `edge_swipe_should_abort` / `edge_swipe_update` / `finish_edge_swipe` with positive inward movement (`-dx`), replaying aborted/tap touches to stock.
  - **FOCUS page**: `STATE->page == FOCUS` handles right `40px` (`STATE->start_x >= ZOOM_RIGHT_EDGE`) swipe left to `POWER`, Back cell (`i == 17`), and group tile taps (`0..16`), plus `sync_active_screen` teardown.
  - **Visuals**: `draw_focus()` uses the Link Groups 18-cell grid (`link_btn_bounds(i)`, `link_group_selectable(i)`, active yellow dot/highlight) with no overlapping title.
- **Compile & Fit Verification**:
  - `ENABLE_FOCUS_FLASH_UI=1` (temporary clone → ELF via `build_zoom_step.compile_overlay`): `0x80a2b00` = `35230` bytes (`+1156` bytes over default, `2914` contiguous flash bytes free), `8` bytes RAM at `0x1000fd30..0x1000fd37`, zero `.bss`.
  - `ENABLE_FOCUS_FLASH_UI=0` (default): exact match to `Link-Repeat-Tune-Test` baseline (`17b7e1d6f2c6c1f3a21295633121fefc468e1f8b5582aa68e193f75f5023309f`, empty delta).
