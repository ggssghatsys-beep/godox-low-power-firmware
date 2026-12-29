"""Re-link the UI and record the entry offsets in the same directory."""
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
def build():
    with TemporaryDirectory(dir=HERE) as tmp:
        elf=Path(tmp)/'grid.elf'
        env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR=tmp+'/global',ZIG_LOCAL_CACHE_DIR=tmp+'/local',TMPDIR=tmp)
        subprocess.run([HERE.parent/'toolchain/ziglang/zig','cc','-target','thumb-freestanding-eabi',
            '-mcpu=cortex_m4','-Oz','-ffreestanding','-fno-builtin','-fno-stack-protector','-nostdlib',
            '-Wl,--no-gc-sections','-g','-Wl,-T,grid.ld','-Wl,-e,install','grid.c','-o',elf],cwd=HERE,env=env,check=True)
        b=elf.read_bytes()
        start,=struct.unpack_from('<I',b,32)
        size,count=struct.unpack_from('<HH',b,46)
        sections=[struct.unpack_from('<10I',b,start+i*size) for i in range(count)]
        [s]=[s for s in sections if s[2]&2 and s[5]]
        assert s[3]==0x0808e800 and 0<s[5]<=0x9058
        code=b[s[4]:s[4]+s[5]]
        entries={}
        for s in sections:
            if s[1]!=2: continue
            strings=sections[s[6]][4]
            for p in range(s[4],s[4]+s[5],s[9]):
                name,address=struct.unpack_from('<II',b,p)
                name+=strings
                key=b[name:b.index(0,name)].decode()
                if key in ('prev','next','install'): entries[key]=address&~1
        assert len(entries)==3
        (HERE/'grid.bin').write_bytes(code)
        (HERE/'entries.json').write_text(json.dumps(dict(sha256=hashlib.sha256(code).hexdigest(),
                                                         **entries),indent=2)+'\n')

if __name__=='__main__': build()
