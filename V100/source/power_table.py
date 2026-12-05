"""Extend the stock flash timing tables for the V100 patch."""

import struct


def power_table(img, addr, length, refs, *, packed=False, fixed_prefix=False, rows=1, stride=None, extra_steps=20):
    start = addr - img.base
    data = bytearray()
    mask = 0x3ff if packed else 0xffff
    for row in range(rows):
        vals = struct.unpack_from(f"<{length}H", img.original, start + 2 * length * row)
        smallest, one_stop_up = vals[0] & mask, vals[10] & mask
        ratio = smallest / one_stop_up if 0 < smallest < one_stop_up else 0.78
        extension = [
            vals[0] if fixed_prefix else (vals[0] & ~mask) | max(1, round(smallest * ratio ** (step / 10)))
            for step in range(extra_steps, 0, -1)
        ]
        entries = extension + list(vals)
        if stride is not None:
            entries += [0] * (stride - len(entries))
        data.extend(struct.pack(f"<{len(entries)}H", *entries))
    table = img.reserve(data, "Two additional manual stops in flash timing table")
    for reference in refs:
        assert struct.unpack_from("<I", img.original, reference)[0] == addr
        img.ptr(reference, table, "Expanded timing table")
