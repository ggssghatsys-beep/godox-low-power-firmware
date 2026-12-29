"""Compose onto a hash-pinned role-idle descendant without rebuilding other overlays."""
import argparse
from hashlib import md5, sha256
from pathlib import Path
from subprocess import run
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'it32-preset-page'))
import build as pkg

ROLE = HERE.parent / 'role-idle/candidate/iT32_V1.18.bin'
OEM = pkg.WORK / 'wake2/power/vendor.bin'
ROLE_PIN = 'd59391df37af291ab497445032151eba8aad6296d9e836c12b837ab338a70a03'
OEM_PIN = '34667d1b2b9dabad7b368cd8c711ad56520b327eddf34e76273cef9985705dc2'
START = 0x08095d00

def checked(path, pin):
    data = path.read_bytes()
    assert sha256(data).hexdigest() == pin and len(data) == pkg.BODY + 40, path
    assert md5(data[:pkg.BODY]).digest() == data[pkg.BODY:pkg.BODY+16], path
    return data

def compose(path, pin, out):
    parent = checked(path, pin)
    role = checked(ROLE, ROLE_PIN)
    oem = checked(OEM, OEM_PIN)
    symbols = dict(rtc_rearm=0x08059de0, read_pin=0x0801a250, local_wake=0x08095918,
                   old_decision=0x0809547c, maintenance=0x0802ef72, rearm=0x0802eee8, restore=0x0802f034)
    # The TTL overlay owns heap initialization and a receiver hook. Check the
    # original power-policy routines called here independently of those edits.
    for lo,hi in ((0x08095478,0x08095496),(0x08095918,0x08095b00)):
        a,b = lo-pkg.BASE,hi-pkg.BASE
        assert role[a:b] == parent[a:b]
    with TemporaryDirectory() as tmp:
        ld = Path(tmp)/'wake.ld'
        elf = ld.with_suffix('.elf')
        ld.write_text(f'SECTIONS {{ .wake {START:#x} : {{ *(.text*) }} }}\n' +
                      ''.join(f'{k} = {v|1:#x};\n' for k,v in symbols.items()))
        run([pkg.WORK/'toolchain/ziglang/zig','cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4',
             '-nostdlib','-Wl,-e,arm',f'-Wl,-T,{ld}',HERE/'wake.S','-o',elf],check=True)
        sections, targets = pkg.contents(elf)
    assert list(sections) == [START] and len(sections[START]) <= 0x300
    edits = [(START,b'\xff'*len(sections[START]),sections[START])]
    for addr,target,call in ((0x0802ef28,'arm',True),(0x080168c2,'sample_irq',True),
                             (0x0802ef4a,'decide',False),(0x0802f030,'sampled',False),
                             (0x0801686c,None,False),(0x0801690c,None,False)):
        off = addr-pkg.BASE
        new = pkg.branch(addr,targets[target],call) if target else oem[off:off+4]
        edits.append((addr,role[off:off+4],new))
    image = bytearray(parent)
    pkg.apply(image,edits)
    digest = pkg.seal(image,parent)
    out.mkdir(exist_ok=True,parents=True)
    file = out/'iT32_V1.18.bin'
    file.write_bytes(image)
    file.with_name('SHA256SUMS.txt').write_text(f'{digest}  {file.name}\n')
    print(f'{pin} -> {digest}  {file}')

if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('parent',type=Path)
    cli.add_argument('sha256')
    cli.add_argument('output_directory',type=Path)
    args = cli.parse_args()
    compose(args.parent,args.sha256,args.output_directory)
