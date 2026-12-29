"""Stack the step and Multi overlays on the released R2, preserving the X5 and vendor footer."""
import argparse
import hashlib
import json
import runpy
import sys
from pathlib import Path

WORK = Path(__file__).resolve().parents[1]
BASE = 0x0800c000
END = 0x08097858
BODY = 0xe1000
SHA = 'caa293f1f6d3d5d31ec0b2c558219a9dc89a0bb158533873834d50a66ca2936e'

def merge(out):
    original=(WORK/'dec-ui/r2/iT32_V1.18.bin').read_bytes()
    assert hashlib.sha256(original).hexdigest()==SHA and len(original)==0xe1028
    image=bytearray(original)
    occupied=set()
    stats={}
    for name in ('step-nonmaster','multi-ext-rf','multi-ext-ui','idle-fast'):
        folder=WORK/name
        before=bytes(image)
        sys.path.insert(0,str(folder))
        try:
            runpy.run_path(str(folder/'overlay.py'))['apply'](image)
        finally:
            sys.path.pop(0)
        changed={i for i,(a,b) in enumerate(zip(before,image)) if a!=b}
        assert len(image)==len(before) and changed and max(changed)<0xa0000
        assert not occupied.intersection(changed)
        occupied.update(changed)
        stats[name]=len(changed)
    assert image[0xa0000:]==original[0xa0000:]
    image[BODY:BODY+16]=hashlib.md5(image[:BODY]).digest()
    hi=END-BASE
    last=max(i for i in range(0x0808db6c-BASE,hi) if image[i]!=255)
    stats.update(sha256=hashlib.sha256(image).hexdigest(),contiguous_ff_bytes=hi-last-1,
                 tail_after_last_non_ff=hex(BASE+last+1))
    stats['symbols']=json.loads((WORK/'dec-ui/r2/manifest.json').read_text())['symbols']
    out.mkdir(parents=True,exist_ok=True)
    (out/'iT32_V1.18.bin').write_bytes(image)
    (out/'manifest.json').write_text(json.dumps(stats,indent=2)+'\n')
    print({k:v for k,v in stats.items() if k != 'symbols'})

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('out',type=Path)
    merge(p.parse_args().out)
