# iT32 V1.18 half-shutter and standby audit

The candidate uses the pinned role-cycle package. The build checks the parent digest and seal, the input bytes for every patched instruction, and the erased flash reservation before applying the overlay. The complete application edit map is in [build.log](build.log). The new code occupies `[0x08093220, 0x0809368a)` within the erased reservation `[0x08093220, 0x08093c00)`. The entire embedded X5 area, remaining package data, and final 24 bytes match the parent.

Cold initialization reserves `[0x1000fa38, 0x1000fa40)` by reducing the previous CCM heap ceiling by eight bytes. This puts camera history, contact age, and the touch-validation flag below the installed overlays beginning at `0x1000fa40`. The cold initializer writes the five power-history bytes as `0xff`. The periodic worker and the camera path resynchronize history when they observe a new role. STOP and screen blanking preserve power history.

## Camera power writers

| Camera path | Hook | Native writeback |
|---|---|---|
| Canon Gr | `0x0801d070` | `0x0801d078` mirror followed by the `0x0801d3bc` group copy |
| Canon single | `0x0801d0d6` | `0x0801d0da` power table |
| Fuji single | `0x0801cf50` | `0x0801cf58` power table and `0x0801cf62` mirror |
| Sony single | `0x0801cf9a` | `0x0801cfa2` power table |
| Sony Gr | `0x0801cfe6` | `0x0801cfec` power table. The hook captures the original mode before the write at `0x0801cfe0`. |

The B0 switch has one direct caller of `0x0801cd24`, and that parser has one direct caller of its apply worker at `0x0801d13c`. The apply worker had two downstream ways to replace a locally selected M value. The group copy at `0x0801d3be` now commits a mirror only for a group with an applicable M value in the current frame. This closes the stale-mirror case when a camera reports another group. The post-apply worker at `0x0801fca4` also swaps the live power bank on actual role transitions and applies a range check. Its HSS branch could clamp the M power during a B0 refresh, reproduced with the Nikon selector. The hook at `0x0801fd9e` selects the native 100-code range check when the saved return address proves B0 provenance and the slot is in M. The original HSS range check still runs from its other callers.

The direct literal loads for the main power table in the SPI2 dispatcher at `0x080287c6`, `0x08029586`, and `0x08029c66` read values for packing and transmission. The B0 parser or its apply path owns the direct table loads at `0x0801cef0`, `0x0801d382`, and `0x0801fcb8`. The native power bank transition copies data without applying a 1/256 floor. The superseded Canon hooks are disconnected. The verification sends both single and group frames through the native SPI2 ISR and checks the resulting table, mirrors, and native HSS control call.

## Timer and display authorization

| Parent reference to `0x0802ede8` | Path and candidate behavior |
|---|---|
| `0x080182d8` | Native test/shot-completion tail. This worker has foreground, RF, and interrupt callers. The tail returns without resetting activity. |
| `0x0801cb42`, `0x0801cc2a` | Dock/undock bookkeeping. Removed the display-request stores and activity calls. A dock-induced role change carries the timer ages forward. |
| `0x08023042` | RF receive completion. Removed the activity call. The four RF idle hooks now bypass their counter clears while retaining downstream RF behavior. |
| `0x08030f98` | Peripheral reinitialization tail. Its direct caller is the STOP restore at `0x0802f08a`. The tail returns without resetting activity. |
| `0x0808fc34`, `0x0808fd62` | Superseded touch and key-chord calls. Valid touch samples and the debounced key chord now use the shared reset and display authorization. |
| `0x08092a3e`, `0x08092d3e` | Superseded accepted stubs with no direct branches or literal function pointers to their entry points. |
| `0x08093c1a` | Old SPI2 activity tail. The dispatcher now preserves its register handoff without issuing the reset or B6 timer writes. |
| `0x08095450` | Debounced physical-key activity tail. It remains reachable from `0x0801e1e6`. The dial call has been removed. |

The B0 activity hook is after native frame length and checksum acceptance and before the duplicate-payload and Fuji special branches. A rising metering bit resets the ages and authorizes LCD wake. Continuous metering refreshes only the camera-silence interval. A falling bit clears that interval. The independent countdown uses 20 ms ticks in the foreground and one-second RTC accounting in STOP. At 100 ticks of silence the next active B0 is eligible again. B0's original store at `0x0801ce2c` could also rewrite the local standby-enable setting from the camera flags. Removing it makes standby eligibility independent of periodic B0.

The full-shutter callback remains downstream of the existing EXTI15 and TTL/M driver provenance checks, including PC13 selection, pending interrupt, and the native preparation state. It resets ages with the screen lit or dark. A bare PC13 may still bring the MCU out of WFI into dark restore so SPI2 can validate a later frame. LCD wake and activity remain gated in that path. Standalone RF, RTC, wheel, dock, and invalid input replay leave the configured deadlines in force.

## Embedded X5

| Slot and file offsets | B0 builder | B6 builder | Direct B6 call sites in the Cortex-M0 image |
|---|---|---|---|
| Nikon `[0xa0000, 0xa8000)` | `0x08007c54` | `0x08006d78` | `0x080080be`, `0x0800818c` |
| Fuji `[0xa8000, 0xb0000)` | `0x0800821c` | `0x080070e8` | `0x08007cde` |
| OM/Panasonic `[0xb0000, 0xb8000)` | `0x08007cdc` | `0x080066e8` | `0x08007b12`, `0x08007c66` |
| Canon `[0xb8000, 0xc1000)` | `0x08009b98` | `0x08007778` | `0x0800917e`, `0x080091ac`, `0x08009372` |
| Sony `[0xc1000, 0xcb000)` | `0x08009c6c` | `0x0800844c` | `0x08009692`, `0x080098e0` |
| Leica `[0xcb000, 0xd3000)` | `0x08008214` | `0x080071cc` | `0x0800697a` |
| Canon `[0xd3000, 0xdc800)` | `0x0800a070` | `0x08007874` | `0x0800927a`, `0x080092a8`, `0x0800946e` |

All seven native B0 builders serialized M codes 70, 80, 90, and 100 exactly and independently encoded the metering bit. The B6 builders prepare a camera transaction and can send a checksum-valid frame with `B6[1] == 1` and receive its ACK before any physical X-sync confirmation. The inspected call sites did not establish a periodic B6 heartbeat. The wake policy requires the later physical EXTI15 sync even if a preparation frame was acknowledged. The master-relight replay checks preservation of the SPI2 ACK, RF frames, and RF FIFO writes.

## Reproduction and regression fixtures

Run in this directory with Python assertions enabled.

```sh
python3 -B build.py
python3 -B verify.py
python3 -B regressions.py role-cycle
python3 -B regressions.py home-step
python3 -B regressions.py home-step-standby
python3 -B regressions.py master-relight
(cd candidate && shasum -a 256 -c SHA256SUMS.txt)
```

The adapter loads the existing sources in memory. Role Cycle checks the new eight-byte heap reservation. Home Step uses the 440 ms double-tap and 260 ms hold thresholds already present in the role-cycle parent. Its screenshot output is temporary. Home Step Standby receives the candidate path and digest. Master Relight expects B6 to preserve both ages with the LCD lit or dark. All other test assertions are retained. The output includes the legacy fixture failures for comparison.

Unicorn executes the packaged ARM instructions. The fixtures supply pin levels, SPI and I²C transfers, RTC alarm occurrences, and peripheral boundaries. In-device camera signaling, LCD/backlight timing, and optical output were outside this replay.
