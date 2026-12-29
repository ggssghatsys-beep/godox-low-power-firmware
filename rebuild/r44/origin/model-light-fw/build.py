"""Build the model-light post-overlay from a compressed menu2 derivative."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from struct import unpack_from, pack
import subprocess
from tempfile import TemporaryDirectory
from slider_layout import generate as generate_slider_layout

HERE=Path(__file__).resolve().parent
BASE=0x0800c000
START,END=0x0808b058,0x08097858
DIGEST=0xe1000
MENU_SHA='45602cd3a1814554ad3616718cfb37dec1c5c09ad8184e389ddba76f8a8b6456'
ENVELOPE='eb0f2e58264c4a5367615132009b9f05ec9f22fe7ad040ffe49fc48e0050ed63'
HOOKS=[
    (0x0804b36c,'58f00af9','boot',True),
    (0x0802d7f4,'76f0eefb','resume_construct',True),
    (0x080ab10c,'faf7a3fe','resume_touch',True),
    (0x080ab426,'fdf7a3fd','resume_menu_key',True),
    (0x0803b670,'63f03eba','encoder',False),
    (0x0800d370,'21f02001','link_expire_display_request',False),
    (0x0802f21c,'e6f740fa','link_display_on',True),
    (0x0802f0c8,'e6f7eafa','link_display_on',True),
    (0x0804e98c,'55f0d4fd','draw_post',True),
    (0x08058b86,'4bf0d7fc','draw_post',True),
    (0x08055d6e,'d1f72ffb','radio_poll',True),
    (0x080ab162,'f8f787fa','observe_tx',True),
    # Fast FIFO sender passes its native admission gates before this same RF callback.
    (0x08030bc4,'f1f746fc','observe_trigger',True),
    (0x08030d42,'f1f787fb','observe_trigger',True),
]
def sha(data): return hashlib.sha256(data).hexdigest()
def check(test,reason):
    if not test: raise ValueError(reason)
def elf_info(blob):
    off=unpack_from('<I',blob,32)[0]
    size,count,names=unpack_from('<HHH',blob,46)
    entries=[unpack_from('<10I',blob,off+i*size) for i in range(count)]
    def data(sec): return blob[sec[4]:sec[4]+sec[5]]
    def string(buf,i): return buf[i:buf.index(b'\0',i)].decode()
    secs={string(data(entries[names]),s[0]):s for s in entries}
    check([n for n,s in secs.items() if s[2]&2 and s[5]]==['.model'],'unexpected allocated ELF sections')
    section=secs['.model']
    check(section[3]==START and 0<section[5]<=END-START,'wrong payload address')
    sym=secs['.symtab']; strs=data(entries[sym[6]]); symbols={}
    for off in range(0,sym[5],sym[9]):
        name,value,_,flags=unpack_from('<IIIB',data(sym),off)
        if name and flags&15==2: symbols[string(strs,name)]=value&~1
    return data(section),symbols
def branch(site,dst,link):
    delta=dst-site-4
    check(not (delta&1) and abs(delta)<1<<24,'invalid Thumb branch')
    s=delta>>24&1; j1=1^(delta>>23&1)^s; j2=1^(delta>>22&1)^s
    return pack('<HH',0xf000|s<<10|(delta>>12&1023),
                (0xd000 if link else 0x9000)|j1<<13|j2<<11|(delta>>1&2047))
def build(args):
    src=args.base.read_bytes(); menu=args.menu.read_bytes()
    check(sha(menu)==MENU_SHA,'unexpected menu2 reference')
    check(len(src)==len(menu)==0xe1028,'wrong package length')
    check(hashlib.md5(src[:DIGEST]).digest()==src[DIGEST:DIGEST+16],'base MD5 mismatch')
    check(sha(src[0xa0000:DIGEST]+src[DIGEST+16:])==ENVELOPE,'X5 or footer mismatch')
    check(src[START-BASE:END-BASE]==b'\xff'*(END-START),'window is occupied')
    if args.base_sha: check(sha(src)==args.base_sha,'compressed base SHA mismatch')
    # The grid and footer use the original menu2 font metrics and glyph masks.
    face = 0x0806ffd0-BASE
    check(unpack_from('<II',src,face)==(0x08047a95,0x08047999),'unexpected 24px glyph callbacks')
    # All inherited overlay functions and the pool bound must match menu2.
    check(src[0x9c000-0xc000:0xa0000]==menu[0x9c000-0xc000:0xa0000],'inherited overlay changed')
    check(src[0x804b366-BASE:0x804b36c-BASE]==menu[0x804b366-BASE:0x804b36c-BASE],'heap ABI changed')
    args.out.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=args.out) as temp:
        tmp=Path(temp)
        (tmp/'slider_layout.h').write_text(generate_slider_layout(args.menu))
        elf=tmp/'model.elf'
        env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR=str(HERE/'.cache/global'),ZIG_LOCAL_CACHE_DIR=str(HERE/'.cache/local'))
        subprocess.run([str(args.zig),'cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4',
            '-Oz','-g','-ffreestanding','-fno-builtin','-fno-stack-protector','-nostdlib',
            '-fno-unwind-tables','-fno-asynchronous-unwind-tables','-Wl,--no-gc-sections','-Wl,-e,construct',
            '-I',str(tmp),'-Wl,-T,'+str(HERE/'overlay.ld'),*[str(HERE/(f+'.c')) for f in ('model','input','draw','resume','widgets','native_font')],
            '-o',str(elf)],check=True,env=env)
        payload,symbols=elf_info(elf.read_bytes())
        image=bytearray(src); image[START-BASE:START-BASE+len(payload)]=payload
        hooks={}
        for site,old,symbol,link in HOOKS:
            offset=site-BASE
            check(src[offset:offset+4]==bytes.fromhex(old),f'hook preimage {site:#x}')
            image[offset:offset+4]=branch(site,symbols[symbol],link)
            hooks[hex(site)]=symbol
        image[DIGEST:DIGEST+16]=hashlib.md5(image[:DIGEST]).digest()
        meta=dict(base_sha256=sha(src),sha256=sha(image),package_bytes=len(image),payload_bytes=len(payload),
                  hook_bytes=4*len(hooks),heap_reservation=128,window_start=hex(START),window_free=END-START-len(payload),
                  hooks=hooks,symbols={k:hex(v) for k,v in symbols.items()})
        (tmp/'manifest.json').write_text(json.dumps(meta,indent=2)+'\n')
        (tmp/'iT32_V1.18.bin').write_bytes(image)
        for name in ('model.elf','manifest.json','iT32_V1.18.bin'): (tmp/name).replace(args.out/name)
        print(f'{sha(image)}  {args.out}/iT32_V1.18.bin\n{len(payload)} B window + {len(hooks)*4} B hooks, {meta["window_free"]} B free')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('base',type=Path)
    p.add_argument('--base-sha')
    p.add_argument('--menu',type=Path,default=HERE.parent/'drawer50/menu2.bin')
    p.add_argument('--zig',type=Path,default=HERE.parent/'toolchain/ziglang/zig')
    p.add_argument('--out',type=Path,default=HERE/'candidate')
    build(p.parse_args())
