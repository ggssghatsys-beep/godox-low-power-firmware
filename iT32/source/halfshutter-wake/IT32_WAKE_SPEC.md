# iT32 V1.18 Half-Shutter 1/1024 Preservation & Strict Sleep/Auto-Off Specification

This is the original development specification. See the [release rebuild instructions](../standby-fix/#rebuild-the-released-image) for paths in this repository and the [V2 report](../standby-fix/ROOT_CAUSE_V2.md) for the later STOP and shutter changes.

## 0. Base Image & Output Rules
- **Base image (immutable input)**: `<fixture-root>/it32-role-cycle/candidate/iT32_V1.18.bin`
  - Size: `921640` bytes (`0xe1028`), main STM32F4 app `[0x00000, 0xa0000)` at VMA `0x0800c000`, 7 X5 Cortex-M0 slots `[0xa0000, 0xdc800)`, MD5 of `image[:0xe1000]` stored at `[0xe1000, 0xe1010)`.
  - SHA-256: `fe35016c8113d16d22de3031a6425e59f43092820e5c9f66aad41a3ef0583be0`
- **Do NOT modify `it32-role-cycle/` or any prior directory.** Create a new self-contained directory `<fixture-root>/it32-halfshutter-wake/` containing:
  - `build.py` (verifies exact parent SHA-256, every preimage byte, free cave `0xff` preimages, reseals MD5 at `0xe1000..0xe1010`, outputs `candidate/iT32_V1.18.bin` + `candidate/SHA256SUMS.txt`)
  - Assembly/C patch sources compiled with `<workspace>/2026-12-08/gen/work/toolchain/ziglang/zig` (`-target thumb-freestanding-eabi -mcpu=cortex_m4`)
  - `verify.py` (comprehensive Unicorn emulation test suite verifying all new requirements + existing regressions)
- **Toolchain**: `PYTHONPATH=<workspace>/2026-12-08/gen/work/toolchain`, Zig at `<workspace>/2026-12-08/gen/work/toolchain/ziglang/zig`.

---

## 1. Issue 1 — Prevent Camera Half-Shutter (`B0`) From Clamping `1/1024` (or `1/512`) Back to `1/256`

### Verified Root Causes in Base Image (`fe35016c...`):
Manual power encoding in `0x1000ff20[slot]` and `0x1000ffc0[slot*6 + 1]`:
- `0` = `1/1`, `70 (0x46)` = `1/128`, `80 (0x50)` = `1/256`, `90 (0x5a)` = `1/512`, `100 (0x64)` = `1/1024`.

On camera half-shutter / metering sync, X5 sends a 24-byte `B0` frame → `0x08028e94` → `0x0801cd24` → `0x0801d13c`.
Inside `0x0801cd24`, there are **5 manual-power write sites**:
1. **Canon Gr M (`brand == 1`, `0x0801d06c..0x0801d078` → existing hook `0x080a230c`)**:
   - Currently: `0x0801d06e: cmp r1, #0x5a` (`90 = 1/512`) → `0x080a230c: bne clamp_power`.
   - **Bug**: ONLY preserves local `> 90` when camera sends `90` (`1/512`). When a camera only supports `1/256` (`80 = 0x50`) or `1/128` (`70 = 0x46`), `bne` fires and overwrites `0x1000ffc0[g*6+1]` (and then `0x0801d3bc` overwrites `0x1000ff20[g]`) with `80` (`1/256`)!
2. **Canon Single M (`brand == 1`, `0x0801d0d2..0x0801d0dc` → existing hook `0x080a2344`)**:
   - **Bug A**: Same `cmp r0, #0x5a; bne clamp_power` bug — fails whenever camera reports `80` (`1/256`) or `70` (`1/128`).
   - **Bug B**: Also skips preservation if `role != 0` (`0x20000828`), even though `0x0801d0da` still stores `r0` into `0x1000ff20[0]`!
3. **Fuji Single M (`brand == 5`, `0x0801cf4e..0x0801cf64`)**:
   - **Completely unpatched stock code**: `cmp r0, #0x5a; it hi; movhi r0, #0x5a; strb r0, [r5, r1]` (and writes `0x1000ffc0[r1*6+1]`). Clamps `> 90` to `90` AND overwrites `1/1024` / `1/512` back to `1/256` (`80`) or `1/128` (`70`)!
4. **Sony Single M (`brand == 3`, `0x0801cf98..0x0801cfa4`)**:
   - **Completely unpatched stock code**: `cmp r0, #0x5a; it hi; movhi r0, #0x5a; strb r0, [r5, r1]`.
5. **Sony Gr M (`brand == 3`, `0x0801cfe4..0x0801cfee`)**:
   - **Completely unpatched stock code**: `cmp r0, #0x5a; it hi; movhi r0, #0x5a; strb r0, [r5, r1]`.

### Required Fix for ALL 5 Sites:
Implement a clean, shared helper `uint8_t filter_cam_power(uint8_t incoming, uint8_t local, uint8_t slot_key, int local_is_m)` used by all 5 sites (`0x0801d070`, `0x0801d0d6`, `0x0801cf50`, `0x0801cf9a`, `0x0801cfe6`):
1. Clamp `incoming` to `100` (`if (incoming > 100) incoming = 100;`) — never clamp to `90`!
2. Maintain a small cold-cleared CCM array `last_cam_pwr[5]` (for slots `0..4`, initialized to `0xFF` on cold boot and role change; verify exact free CCM address not colliding with `0x1000fa50..0x1000fa78` or any existing overlay!).
3. Read `prev = last_cam_pwr[slot_key]` and store `last_cam_pwr[slot_key] = incoming`.
4. If `local_is_m` and `local <= 100` and `local > incoming`:
   - If `incoming == 90` (`1/512`): **always return `local`** (camera cannot express `< 1/512`, so `90` is always a floor echo).
   - If `incoming == 80` (`1/256`): **return `local`** UNLESS `prev == 90` (so a `1/256`-max camera ALWAYS preserves `1/1024`, `1/512`, `83..100` on every half-shutter including cold boot and post-STOP wake, while a `1/512`-capable camera explicitly dialing UP from `1/512 -> 1/256` still works!).
   - If `incoming == 70` (`1/128`): **return `local`** UNLESS `(prev > 70 && prev <= 100)` (so a `1/128`-max camera preserves `> 70`, while a `1/256` camera intentionally dialing UP from `1/256 -> 1/128` still works!).
5. Otherwise return `incoming` (so intentional camera menu changes to `1/64`, `1/32`, `1/1`, `77`, etc. still work normally!).
6. Check `local_is_m` properly per site:
   - Canon Gr (`0x0801d070`): `0x20000afa[r2] == 1`, `local = 0x1000ff20[r2]`, `slot_key = r2` (0..3).
   - Canon Single (`0x0801d0d6`): `(role == 0 && (0x20000af9 & 3) == 1) || (role == 3 && 0x20000afa[0] == 1)`, `local = 0x1000ff20[0]`, `slot_key = 0`.
   - Fuji Single (`0x0801cf50`): `(role == 0 && (0x20000af9 & 3) == 1) || (role == 3 && 0x20000afa[slot] == 1)`, `local = 0x1000ff20[slot]`, `slot_key = slot < 5 ? slot : 0` (preserve for both `[r5, r1]` and `[r8 + r1*6 + 1]`).
   - Sony Single (`0x0801cf9a`) & Sony Gr (`0x0801cfe6`): `local_is_m = (role == 0) ? ((0x20000af9 & 3) == 1) : (0x20000afa[slot] == 1)`, `local = 0x1000ff20[slot]`, `slot_key = slot < 5 ? slot : 0`.
7. Also double-check the 7 embedded X5 firmwares (`0xa0000..0xdc800`) and all other main-MCU `0x1000ff20` writers to verify NO other half-shutter path clamps `1/1024` back to `1/256`!

---

## 2. Issue 2 — Hotshoe Half-Shutter & Shutter Wake + Strict 4-Source Sleep/Auto-Off Policy

### User's Exact Policy:
1. **Sleep (both light sleep / screen-off AND deep sleep / STOP)** MUST be wakeable by:
   - Touchscreen (valid contact/lift)
   - Physical buttons / keys (SET, PA8, PA9, etc.)
   - **Hotshoe half-shutter signal**
   - **Hotshoe shutter-trigger signal**
2. **Strict Timer & Wake Policy**: **ONLY those 4 sources** are allowed to break sleep (relight screen / exit STOP) OR reset the sleep timer (`STATE->ticks` at `0x1000fa60`) OR reset the auto-power-off timer (`STATE->idle` at `0x1000fa6c` for roles 0/4 AND native auto-off counter `0x20000ab1`/`0x20000abe` for role 3)!
   - **NOTHING ELSE** may wake sleep OR reset sleep/auto-power-off timers!

### Verified Defects & Loopholes Found in Base Image (`fe35016c...`):
Audit and fix EVERY ONE of the following:

1. **Defect A — Half-shutter `B0` CANNOT wake light sleep or STOP dark-restore**:
   - In `B0` (`0x08028e94..0x08028f20`), `B0[8] & 0x40` (copied to `0x20000ae3` via `0x0801cd24`) is the camera metering / half-shutter active flag.
   - Currently, `0x08028f1c` jumps to `0x08029df4`, which ONLY sets `0x2000009d |= 0x20`, NOT `0x20000ab7 = 0xa7` (which `0x0808fc40` strictly requires to turn the screen back on!), AND `0x08028ef0` exits early if the 23-byte `B0` payload happens to match `0x20001469` from before sleep!
   - **Fix**: Track `prev_cam_active` (1 byte in CCM, cleared to 0 on cold boot AND cleared to 0 whenever entering dark screen / STOP so the first active `B0` after sleep is guaranteed to register as a fresh half-shutter wake!).
   - When `B0` arrives (`r4[0] == 0xb0`) for camera roles (`role == 0 || role == 3`):
     - Let `cam_active = (r4[8] & 0x40) != 0` (also handle Fuji `brand == 5` special path at `0x08028eaa..0x08028ee2`!).
     - If `cam_active == 0`: set `prev_cam_active = 0`. Do NOT wake, do NOT reset sleep or auto-off timers!
     - If `cam_active == 1` AND `prev_cam_active == 0` (i.e. **genuine half-shutter rising edge `0 -> 1`**, OR **first active `B0` after screen-off / STOP dark-restore**!):
       - Set `prev_cam_active = 1`.
       - **Reset BOTH sleep and auto-off timers**: `STATE->ticks = 0`, `STATE->idle = 0`, and call `0x0802ede8` (which clears native standby & master auto-off counters `0x20000ab1`/`0x20000abe`).
       - If screen is dark (`0x2000009d & 0x10`): authorize wake by setting `0x20000ab7 = 0xa7` (and `0x2000009d |= 0x20`)!
     - If `cam_active == 1` AND `prev_cam_active == 1` (steady-state camera keepalive while already lit & active):
       - Do **NOT** reset sleep or auto-off timers! (Prevents a mirrorless camera in live view that holds `B0[8] & 0x40 == 1` from blocking sleep/auto-off forever — once iT32 goes dark, `prev_cam_active` is cleared to `0` so the next half-shutter `B0` with `bit 6 == 1` wakes it cleanly, OR if the camera's metering times out to `0` and user half-presses again `0 -> 1`, it resets timers cleanly!).
   - **WAIT — Double-check the steady-state live-view edge case**: What if the camera holds `bit 6 == 1` continuously while idle and sends periodic `B0` every 500ms EVEN AFTER iT32 goes dark?
     - THINK CAREFULLY!! If we clear `prev_cam_active = 0` on screen-off, and an idle camera keeps sending `B0(bit6=1)` while nobody pressed half-shutter, that would falsely wake iT32 500ms after screen-off!
     - **BETTER**: Do **NOT** artificially clear `prev_cam_active` on screen-off! Keep `prev_cam_active` strictly tracking the real `B0[8] & 0x40` state (`0 -> 1` rising edge), **PLUS** also treat a **fresh `B0(bit6=1)` arriving after STOP** (when camera was asleep/quiet during STOP, OR when `B0[8] & 0x40` transitions `0 -> 1`, OR when `B0` payload changed on a real half-shutter / metering wake!) properly!
     - Specifically:
       - If camera was idle (`bit 6 == 0`), `prev_cam_active` is `0`. When user half-presses shutter, camera sends `B0(bit6=1)` → `0 -> 1` rising edge → **WAKES & RESETS TIMERS**!
       - If camera was powered off / detached / stopped sending `B0` while iT32 slept in STOP, and user wakes camera by half-pressing shutter → PC13 wakes STOP into dark-restore and X5 sends `B0(bit6=1)`. If `prev_cam_active` was `0`, `0 -> 1` triggers immediately. What if iT32 went to STOP while `prev_cam_active` was still `1` (because camera didn't send a trailing `B0(bit6=0)` before shutting up)? Use a clean **hotshoe silence timeout**: if no `B0(bit6=1)` has been seen for e.g. `>= 2 seconds` (`100` ticks of 20ms, OR after entering STOP where clocks stopped for seconds!), clear `prev_cam_active = 0`!
       - Check BOTH cases with that 2-second silence rule:
         1. Idle mirrorless camera spamming `B0(bit6=1)` every 200ms–1s: gap is `< 2s`, so `prev_cam_active` stays `1` → **NEVER falsely blocks sleep or wakes screen!**
         2. Real camera whose metering went quiet (either sent `B0(bit6=0)` OR went silent for `>= 2s` OR iT32 entered STOP): `prev_cam_active` becomes `0` → user half-presses shutter → `B0(bit6=1)` arrives → **`0 -> 1` edge WAKES light sleep / STOP AND resets BOTH sleep and auto-off timers!!**
       - THAT IS 100% AIRTIGHT!

2. **Defect B — Full-shutter (`EXTI15` TTL/M sync in `overlay.S`) skips resetting timers when LIT**:
   - Currently `overlay.S` lines 51–58 (`tst r4, #16; beq done`) skip resetting `STATE->ticks`, `STATE->idle`, and master native auto-off (`0x0802ede8`) whenever the screen is lit!
   - **Fix**: Whenever a validated hotshoe shutter sync reaches TTL/M driver (`overlay.S` `check`, for `role == 0 || role == 3`):
     - ALWAYS reset `STATE->ticks = 0`, `STATE->idle = 0`, AND native master auto-off (`0x20000ab1 = 0`, `0x20000abe = 0`, `0x20000b6e = 0`, `0x20000b70 = 0`, `0x200009ec = 0` if `!= 2`, `0x20000120 = 0` — i.e., `0x0802ede8`!) regardless of whether screen is dark OR lit!
     - AND if screen is dark (`0x2000009d & 0x10`), also set `0x20000ab7 = 0xa7` to wake the screen!

3. **Defect C — `0x08028df6` / `0x08093c00` (Master B6 + ALL B0..B8 frames when `0x20000ae3 == 1`) leaks native activity reset `0x0802ede8`!**:
   - Look at `0x08028de2..0x08028df6`: whenever `B0[8] & 0x40 != 0` OR `0x20000ae3 == 1`, it calls `0x08093c00` for **EVERY** SPI2 command (`B0`, `B1`, `B2`, `B3`, `B4`, `B5`, `B6`, `B7`, `B8`)!
   - And `0x08093c00` unconditionally tail-calls `0x0802ede8` (resetting native standby & Master auto-off counter!), EVEN when dark (`master_b6` falls through to `0x08093c1a: b.w 0x0802ede8` — explicitly noted as a known leak in `it32-master-relight/README.md` line 37!)!
   - Meanwhile, `0x08028dfc → 0x0809553a` (`shoe_frame`) resets `STATE->ticks` and `STATE->idle` on every `B6` when lit (role 0), and `0x08093c00` resets `STATE->ticks` and `0x20000ab1/0x20000abe` on every `B6` when lit (role 3)!
   - **Fix**:
     - Do **NOT** blindly call `0x0802ede8` at `0x08028df6` on arbitrary `B0..B8` frames!
     - Gate SPI2 activity/wake strictly to:
       1. Validated **half-shutter `B0`** (rising `0 -> 1` edge on `B0[8] & 0x40`, with the 2s silence reset rule above) → wakes dark screen (`0x20000ab7 = 0xa7`) AND resets `STATE->ticks`, `STATE->idle`, and `0x0802ede8`!
       2. Validated **shutter-trigger (`EXTI15` TTL/M sync)** → wakes dark screen (`0x20000ab7 = 0xa7`) AND resets `STATE->ticks`, `STATE->idle`, and `0x0802ede8`!
       3. What about **`B6`** (`0xb6` frame)? Check `B6` carefully! On Sony/Canon/Nikon, `B6` with `r4[1] == 1` (or `B6` in general — inspect all 7 X5 firmwares to confirm whether `B6` is ONLY sent on shutter-press / pre-trigger or also as idle keepalive!). Remember `it32-master-relight/README.md`: bare/normal `B6` was observed during idle/non-wake tests and was explicitly blocked from waking dark screen — whereas `B6` followed by real `EXTI15` sync wakes! Confirm in X5 firmwares whether `B6` can ever be an idle heartbeat vs half-shutter: if `B6` is ONLY sent on shutter/pre-flash (not idle), check `B6[1]`; if `B6` can arrive during non-shutter chatter (like `it32-master-relight` tested with `b6 01 00 20 21 22 23 00 3e`), then `B6` alone MUST NOT reset `0x0802ede8` / `STATE->ticks` / `STATE->idle` when dark (closing the Master B6 auto-off leak!) AND MUST NOT reset timers when lit unless it is a verified shutter event (keep `it32-master-relight` dark-B6 isolation intact!).

4. **Defect D — Dial / Wheel (`0x08014460`) still calls `0x08095448` (`accepted`), resetting BOTH sleep and auto-off timers!**:
   - Currently `0x08014460` calls `0x08095448` (which clears `STATE->ticks`, `STATE->idle`, and calls `0x0802ede8`) BEFORE checking `0x2000009d & 0x10` (dark)!
   - So rotating the dial while dark (or lit!) resets BOTH sleep and auto-off timers, violating the strict 4-source rule ("只有触屏 按键 或者热靴的半按快门 按快门信号可以打破休眠或者关机计时")!
   - **Fix**: Patch `0x08014460` so dial rotation NEVER resets `STATE->ticks`, `STATE->idle`, or native standby/auto-off (`0x0802ede8`), and NEVER wakes dark screen (preserving `overlay.S` dial_dark detent consumption!).

5. **Defect E — Audit ALL remaining callers of `0x0802ede8` & `STATE->idle` resets**:
   - **`0x0801cb42` & `0x0801cc2a`** (X5 hotshoe attach/detach / dock state transitions): currently set `0x2000009d |= 0x20` AND call `0x0802ede8`! Gate them so they do NOT reset sleep/auto-off timers (neither `STATE->ticks`, `STATE->idle`, nor `0x0802ede8`) and do NOT wake dark screen!
   - **`0x08023042`** (RF RX handler) & **`0x08095558..0x08095600`** (`role-idle` `rx_config`, `rx_flash`, `rx_multi`, `global_light` resetting `0x1000fa6c`):
     - Under the user's strict policy ("只有触屏 按键 或者热靴的半按快门 按快门信号可以打破休眠或者关机计时"), RF packets MUST NOT reset sleep or auto-off timers or wake dark screen! Remove/bypass `0x08023042`'s `0x0802ede8` call and bypass `rx_config` / `rx_flash` / `rx_multi` / `global_light`'s `0x1000fa6c` clear!
   - **`0x080182d8`** and **`0x08030f98`**: Inspect both functions completely in the ROM; if either can fire during idle/background (not cold power-on boot), gate it from resetting sleep/auto-off timers!
   - **`0x0808fc34` (Touch valid)** & **`0x0801e1e6` (Physical keys)** & **`0x0808fd62` (Long-press/key)** & **`0x08095454` (Touch sample)**:
     - Verify ALL valid touchscreen events and physical key presses STILL properly wake light sleep (`0x20000ab7 = 0xa7`), wake STOP (`local_wake` → `grant = 1`), and reset BOTH `STATE->ticks`, `STATE->idle`, AND native master auto-off (`0x0802ede8`)!
     - Verify INVALID touch packets (count 0 / out-of-bounds / I2C read failure) STILL do NOT wake and do NOT reset timers!
     - Verify bare `PC13` glitches, `RTC` 1Hz alarm ticks, thermal/internal notifications, and `PB15` without valid sync still do NOT wake and do NOT reset timers!

---

## 3. Verification Matrix (`verify.py`)
Must run Unicorn emulation on the final sealed `candidate/iT32_V1.18.bin` and PASS ALL of:
1. **1/1024 Half-Shutter Preservation Matrix**:
   - Canon Gr (`brand=1`), Canon Single (`brand=1`, both `role=0` and `role=3`), Fuji Single (`brand=5`), Sony Single (`brand=3`), Sony Gr (`brand=3`):
     - Local power `1/1024 (100)` and `1/512 (90)` and `83` (`1/256 -0.3`):
       - Half-shutter `B0` with camera reporting `80 (1/256)` → local power **REMAINS `100` / `90` / `83`** (NOT clamped to `80`!).
       - Half-shutter `B0` with camera reporting `90 (1/512)` → local power **REMAINS `100`**.
       - Half-shutter `B0` with camera reporting `70 (1/128)` on a `1/128`-only camera → local power **REMAINS `100`**.
       - Intentional camera menu dial-up (`80 -> 70`, `80 -> 60`, `90 -> 80`) → camera change **IS ACCEPTED** (`70`, `60`, `80`)!
2. **Half-Shutter & Full-Shutter Wake Matrix (roles 0 & 3)**:
   - Light sleep (dark screen) + `B0(bit6=1)` half-shutter rising edge (`0 -> 1`) → **WAKES screen (`0x20000ab7 == 0xa7`, LCD `0x29`, PWM > 0) AND resets BOTH sleep and auto-off timers AND preserves `1/1024`!**
   - Deep sleep (STOP) + `PC13` low → dark restore → `B0(bit6=1)` half-shutter → **WAKES screen AND resets BOTH sleep and auto-off timers AND preserves `1/1024`!**
   - Light sleep + full-shutter `EXTI15` TTL/M sync → **WAKES screen AND resets BOTH sleep and auto-off timers!**
   - Lit screen + full-shutter `EXTI15` TTL/M sync → **resets BOTH sleep and auto-off timers!**
   - Lit screen + `B0(bit6=1)` half-shutter rising edge (`0 -> 1`) → **resets BOTH sleep and auto-off timers!**
3. **Strict Non-Qualifying Signal Rejection Matrix (roles 0, 3, 4)**:
   - Idle `B0(bit6=0)` → does NOT wake, does NOT reset sleep or auto-off timers.
   - Steady-state repeated `B0(bit6=1)` keepalive (< 2s interval) → does NOT reset sleep or auto-off timers; device still reaches screen-off (30s), STOP (94.98s), and auto-off!
   - Master `B6` (dark AND lit non-sync) → does NOT wake, does NOT clear Master's native auto-off counter (`0x20000ab1`/`0x20000abe`) or `STATE->ticks`!
   - Dial/wheel rotation (dark AND lit) → does NOT wake, does NOT reset `STATE->ticks`, `STATE->idle`, or native auto-off!
   - Bare `PC13` low glitch & `RTC` dual-low → dark-restores and returns to STOP without resetting timers or lighting LCD.
   - RF background/config/flash packets (`A9`, `D5`) → do NOT wake, do NOT reset `STATE->ticks`, `STATE->idle`, or `0x0802ede8`!
   - X5 dock/undock (`0x0801cb42`/`0x0801cc2a`) & invalid touch → do NOT wake, do NOT reset timers!
4. **Allowed Local Inputs**:
   - Valid touchscreen tap/drag (lit & dark & STOP) → wakes and resets BOTH sleep and auto-off timers.
   - Physical keys (`SET`, `PA8`, `PA9`, lit & dark & STOP) → wakes and resets BOTH sleep and auto-off timers.
5. **Existing Regressions**:
   - Run existing `it32-role-cycle/test_cycle.py`, `it32-home-step/verify.py`, `it32-home-step-standby/verify.py`, and `it32-master-relight/verify.py --traffic` against the new `candidate/iT32_V1.18.bin` (note any intentional strict-policy behavior changes clearly).
