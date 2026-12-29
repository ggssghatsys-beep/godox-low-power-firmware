"""Build the normal UI, layer verified menu/Multi edits, preserve and measure the free window."""
import argparse
import hashlib
import json
import runpy
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
HERE = Path(__file__).resolve().parent
WORK = HERE.parent
sys.path.insert(0,str(WORK/'model-light-fw'))
from build import BASE, START, END, DIGEST, build, sha, check
from simulate import verify_package
BASELINE = WORK/'space50-impl/menu2-space50.bin'
BASE_SHA = '6bf145a9e62532d6faec6f8ca3c957fdb3ebf1c9cfa196f7a43c3176ccc88eb3'
LAYERS = ('menu-iteration','multi-iteration','sr-iteration','journal-iteration')

def changes(before,after):
    start=None
    for i,(a,b) in enumerate(zip(before,after)):
        if a!=b and start is None:
            start=i
        elif a==b and start is not None:
            yield start,i
            start=None
    if start is not None:
        yield start,len(before)

def integrate(out, layers=LAYERS):
    out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out) as folder:
        stage=Path(folder)
        build(SimpleNamespace(base=BASELINE, base_sha=BASE_SHA, menu=WORK/'drawer50/menu2.bin',
                              zig=WORK/'toolchain/ziglang/zig',out=stage))
        verify_package(stage,BASELINE)
        meta=json.loads((stage/'manifest.json').read_text())
        key='iT32_V1.18.bin'
        image=bytearray((stage/key).read_bytes())
        meta['model_sha256']=sha(image)
        model_end=START+meta['payload_bytes']
        log={}
        covered=set()
        window_used=set()
        for name in layers:
            layer=runpy.run_path(str(WORK/name/'overlay.py'))
            before=bytes(image)
            layer['apply'](image)
            check(len(image)==len(before),'layer resized image')
            spans=list(changes(before,image))
            check(len(spans)>0, name+' produced no changes')
            deltas=[]
            for lo,hi in spans:
                check(hi<=0xa0000,'unexpected change in X5, checksum or footer')
                check(hi+BASE<=START or lo+BASE>=model_end,'layer overlaps model payload')
                check(not covered.intersection(range(lo,hi)),'layers overlap')
                covered.update(range(lo,hi))
                window_used.update(range(max(model_end,lo+BASE),min(END,hi+BASE)))
                deltas.append({'address':hex(BASE+lo),'size':hi-lo,'before':before[lo:hi].hex(),'after':image[lo:hi].hex()})
            payload=layer.get('CODE')
            address=layer.get('START')
            if isinstance(address,int) and isinstance(payload,bytes) and START<=address<END:
                check(address>=model_end and address+len(payload)<=END,'payload outside allocation')
                check(image[address-BASE:address-BASE+len(payload)]==payload,'payload mismatch')
                window_used.update(range(address,address+len(payload)))
            log[name]=deltas
        image[DIGEST:DIGEST+16]=hashlib.md5(image[:DIGEST]).digest()
        check(image[0xa0000:DIGEST]==BASELINE.read_bytes()[0xa0000:DIGEST],'X5 mismatch')
        free_start=max(window_used)+1 if window_used else model_end
        check(image[free_start-BASE:END-BASE]==b'\xff'*(END-free_start),'unexpected data in tail')
        meta.update(sha256=sha(image),layers=list(layers),integration=log,contiguous_tail_start=hex(free_start),
                    contiguous_tail_bytes=END-free_start)
        (stage/'manifest.json').write_text(json.dumps(meta,indent=2)+'\n')
        (stage/key).write_bytes(image)
        for f in ('model.elf','manifest.json',key):
            (stage/f).replace(out/f)
        print(f'{meta["sha256"]}  {out/key}\n{END-free_start} B contiguous FF at end of model window')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    integrate(p.parse_args().out)
