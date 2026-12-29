"""Reassemble step.S, verify the embedded code and build an R2 candidate."""
import hashlib
import os
from pathlib import Path
import subprocess
from glyph import generate
from overlay import apply, CODE

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
R2 = WORK/'dec-ui/r2/iT32_V1.18.bin'
R2_SHA = 'caa293f1f6d3d5d31ec0b2c558219a9dc89a0bb158533873834d50a66ca2936e'


def main():
    assert (HERE/'chang.inc').read_text() == generate()
    scratch = HERE/'.build'
    scratch.mkdir(exist_ok=True)
    env = dict(os.environ, TMPDIR=str(scratch), ZIG_GLOBAL_CACHE_DIR=str(scratch/'global'),
               ZIG_LOCAL_CACHE_DIR=str(scratch/'local'))
    zig = os.environ.get('ZIG',str(WORK/'toolchain/ziglang/zig'))
    elf, raw = scratch/'step.elf', scratch/'step.bin'
    subprocess.run([zig,'cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4','-nostdlib',
                    '-Wl,-T,step.ld','-Wl,-e,configure','step.S','-o',elf], cwd=HERE,env=env,check=True)
    subprocess.run([zig,'objcopy','-O','binary','--only-section=.text',elf,raw],env=env,check=True)
    assert raw.read_bytes() == CODE
    image = bytearray(R2.read_bytes())
    assert hashlib.sha256(image).hexdigest() == R2_SHA
    apply(image)
    image[0xe1000:0xe1010] = hashlib.md5(image[:0xe1000]).digest()
    (HERE/'iT32_V1.18.bin').write_bytes(image)
    print(hashlib.sha256(image).hexdigest(),len(CODE),'bytes')

if __name__ == '__main__':
    main()
