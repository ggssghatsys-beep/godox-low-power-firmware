from pathlib import Path
import tempfile, struct, os, subprocess
here=Path(__file__).resolve().parent
with tempfile.TemporaryDirectory(dir=here) as tmp:
    elf=Path(tmp)/'groups.elf'
    env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR=tmp+'/global',ZIG_LOCAL_CACHE_DIR=tmp+'/local',TMPDIR=tmp)
    subprocess.run([here.parent/'toolchain/ziglang/zig','cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4',
                    '-Oz','-ffreestanding','-fno-builtin','-fno-stack-protector','-nostdlib','-Wl,-T,groups.ld',
                    '-Wl,-e,group_modes','groups.S','-o',elf],cwd=here,env=env,check=True)
    b=elf.read_bytes()
    start,=struct.unpack_from('<I',b,32)
    size,count=struct.unpack_from('<HH',b,46)
    sections=[struct.unpack_from('<10I',b,start+i*size) for i in range(count)]
    [s]=[s for s in sections if s[2]&2 and s[5]]
    assert s[3]==0x0808df20 and 0<s[5]<=224
    (here/'groups.bin').write_bytes(b[s[4]:s[4]+s[5]])
