"""iT32R V1.02 X5 HSS indicator. Adapted from upstream hss-display/sync.S."""
from hashlib import sha256
from struct import unpack_from
import re
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "power"))
from manual_r import BASE, SHA, assemble
from build_ring import branch

HEAP = 0x3f2ee
SITES = {
    0x1d8a2: "80481a21017098f800000528",
    0x4887e: "99f80e1098f80e00814204bf",
    0x48ab8: "98f80e00012802d09af80010",
    0x4d80e: "012805d0022871d01cf0030f",
}


def install(img):
    """Call after RX. Return the address of the two display state bytes."""
    if not __debug__ or img.base != BASE or sha256(img.original).hexdigest() != SHA:
        raise ValueError("Expected iT32R V1.02 with assertions enabled")
    for at, signature in SITES.items():
        expected = bytes.fromhex(signature)
        assert img.data[at:at + len(expected)] == expected, hex(at)
    for at, value in [(0x1daa4,0x20000b4c), (0x48a20,0x2000083e),
                      (0x4dbc4,0x20000be7), (0x3f300,0x10000000)]:
        assert unpack_from("<I", img.data, at)[0] == value
    inst = img.instruction(HEAP)
    assert inst.mnemonic in ("movw", "mov.w") and inst.size == 4
    match = re.fullmatch(r"r1, #(0x[0-9a-f]+)", inst.op_str)
    assert match
    limit = int(match[1], 16)
    assert 0xf000 <= limit <= 0x10000 and limit % 8 == 0
    # R scatter loader clears all 64 KiB of CCM. Keep the existing RX state
    # above this new reservation. Never place UI flags in the actual heap.
    shown = 0x10000000 + limit - 8
    size = img.assemble(HEAP, f"movw r1, #{limit-8}")
    assert len(size) == 4
    img.change(HEAP, size, "Reserve aligned X5 display state below RX state")
    assert img.instruction(HEAP).op_str == f"r1, #{limit-8:#x}"

    def hook(at, src, name):
        dst = img.reserve(assemble(BASE + img.free, src), name)
        code = branch(BASE + at, BASE + dst, at != 0x4d80e)
        img.change(at, code, name)
        assert img.instruction(at).op_str == f"#{BASE+dst:#x}"

    # Resume at original STRB. The OEM status byte and its writer are unchanged.
    hook(0x1d8a2, f"""
        ldr r0, ={shown+1:#x}
        movs r1, #1
        strb r1, [r0]
        ldr r0, =0x20000b4c
        movs r1, #0x1a
        bx lr
    """, "Observe native X5 HSS report")
    hook(0x4887e, f"""
        push {{r2,r3}}
        movs r2, #0
        ldr r3, =0x20000a23
        ldrb r0, [r3]
        cbnz r0, attached
        ldr r3, ={shown+1:#x}
        strb r2, [r3]
        b compare
    attached:
        ldr r3, =0x2000083e
        ldrb r0, [r3]
        cbnz r0, compare
        ldr r3, =0x20000afb
        ldrb r0, [r3]
        ands r0, #3
        cmp r0, #1
        bhi compare
        ldr r3, =0x20000b58
        ldrb r0, [r3]
        cmp r0, #1
        beq compare
        ldr r3, =0x2000010b
        ldrb r2, [r3]
        cbnz r2, active
        ldr r3, =0x20000b4c
        ldrb r0, [r3]
        cmp r0, #0x1a
        bne compare
        ldr r3, ={shown+1:#x}
        ldrb r2, [r3]
        b compare
    active:
        movs r2, #1
    compare:
        ldr r3, ={shown:#x}
        ldrb r0, [r3]
        cmp r2, r0
        strb r2, [r3]
        ite eq
        ldrbeq.w r1, [r9,#14]
        movne r1, #255
        pop {{r2,r3}}
        bx lr
    """, "Repaint sync indicator only on displayed state changes")
    hook(0x48ab8, f"""
        ldr r0, ={shown:#x}
        ldrb r0, [r0]
        cmp r0, #0
        it eq
        ldrbeq.w r0, [r8,#14]
        bx lr
    """, "Read X5 sync indicator or OEM sync value")
    hook(0x4d80e, f"""
        push {{r0,r1}}
        ldrb.w r1, [r8]
        cmp r1, #1
        bne original
        ldr r1, ={shown:#x}
        ldrb r1, [r1]
        cbz r1, original
        pop {{r0,r1}}
        cmp r0, #0
        bne try_manual
        b.w @{BASE+0x4d990:#x}
    try_manual:
        cmp r0, #1
        bne other
        b.w @{BASE+0x4d84a:#x}
    original:
        pop {{r0,r1}}
        cmp r0, #1
        bne other
        b.w @{BASE+0x4d81e:#x}
    other:
        b.w @{BASE+0x4d812:#x}
    """, "Keep native X5 TTL and manual sync labels visible")
    return shown
