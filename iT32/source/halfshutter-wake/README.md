# iT32 V1.18 half-shutter and wake policy

This layer protects manual output below a camera's reported floor during hotshoe metering. It limits display wake and inactivity timer resets to validated touch, physical keys, hotshoe half-shutter and hotshoe sync. The later standby-fix layer updates the sync and STOP paths.

[Rebuild instructions](../standby-fix/#rebuild-the-released-image) · [Disassembly audit](AUDIT.md) · [Development specification](IT32_WAKE_SPEC.md) · [Verification log](verification.log)

The sealed output has SHA-256 `ee780c4a671153646109c7c5e4d63c130181fbfe63f9a370138f438eb051d0bc` and embedded MD5 `ac8c48f2e77bbeece45dbe66092333c8`.
