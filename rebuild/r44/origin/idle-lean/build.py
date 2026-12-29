"""Apply the lean poll to the released iT32 package."""
import argparse
import hashlib
import json
from pathlib import Path
from struct import pack
import runpy

HERE=Path(__file__).resolve().parent
BASE=0x0800c000
BODY=0xe1000
RELEASE='16dbf2b1186a8a45a81a9ee61f429b6a687cba8adfc41cf25aa0b9ab982304ee'

def put(image,addr,data):
    offset=addr-BASE
    image[offset:offset+len(data)]=data

def build(source,output,groups=False):
    image=bytearray(source.read_bytes())
    if hashlib.sha256(image).hexdigest()!=RELEASE: raise ValueError('Incorrect input SHA-256')
    # Thread two already-taken direct jumps. These Thumb instructions keep LR and APSR.
    # BL from the foreground to poll_fast in place of its 4-byte trampoline.
    def bl(src,dest):
        delta=dest-src-4
        sign=delta>>24&1
        return pack('<HH',0xf000|(sign<<10)|(delta>>12&1023),
                    0xd000|((1^sign^(delta>>23&1))<<13)|((1^sign^(delta>>22&1))<<11)|(delta>>1&2047))
    put(image,0x08055d6e,bl(0x08055d6e,0x0808e152))
    # BNE.W in the Gr arm directly reaches the body of the original model hook.
    addr=0x0808e162
    dest=0x0808de4a
    delta=dest-addr-4
    put(image,addr,pack('<HH',0xf000|((delta>>20&1)<<10)|(1<<6)|(delta>>12&63),
                        0x8000|((delta>>18&1)<<13)|((delta>>19&1)<<11)|(delta>>1&2047)))
    payload=(HERE/'idle.bin').read_bytes()
    if len(payload)>188 or hashlib.sha256(payload).hexdigest()!='2aaaa97bd491f41f213c16e9879fa8c20194bc99e79657cfc5ac8bef1191f0fe':
        raise ValueError('Idle payload does not match the reviewed build')
    put(image,0x0808de20,payload+b'\xff'*(188-len(payload)))
    if groups:
        runpy.run_path(str(HERE.parent/'idle-groups/overlay.py'))['apply'](image)
    raw=source.read_bytes()
    assert image[0xa0000:]==raw[0xa0000:]
    image[BODY:BODY+16]=hashlib.md5(image[:BODY]).digest()
    output.mkdir(parents=True,exist_ok=True)
    (output/'iT32_V1.18.bin').write_bytes(image)
    meta=json.loads((HERE/'model-symbols.json').read_text())
    meta['sha256']=hashlib.sha256(image).hexdigest()
    (output/'manifest.json').write_text(json.dumps(meta,indent=2)+'\n')
    print(meta['sha256'])
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('source',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--groups',action='store_true')
    a=p.parse_args()
    build(a.source,a.output,a.groups)
