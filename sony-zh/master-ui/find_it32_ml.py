import os, sys
from pathlib import Path
sys.path.insert(0, '/working_dir/c_e1d674334312872d/repo/sony-zh')
sys.path.insert(0, '/working_dir/c_e1d674334312872d/repo/sony-zh/master-ui')
os.environ['REPO'] = '/working_dir/c_e1d674334312872d/repo'
os.environ['LAB'] = '/tmp/lab'

from uiscan import board, drawer
import lab
from unicorn import UC_HOOK_MEM_READ
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_LR
from PIL import Image, ImageChops
import numpy as np

H = Path('/working_dir/c_e1d674334312872d/repo/sony-zh/master-ui')
OUT = Path('/working_dir/c_6e073d1838560b38/artifacts/file_generation/ttl=63d/intermediate')
paths = {
    0: H / 'output/it/iT32/iT32_V1.18.bin',
    1: H / 'output/it/iT32R/iT32R_V1.02.bin',
}

for r, name in [(0, 'iT32'), (1, 'iT32R')]:
    imgs = {}
    for m, mname in [(1, 'Gr'), (2, 'Multi')]:
        b = board(r, 1, m, path=paths[r], mount=3)
        b.dir = OUT
        drawer(b, 162)
        reads = []
        mode_addr = lab.ram(0x20000af9) if r else 0x20000af9
        def on_read(uc, access, addr, size, val, ud):
            pc = uc.reg_read(UC_ARM_REG_PC)
            lr = uc.reg_read(UC_ARM_REG_LR)
            reads.append((hex(pc), hex(lr), hex(addr), uc.mem_read(addr, 1)[0]))
        hk = b.u.hook_add(UC_HOOK_MEM_READ, on_read, begin=mode_addr, end=mode_addr)
        b.tap(80, 45)
        b.settle(5)
        b.u.hook_del(hk)
        b.capture(f'check_ml4_{name}_{mname}')
        imgs[mname] = Image.open(OUT / f'check_ml4_{name}_{mname}.png').convert('RGB')
        if m == 2:
            seen = []
            for x in reads:
                if x not in seen:
                    seen.append(x)
            print(f"  {name} Multi mode_addr({hex(mode_addr)}) reads during ML tap:", seen)
    diff = np.array(ImageChops.difference(imgs['Gr'], imgs['Multi']))
    changed = int(np.count_nonzero(diff.any(axis=-1)))
    print(f"{name} Gr vs Multi ML diff: total_px={changed}")
