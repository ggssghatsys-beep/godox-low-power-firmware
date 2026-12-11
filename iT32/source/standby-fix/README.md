# iT32 V1.18 standby fix V2

[Released firmware and checksum](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/tag/it32-v1.18-standby-wake) · [Root-cause report](ROOT_CAUSE_V2.md) · [Verification log](verification.log)

| Item | Value |
|---|---|
| Pinned TTL Godox base SHA-256 | `2a5ee92ca47cf0057ef7a0ceaddb0321e39e89e2a1c4853b229caa2615a58824` |
| V2 SHA-256 | `a7566637dd955df54f02f0587d1a8a9fa66fdf24a0e6b583f06b6ddcfe0ddad6` |
| V2 embedded MD5 | `b2aad9c2493fdcbe5bcfbc935aec246d` at `[0xe1000, 0xe1010)` |
| Package size | 921,640 bytes |
| Added code | `[0x0809368c, 0x08093880)`, within the pinned base's erased cave |
| Overlay state | `[0x1000fa34, 0x1000fa38)`, immediately before the inherited camera state |

V2 samples the native falling-edge PC13 input as soon as the STOP ISR reaches it. A selected sample can restore the shoe interfaces while the display stays dark. The existing RTC alarm survives ordinary idle probes. The green LED pulse still runs through the native RTC maintenance code. EXTI15 stays masked in deep STOP and the native restore enables it for later sync.

The shutter veneers preserve native SP, LR, registers and flags at entry, then the IRQ accepts a qualifying shutter after native dispatch returns. The native flash-ready byte must equal 1 for acceptance. Nikon Master local OFF still uses the native RF shot. The B0, key and touch paths keep their four-source wake policy. The package retains the bilingual TTL labels and inherited 1/1024 power behavior.

The [hardware-tested V1 byte delta](hardware-v1-delta.tsv) is sufficient to reconstruct the precise failed image from the pinned base. The verifier uses it to replay the disabled-output Nikon shot and the RTC restart mechanism in V1. The hardware tester confirmed that V2 resolved the reported iT32 issues. The first shutter attempt from deep STOP still depends on a PC13 wake and on the camera sending useful traffic or sync after native restore. The hardware observations, confirmed firmware mechanisms and remaining electrical questions are recorded in the root-cause report.

## Rebuild the released image

Run from the repository root with Python 3, Git and Zig 0.16.0 on `PATH`. Set `IT32_ZIG` to the executable path when needed. The source layers use the pinned firmware from the published `it32-v1.18-role-cycle` tag. Each layer checks its input SHA-256 and MD5 seal before generating the next image. If the tag is absent in a shallow checkout, fetch it with `git fetch origin tag it32-v1.18-role-cycle`.

```sh
work=$(mktemp -d)
git show it32-v1.18-role-cycle:iT32/iT32_V1.18.bin > "$work/role-cycle.bin"
python3 -B iT32/source/halfshutter-wake/build.py \
  --base "$work/role-cycle.bin" --output "$work/halfshutter-wake/iT32_V1.18.bin"
python3 -B iT32/source/ttl-godox/build.py \
  --base "$work/halfshutter-wake/iT32_V1.18.bin" --output "$work/ttl-godox/iT32_V1.18.bin"
python3 -B iT32/source/standby-fix/build.py \
  --base "$work/ttl-godox/iT32_V1.18.bin" --output "$work/standby-fix/iT32_V1.18.bin"
git show it32-v1.18-standby-wake:iT32/iT32_V1.18.bin > "$work/released-standby.bin"
cmp "$work/standby-fix/iT32_V1.18.bin" "$work/released-standby.bin"
(cd "$work/standby-fix" && shasum -a 256 -c SHA256SUMS.txt)
```

| Layer | Output SHA-256 |
|---|---|
| [Mode switch](../role-cycle/) | `fe35016c8113d16d22de3031a6425e59f43092820e5c9f66aad41a3ef0583be0` |
| [Half-shutter and wake policy](../halfshutter-wake/) | `ee780c4a671153646109c7c5e4d63c130181fbfe63f9a370138f438eb051d0bc` |
| [TTL TX labels](../ttl-godox/) | `2a5ee92ca47cf0057ef7a0ceaddb0321e39e89e2a1c4853b229caa2615a58824` |
| Standby wake V2 | `a7566637dd955df54f02f0587d1a8a9fa66fdf24a0e6b583f06b6ddcfe0ddad6` |

## Verification

The rebuild and byte comparison run from a fresh clone. The original Unicorn suites exercise the hardware model and inherited features with the development workspace's board, UI and regression fixtures. Those suites require that fixture tree in addition to this repository. Their results are recorded in [verification.log](verification.log), including the historical Home Step timing assertion that fails identically on both images and its adapted regression that passes.

To run those suites with the original fixtures, set `IT32_FIXTURE_ROOT` to the development fixture root. Stage the role-cycle BIN and the three layer outputs under `iT32/source/<layer>/candidate/` with their standard names. Then run `python3 -Bu iT32/source/standby-fix/verify.py`. The toolchain path and firmware fixtures must be accessible from that development tree. The steps above specify all inputs for rebuilding the published BIN.
