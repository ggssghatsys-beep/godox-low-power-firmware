# iT32 V1.18 TTL Protocol labels

The candidate layers three data edits onto the pinned [half-shutter-wake layer](../halfshutter-wake/) with SHA-256 `ee780c4a671153646109c7c5e4d63c130181fbfe63f9a370138f438eb051d0bc`. The inherited duplex page displays `Godox协议` and `精准线性协议` for TX in Chinese, and `Godox` and `Direct EV` for TX in English. RX retains `仅原厂` and `自动跟随` in Chinese and `Stock only` and `Auto` in English.

`ttl_font` now falls back to the native English face at `0x0806ac48`. The five Latin letters use ten to twelve pixels of width per letter and share a bottom edge with the adjacent Chinese glyphs. The [Unifont preview](evidence/unifont-preview-zh.png) ran in Unicorn with an expanded glyph table in RAM. Its 8×16 Latin glyph cells produced a smaller, thinner word. Appending the four distinct Latin glyphs to the existing font data would use 136 additional bytes and overlap 132 bytes of the drawer face beginning at `0x08097020`. The native fallback uses the existing four-byte pointer field and consumes zero cave bytes. [GNU Unifont 16.0.04 HEX](https://unifoundry.com/pub/unifont/unifont-16.0.04/font-builds/)

## Exact changed bytes

The ranges are half-open. The Chinese string has one byte at `0x08096b8e` shared by the old and new encodings, so the actual differences have two ranges.

| Flash range | File offsets | Before | After |
|---|---|---|---|
| `[0x08096b84, 0x08096b8e)` | `[0x8ab84, 0x8ab8e)` | `e58e9fe58e82e58d8fe8` | `476f646f78e58d8fe8ae` |
| `[0x08096b8f, 0x08096b90)` | `[0x8ab8f, 0x8ab90)` | `ae` | `00` |
| `[0x08096be3, 0x08096be8)` | `[0x8abe3, 0x8abe8)` | `53746f636b` | `476f646f78` |
| `[0x08096c40, 0x08096c44)` | `[0x8ac40, 0x8ac44)` | `00000000` | `48ac0608` |
| Package seal | `[0xe1000, 0xe1010)` | `ac8c48f2e77bbeece45dbe66092333c8` | `3babfb01ef4a87ba11f20c0568f0146c` |

## Reproduce

Use the [release rebuild instructions](../standby-fix/#rebuild-the-released-image) to generate the pinned parent and this candidate. The candidate is 921,640 bytes with SHA-256 `2a5ee92ca47cf0057ef7a0ceaddb0321e39e89e2a1c4853b229caa2615a58824`. The [Chinese](evidence/protocol-zh.png) and [English](evidence/protocol-en.png) captures come from the firmware LCD flush callback. The verification log records the resolved face, visible pixel count, and bounds for every target glyph occurrence. The verifier also checks TX selection, repeat taps, Back, and cold-boot persistence in both languages.

The half-shutter verifier runs from its existing sources with the new candidate as input and this data overlay included in its deterministic package reconstruction. The original regression adapter runs against the new image. The historical Home Step timing fixture is checked for parity with the parent separately from the adapted Home Step regression. [Verification log](verification.log)
