from pathlib import Path
from hashlib import sha256
from subprocess import run
from tempfile import TemporaryDirectory
import sys,json
HERE=Path(__file__).resolve().parent; ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'it32-preset-page'));import build as pkg
store=ROOT/'it32-preset-page/storage'; base=ROOT/'it32-auto-off/oem-shoe/candidate/iT32_V1.18.bin'; parent=base.read_bytes(); pin='ed585cd5c6daeebf12fb849ae158e4cedd105ee6bd276775d4e92d92a530acaf';assert sha256(parent).hexdigest()==pin
zig=pkg.WORK/'toolchain/ziglang/zig';out=HERE/'candidate';out.mkdir(exist_ok=True)
cc=[zig,'cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4','-Oz','-g','-ffreestanding','-fno-builtin','-fno-stack-protector','-fno-unwind-tables','-fno-asynchronous-unwind-tables','-nostdlib','-Wall','-Wextra','-Werror','-Wl,--no-gc-sections']
image=bytearray(parent)
# Replace the previous RX-only overlay while retaining the OEM wake merge.
role=(ROOT/'it32-auto-off/role-idle/candidate/iT32_V1.18.bin').read_bytes()
rx=(ROOT/'it32-ttl-protocol/candidate/iT32_V1.18.bin').read_bytes()
assert sha256(role).hexdigest()=='d59391df37af291ab497445032151eba8aad6296d9e836c12b837ab338a70a03'
assert sha256(rx).hexdigest()=='d444a18315b968b428ca3f83fc10c7736193c97d3a203c818dcba186853e67e7'
for index,(before,after) in enumerate(zip(role[:0xa0000],rx)):
 if before!=after:
  assert image[index]==after
  image[index]=before
with TemporaryDirectory() as tmp:
 t=Path(tmp); (t/'storage.c').write_bytes((store/'storage.c').read_bytes());run(['patch','-s','-i',HERE/'storage.patch'],cwd=t,check=True)
 elf=t/'st.elf';run([*cc,'-Wl,-e,preset_fields',f'-Wl,-T,{store}/storage.ld',f'-I{store}',f'-I{HERE}',store/'entries.S',t/'storage.c',store/'live.c','-o',elf],check=True)
 segs,syms=pkg.contents(elf); originals=dict((a,n) for a,o,n in pkg.load('st_mod',store/'overlay.py').manifest_sections());hooks=[]
 for a,new in segs.items():
  old=originals[a];size=max(len(old),len(new));hooks.append((a,old.ljust(size,b'\xff'),new.ljust(size,b'\xff')))
 assert 0x08094000+len(segs[0x08094000])<=0x08095400
 binds=dict(send_prop=0x8022dbc,delay_us=0x8036c28,ttl_save=syms['ttl_save'],old_rx=0x8095558,end_rx=0x8026f04,native_heap=0x804b36a,read_settings=syms['ttl_load'],original_scene=0x805d144,info_click=0x80a41c8,make_card=0x8057074,align_obj=0x804b8ca,bg=0x804fdc8,font=0x804ff04,text=0x804ab8c,prev_touch=0x8090574,prev_encoder=0x80909ec,raw_encoder=0x80ab124,new_tile=0x805712c,del_obj=0x804c1f8)
 src=ROOT/'it32-ui-work/src';ld=t/'ttl.ld';native=(src/'ui.ld').read_text().split('SECTIONS')[0].split('\n',1)[1];ld.write_text('SECTIONS { .ttl 0x08096000 : { *(.text*) *(.rodata*) } /DISCARD/ : { *(.ARM.exidx* .ARM.extab*) } }\n'+native+'\n'+''.join(f'{k} = {v|1:#x};\n' for k,v in binds.items()))
 run([*cc,'-Wl,-e,construct',f'-Wl,-T,{ld}',f'-I{src}',f'-I{ROOT}/it32-preset-page/entry',HERE/'page.c',HERE/'rx.S',HERE/'tx.c',HERE/'font.S',src/'paint.c','-o',elf],check=True);segs,syms=pkg.contents(elf);a=0x8096000;payload=segs[a];assert a+len(payload)<=0x8097858;hooks.append((a,b'\xff'*len(payload),payload));
 for a,old,name,link in [(0x802d760,0x80a40ce,'construct',1),(0x803b670,0x80909ec,'encoder',0),(0x80ab10c,0x8090574,'touch',1),(0x802690a,0x8095558,'rx',0),(0x8095410,0x804b36a,'heap_tail',0)]:hooks.append((a,pkg.branch(a,old,link),pkg.branch(a,syms[name],link)))
 for site in (0x080292f4,0x08029402,0x0802961e,0x08029c1e):
  hooks.append((site,pkg.branch(site,binds['send_prop'],True),pkg.branch(site,syms['tx'],True)))
 pkg.apply(image,hooks);digest=pkg.seal(image,parent);(out/'iT32_V1.18.bin').write_bytes(image);(out/'SHA256SUMS.txt').write_text(f'{digest}  iT32_V1.18.bin\n');(out/'symbols.json').write_text(json.dumps(dict(syms,ttl_save=binds['ttl_save']),indent=2));print(digest)
