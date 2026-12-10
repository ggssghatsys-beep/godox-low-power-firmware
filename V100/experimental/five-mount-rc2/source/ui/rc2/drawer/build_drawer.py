"""Relink the mount-specific drawer layer within decoded RC1 resource tails."""
from pathlib import Path
import argparse, json, os, sys, tempfile
HERE = Path(__file__).resolve().parent
PORT = HERE.parents[2]
SHARED = PORT/'groups/select-light'
sys.path[:0] = [str(SHARED), str(PORT.parent.parent/'2026-12-08/gen/work/toolchain')]
import build_select as linker


from profile_drawer import profile


def make_layer(model, image, spans, *, sync_site, sync_target):
    if not __debug__: raise RuntimeError('preimage checks require assertions enabled')
    defs,site,_,guards=profile(model,linker,PORT)
    regions=sorted(spans)
    prev=0
    for lo,hi in regions:
        assert prev<=lo<hi<=len(image) and lo%4==0 and image[lo:hi]==b'\xff'*(hi-lo),(model,lo,hi)
        prev=hi
    expected=linker.branch(site,(defs['install_step']&~1)-linker.BASE,True)
    assert image[site:site+4]==expected,(model,'step_install_call',hex(site))
    guards['sync']=(sync_site,sync_target&~1)
    for key,(at,target) in guards.items():
        assert 0<=at<=len(image)-4 and target-linker.BASE in range(len(image))
        assert image[at:at+4]==linker.branch(at,target-linker.BASE,True),(model,key,hex(at))
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)
        # The existing scatter linker takes its source list relative to HERE.
        for path in [HERE/'drawer.c', HERE/'picker_rc2.c', HERE/'cjk_font.S', SHARED/'backend.c', SHARED/'backend.h', SHARED/'backend_profile.h']:
            (work/path.name).symlink_to(path)
        shim=(SHARED/'shim.c').read_text()
        gate='if (!g || !select_light_available()) return;'
        assert shim.count(gate)==1
        (work/'producer.c').write_text('#define install_select_light install_picker\n'+shim.replace(gate,'if (!g) return;'))
        old=linker.HERE,linker.SOURCES
        linker.HERE=work
        linker.SOURCES=('drawer.c','producer.c','picker_rc2.c','backend.c','cjk_font.S')
        try: parts, symbols=linker.link(model,work,defs,regions,os.getenv('V100_CLANG','clang'),os.getenv('V100_ZIG',linker.WORK/'toolchain/ziglang/zig'))
        finally: linker.HERE,linker.SOURCES=old
    parts.append(('step_install_call',site,linker.branch(site,(symbols['install_select_light']&~1)-linker.BASE,True)))
    for entry,(at,target) in guards.items():
        parts.append((entry+'_role_availability',at,bytes.fromhex('012000bf')))
    result=bytearray(image)
    edits=[]
    prev=0
    for section,start,data in sorted(parts,key=lambda item:item[1]):
        end=start+len(data)
        assert prev<=start<end<=len(image) and result[start:end]==image[start:end]
        prev=end
        edits.append(dict(section=section,start=start,end=end,before=image[start:end].hex(),after=data.hex()))
        result[start:end]=data
    return edits,symbols


def build(reserves, output, model='F'):
    defs,site,regions,guards=profile(model,linker,PORT)
    path,=(HERE.parent/'pictures/candidate').glob(f'V100{model}_*.bin')
    image=path.read_bytes()
    hashes=dict(line.split()[::-1] for line in (path.parent/'SHA256SUMS.txt').read_text().splitlines())
    assert linker.sha(image)==hashes[path.name]
    pic=linker.record('ui/rc2/gesture/firmware/picture-reserve.json')[model]
    reserves=[(int(pic['file_start'],0),int(pic['file_end_exclusive'],0)),*reserves]
    for low,high in reserves:
        assert 0<=low<high<=len(image)
        regions=[(a,b) for lo,hi in regions for a,b in ((lo,min(hi,low)),(max(lo,(high+3)&~3),hi)) if a<b]
    at,target=guards['sync']
    edits,syms=make_layer(model,image,regions,sync_site=at,sync_target=target)
    result=bytearray(image)
    for edit in edits: result[edit['start']:edit['end']]=bytes.fromhex(edit['after'])
    output.mkdir(exist_ok=True,parents=True)
    (output/path.name).write_bytes(result)
    manifest=dict(model=model,file=path.name,parent_sha256=linker.sha(image),sha256=linker.sha(result),edits=edits,
                  reserves=reserves,regions=regions,guards=guards,symbols={k:syms[k] for k in (*defs,'install_select_light','install_picker','select_light_open') if k in syms})
    (output/f'{model}.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(model,manifest['sha256'],flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--reserve',action='append',default=[],metavar='START:END',help='additional file offsets to exclude')
    p.add_argument('--out',type=Path,default=HERE/'candidate')
    p.add_argument('--models',default='FCNOS')
    args=p.parse_args()
    assert HERE in args.out.resolve().parents
    for model in args.models: build([tuple(int(v,0) for v in s.split(':')) for s in args.reserve],args.out,model)
