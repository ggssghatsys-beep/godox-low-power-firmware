"""Capture the iT32 V1.18 patched sender through the native RGB565 flush."""
from pathlib import Path
import sys, hashlib, struct
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(ROOT.parent/'2026-12-08/gen/work/toolchain'), str(ROOT/'it32-exit-tests'), str(ROOT/'it32-ui-work/drawer-icons')]
from lifecycle import Board
from replay import png
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2

image = (ROOT/'it32-auto-off/manual-wake/candidate/iT32_V1.18.bin').read_bytes()
assert hashlib.sha256(image).hexdigest() == 'f4eb6127f04585160cf52db9c3c8a8a791489bd082c501519fa82400400c9e4a'
for mount in (1, 3):
    board = Board(image, mount=mount)
    board.call(0x08042f54)
    timer = board.get(board.u.reg_read(UC_ARM_REG_R0) + 4, 4)
    board.put(0x20001f58, 0x08042f49, 4)
    frame = bytearray(320*172*2)
    def flush(u, *_):
        x,y,r,b = struct.unpack('<4h', u.mem_read(u.reg_read(UC_ARM_REG_R1), 8))
        width = (r-x+1)*2
        for i in range(b-y+1):
            at = ((y+i)*320+x)*2
            frame[at:at+width] = u.mem_read(u.reg_read(UC_ARM_REG_R2)+i*width, width)
    board.u.hook_add(UC_HOOK_CODE, flush, begin=0x08042f48, end=0x08042f48)
    for _ in range(24): board.poll()
    for x,down in ((316,1),(230,1),(180,0)): board.touch(x,80,down)
    assert board.get(0x1000fda3)
    for _ in range(25): board.poll()
    board.call(0x08032234,timer)
    assert any(frame)
    png(HERE/f'evidence/it32-zoom-mount{mount}.png', frame)
