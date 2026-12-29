from pathlib import Path
import tempfile, struct, os, subprocess
here=Path(__file__).resolve().parent
with tempfile.TemporaryDirectory(dir=here) as tmp:
    elf=Path(tmp)/'radio.elf'
    env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR=tmp+'/global',ZIG_LOCAL_CACHE_DIR=tmp+'/local',TMPDIR=tmp)
    subprocess.run([here.parent/'toolchain/ziglang/zig','cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4',
                    '-Oz','-ffreestanding','-fno-builtin','-fno-stack-protector','-nostdlib','-Wl,-T,radio.ld',
                    '-Wl,-e,api','hooks.S','radio.c','-o',elf],cwd=here,env=env,check=True)
    b=elf.read_bytes()
    start,=struct.unpack_from('<I',b,32)
    size,count=struct.unpack_from('<HH',b,46)
    sections=[struct.unpack_from('<10I',b,start+i*size) for i in range(count)]
    allocated=sorted((s for s in sections if s[2]&2 and s[5]),key=lambda s:s[3])
    aux,main=allocated
    assert aux[3]==0x0808d500 and 0<aux[5]<=0x600
    assert main[3]==0x0808e000 and 44<main[5]<=2048
    for s,name in [(aux,'link.bin'),(main,'radio.bin')]:
        (here/name).write_bytes(b[s[4]:s[4]+s[5]])
