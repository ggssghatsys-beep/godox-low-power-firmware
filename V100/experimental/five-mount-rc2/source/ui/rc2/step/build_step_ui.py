"""Build equal-length reversible Step edits against a pinned gesture RC2."""
import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PORT = HERE.parents[2]
PARENT = HERE.parent/'gesture/candidate'
sys.path[:0] = [str(PORT/'groups/select-light'), str(PORT/'space/power'),
                str(PORT.parent.parent/'2026-12-08/gen/work/toolchain')]
import build_select as linker
from build_cap import LAYOUT, SITES, dis, literal, target
from build_ui import BASE, branch
from step_edits import apply

PINS = dict(F='7bd40a74abfdfb39c83e09dc309bc5a993500213c5faf729d7a09861513660bf',
            C='d7af8a7a46fb30f96b6c77233284dc99591af102d3685d6dccb6fb8a842c36bb',
            N='088fe9e712b3475ae25e32d2fd8be17c2d92c00d0bab8ade25ca5b5a4a1ab67a',
            O='65ccdfb240f42cb63f96d1f8d26053162aec60c8f285db4d2b54e75e5d64f793',
            S='dc056377e79a2c10cc061acc242a0f07d82b2c96f28c01cb798709b4eed04c93')
READ = dict(F=0x2ff84,C=0x2fea8,N=0x2f6d4,O=0x2f488,S=0x2fff4)
EVENT = dict(F=0x2dfc8,C=0x2dee8,N=0x2d718,O=0x2d4cc,S=0x2e038)


def build(m, reserves=()):
    file,=PARENT.glob(f'V100{m}_*.bin')
    image=file.read_bytes()
    assert linker.sha(image)==PINS[m]
    rc1=(linker.PARENT/file.name).read_bytes()
    assert linker.sha(rc1)==linker.PINS[m]
    defs,_,_=linker.prepare(m,rc1)
    profile=linker.record('link/page/native.json')[m]
    k=LAYOUT[m][0]
    assert literal(image,k+0x40)==BASE+SITES[m][0]-0x40+1
    assert BASE+target(image,k+0x44)+1==defs['listen']
    # The detail builder's first roller sets selection via this same OEM ABI.
    abi=linker.record(f'space/power/candidate-cap/{m}/overlay.json')['start']
    defs.update(ui=profile['ram']['ui'], encoder_device=profile['ram']['group']-8,
                touch_device=profile['ram']['group']-12,
                active_cap=BASE+int(abi,0)+1,stride=0x2000005a,
                send_event=BASE+EVENT[m]+1,native_read=BASE+target(image,READ[m])+1,
                roller_select=BASE+target(image,k-0x26)+1,
                set_text_color=BASE+target(image,k-0xe8)+1)
    payload=next(e for e in linker.record(f'link/step/candidate/{m}.json')['edits'] if e['name']=='step_payload')
    lo=int(payload['offset'],0)
    nav,=[x.address for x in dis(image,lo,len(payload['after'])//2) if x.mnemonic=='b.w' and int(x.op_str[1:],0)+BASE+1==defs['navigate']]
    # Stay out of all drawer/picture regions. These decoded resource tails
    # start strictly after the last byte emitted by their RC1 components.
    regions=[]
    claims=linker.record('space/reservations.json')['reservations'][m]
    rc1_edits=linker.record('integration/ordinary-rc1/manifest.json')[m]['edits']
    for c in claims:
        if c['owner'] not in ('linked-manual-power','role-step','multi'): continue
        start,end=c['start'],c['end']
        used=max(e['end'] for e in rc1_edits if e['component'] not in ('pictures','pictures-rle')
                 and e['start']<end and start<e['end'])
        start=(used+3)&~3
        if start<end: regions.append((start,end))
    regions.sort()

    for a,b in reserves:
        regions=[(l,h) for lo,hi in regions for l,h in [(lo,min(hi,a)),(max(lo,(b+3)&~3),hi)] if h>l]
    for a,b in regions: assert image[a:b]==b'\xff'*(b-a)
    with tempfile.TemporaryDirectory() as name:
        tmp=Path(name)
        # Reuse the repository's scatter linker and ELF section checks.
        old=linker.HERE,linker.SOURCES
        try:
            linker.HERE,linker.SOURCES=HERE,('step.c','arrow.S')
            defs['install_select_light']=defs['listen'] # linker entry only
            parts,syms=linker.link(m,tmp,defs,regions,os.getenv('V100_CLANG','clang'),os.getenv('V100_ZIG',linker.WORK/'toolchain/ziglang/zig'))
        finally: linker.HERE,linker.SOURCES=old
    for name,at,bl in [('step_install',k+0x44,True),('step_read',READ[m],True),('step_from_drawer',nav,False)]:
        parts.append((name,at,branch(at,(syms[name]&~1)-BASE,bl)))
    edits=[dict(section=name,start=at,end=at+len(data),before=image[at:at+len(data)].hex(),after=data.hex()) for name,at,data in sorted(parts,key=lambda row:row[1])]
    out=apply(image,edits)
    assert apply(out,edits,True)==image
    return out,dict(model=m,file=file.name,parent_sha256=PINS[m],sha256=linker.sha(out),edits=edits)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--models',default='FCNOS')
    p.add_argument('--reserve',action='append',default=[],metavar='START:END')
    p.add_argument('--out',type=Path,default=HERE/'candidate')
    args=p.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    for m in args.models:
        data,rec=build(m,[tuple(int(n,0) for n in arg.split(':')) for arg in args.reserve]);(args.out/rec['file']).write_bytes(data)
        (args.out/f'{m}.json').write_text(json.dumps(rec,indent=2)+'\n');print(m,rec['sha256'])
