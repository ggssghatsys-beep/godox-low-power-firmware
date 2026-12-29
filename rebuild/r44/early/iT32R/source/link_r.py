"""Compile the user's upstream link controls against R-specific ROM and RAM addresses."""
from groups import native,ram,BASE,wide,b,a,OUT,cs,word
from power.manual_r import ROOT
from pathlib import Path
from hashlib import sha256
import ast,re,sys,json,os,subprocess,struct
SRC=ROOT/'upstream/iT32/source/link'
sys.path.insert(0,str(SRC))
import build_zoom_step as link
WORK=OUT/'link-source'
WORK.mkdir(exist_ok=True)
def relocate(m):
 x=int(m[0],16)
 if BASE<=x<BASE+0x90274:x=BASE+native(x-BASE)
 elif 0x20000000<=x<0x20020000:x=ram(x)
 return f'0x{x:08x}'
def compile_r(img):
 for name in link.SOURCES:
  s=(SRC/name).read_text(encoding='utf8')
  if name.endswith('.S'):
   s=s[:s.index('.global screen_standby_tick_hook')]+s[s.index('.global drawer_fresh_open_hook'):]
  if name.endswith('.c'):
   from link_fix import fix
   from drawer_r import move_step
   s=move_step(fix(s))
   s=s.replace('LINK_RESET->mount = 0xFFU;', 'LINK_RESET->mount = 0xFFU; MEM8(0x1000fd2d)=0xff;')

   s=s.replace('for (unsigned i = 0; i < 64; ++i)', 'uint8_t loaded=STATE->cap; for (unsigned i = 0; i < 64; ++i)').replace('STATE->cap = 100;', 'STATE->cap = (loaded==70 || loaded==80 || loaded==90) ? loaded : 100;')

   s=s[:s.index('/* Feature A: Screen Standby')]+s[s.index('void handle_native_link_card_click(void) {'):]
  s=re.sub(r'0x(?:08|20)[0-9a-fA-F]{6}',relocate,s)
  (WORK/name).write_text(s,encoding='utf8')
 # Generate the subset using the actual R digit font.
 assert b[native(0x6c024)+8:native(0x6c024)+16]==a[0x6c02c:0x6c034]
 temp=bytearray(img.data)
 temp[0x6c024:0x6c024+28]=img.data[native(0x6c024):native(0x6c024)+28]
 link.write_zoom_font_header(temp,WORK/'zoom_label_font.h')
 zig=Path(os.getenv('IT32_ZIG',(str(ROOT.parent/'TEMP/ip-audit-20261206/tools/ziglang/zig.exe') if (ROOT.parent/'TEMP/ip-audit-20261206/tools/ziglang/zig.exe').is_file() else 'zig')))
 elf=WORK/'link.elf'
 if zig:
  subprocess.run([str(zig),'cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4','-Oz','-mllvm','-enable-machine-outliner=always','-g','-ffreestanding','-fno-builtin','-fno-stack-protector','-nostdlib','-fno-unwind-tables','-fno-asynchronous-unwind-tables','-Wl,--no-gc-sections','-Wl,-e,logical_touch_hook','-Wl,-T,it32_zoom_step.ld','-I.','it32_zoom_step.c','it32_zoom_step_hooks.S','-o','link.elf'],cwd=WORK,check=True)
  (WORK/'source.sha').write_text(digest())
 return link.read_elf(elf)
def digest():
 return sha256(b''.join((WORK/name).read_bytes() for name in [*link.SOURCES,'zoom_label_font.h'])).hexdigest()
def install_link(img,f):
 assert sha256(f).hexdigest()==link.BASELINE_SHA
 payloads,symbols=compile_r(img)
 (WORK/'symbols.json').write_text(json.dumps(symbols,indent=2))
 print('payloads',[(hex(k),len(v)) for k,v in payloads.items()])
 for at,data in payloads.items():
  j=at-BASE
  if j==0x928c4 or j>=0x96b00:assert img.data[j:j+len(data)]==b'\xff'*len(data)
  img.change(j,data,'R link, zoom and step '+hex(at))
 # Parse the fixed hook table in the pinned public builder without executing source strings.
 tree=ast.parse((SRC/'build_zoom_step.py').read_text())
 fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='build')
 hooks=next(n.value for n in fn.body if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')=='hooks')
 for row in hooks.elts:
  at,_,name,call=row.elts
  at=at.value-BASE;name=name.value;call=call.value
  if 'screen_standby' in name:continue
  j=native(at)
  if at<0x90274:
   from align import u,v
   assert (at==0x9e60 or u[at//2:at//2+2]==v[j//2:j//2+2]),(hex(at),hex(j),name)
  if f[at:at+4]!=img.data[j:j+4]:
   if at==0x9e60:assert img.data[j:j+4]==bytes.fromhex('38490978')
   else:
    before=next(cs.disasm(f[at:at+4],BASE+at))
    assert before.mnemonic in ('bl','b.w')
    assert img.data[j:j+4]==wide(j,native(int(before.op_str[1:],16)-BASE),before.mnemonic),hex(j)
  img.change(j,wide(j,symbols[name]-BASE,'bl' if call else 'b.w'),name)
 for i,r in [(0xa4cc,'d4f83400'),(0x2f3d0,'3be0'),(0x99d6,'d8f83400'),(0x94840,'40f29100'),(0x3f366,'4ff63851')]:
  j=native(i)
  assert f[i:i+len(r)//2]==img.data[j:j+len(r)//2],hex(i)
  img.change(j,bytes.fromhex(r),'R link drawer and state')
 j=native(0x24b48)
 img.change(j,wide(j,symbols['tx_direct_observer_hook']-BASE,'b.w')+bytes.fromhex('00bf'),'TX observer')
if __name__=='__main__':
 from groups import make
 im=make(True,True)
 (OUT/'link.bin').write_bytes(im.data)
 print(sha256(im.data).hexdigest())
