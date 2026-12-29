"""Rebuild radio.bin with the workspace Zig cross-compiler."""
import os
import struct
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent


def rebuild():
    with TemporaryDirectory(dir=HERE) as tmp:
        elf = Path(tmp, 'radio.elf')
        env = dict(os.environ, ZIG_GLOBAL_CACHE_DIR=tmp+'/global', ZIG_LOCAL_CACHE_DIR=tmp+'/local')
        subprocess.run([HERE.parent/'toolchain/ziglang/zig', 'cc', '-target', 'thumb-freestanding-eabi',
                        '-mcpu=cortex_m4', '-Oz', '-g', '-ffreestanding', '-fno-builtin', '-nostdlib',
                        '-fno-stack-protector', '-Wl,-T,radio.ld', '-Wl,-e,dispatch',
                        'hooks.S', 'phase.c', '-o', elf], check=True, cwd=HERE, env=env)
        raw = elf.read_bytes()
        offset, = struct.unpack_from('<I', raw, 32)
        size, count, _ = struct.unpack_from('<HHH', raw, 46)
        sections = [struct.unpack_from('<10I', raw, offset+i*size) for i in range(count)]
        [sec] = [s for s in sections if s[2] & 2 and s[5]]
        assert sec[3] == 0x0808d300
        (HERE/'radio.bin').write_bytes(raw[sec[4]:sec[4]+sec[5]])
        for s in sections:
            if s[1] == 2:
                strings = sections[s[6]][4]
                for pos in range(s[4], s[4]+s[5], s[9]):
                    name, value = struct.unpack_from('<II', raw, pos)
                    name += strings
                    if raw[name:raw.index(b'\0',name)] in (b'dispatch', b'fifo_byte'):
                        print(raw[name:raw.index(b'\0',name)].decode(), hex(value & ~1))


if __name__ == '__main__':
    rebuild()
