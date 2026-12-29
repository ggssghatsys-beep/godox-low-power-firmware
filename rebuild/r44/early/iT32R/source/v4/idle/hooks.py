"""Checked R V1.02 dispatcher and TIM6 tails for the V4 link step."""
from integrate import BASE,wide

def install(img,syms):
    assert img.base==BASE and __debug__
    at=0x49d08
    assert bytes(img.data[at:at+8])==bytes.fromhex("207810f0080fddd0")
    assert int.from_bytes(img.data[0x49dcc:0x49dd0],"little")==0x2000009c
    code=bytes.fromhex("20780007")+wide(at+4,syms["select_idle"]-BASE,"bpl.w")
    img.change(at,code,"Run guarded R idle after testing maintenance bit 3")
    assert img.instruction(at+2).op_str=="r0, r0, #0x1c"
    at=0x23cb2
    assert bytes(img.data[at:at+4])==bytes.fromhex("ebf7d2bf")
    assert img.instruction(at).op_str=="#0x801bc5a"
    for delta,sig in [(0,'70b50446'),(12,'11f0020f'),(70,'11f0040f'),(128,'11f0080f'),
                      (186,'11f0100f'),(244,'11f0010f'),(274,'11f0800f'),(300,'20680169')]:
        assert img.data[0xfc5a+delta:0xfc5e+delta]==bytes.fromhex(sig)
    img.change(at,wide(at,syms["tim6_tail"]-BASE,"b.w"),"Keep native IRQ54 prologue and R HAL continuations")
