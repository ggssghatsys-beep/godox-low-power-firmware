"""Only import the B0 manual-power echo filter. Leave R synchronization and wake in place."""
from pathlib import Path
import re,os,subprocess,importlib.util
from groups import BASE,native,wide,OUT,word,b
from power.manual_r import ROOT
SRC=ROOT/'upstream/iT32/source/halfshutter-wake'
P=OUT/'camera'
P.mkdir(exist_ok=True)
def install(img,relocate):
 spec=importlib.util.spec_from_file_location('camera_builder',SRC/'build.py')
 upstream=importlib.util.module_from_spec(spec);spec.loader.exec_module(upstream)
 c=(SRC/'policy.c').read_text().split('static void reset_timers')[0].replace('0x1000fa38','0x1000fd28')
 asm=(SRC/'hooks.S').read_text()
 asm=asm.split('entry parsed_b0')[0]+asm[asm.index('entry canon_group_commit'):asm.index('entry camera_post_apply')]+'.ltorg\n'
 ld=(SRC/'overlay.ld').read_text().replace('0x08093220','0x0809ed00')
 ld=ld[:ld.index('native_reset =')]+''.join(line+'\n' for line in ld.splitlines() if line.startswith(('canon_','sony_','fuji_')))
 for name,code in [('policy.c',c),('hooks.S',asm),('overlay.ld',ld)]:
  (P/name).write_text(re.sub(r'0x(?:08|20)[0-9a-fA-F]{6}',relocate,code),encoding='utf8')
 zig=os.environ.get('IT32_ZIG',(str(ROOT.parent/'TEMP/ip-audit-20261206/tools/ziglang/zig.exe') if (ROOT.parent/'TEMP/ip-audit-20261206/tools/ziglang/zig.exe').is_file() else 'zig'))
 subprocess.run([zig,'cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4','-Oz','-g','-ffreestanding','-fno-builtin','-nostdlib','-Wl,--no-gc-sections','-Wl,-e,init_camera','-Wl,-T,overlay.ld','hooks.S','policy.c','-o','camera.elf'],cwd=P,check=True)
 payloads,sym=upstream.contents(P/'camera.elf')
 data=payloads[0x809ed00]
 assert len(data)<=0x4e0 and img.data[0x92d00:0x92d00+len(data)]==bytes([255])*len(data)
 img.change(0x92d00,data,'B0 power history and echo filtering')
 assert img.instruction(0x3f2ee).op_str=='r1, #0xfd30'
 img.change(0x3f2ee,img.assemble(0x3f2ee,'movw r1,#0xfd28'),'Eight bytes of per-slot power history')
 for old,n,name in [(0x11070,4,'canon_group'),(0x110d6,4,'canon_single'),(0x10f50,6,'fuji_single'),(0x10f9a,6,'sony_single'),(0x10fe0,4,'sony_group_mode'),(0x10fe6,6,'sony_group'),(0x113be,4,'canon_group_commit')]:
  at=native(old)
  if name not in ('canon_group','canon_single'):assert img.data[at:at+n]==b[at:at+n]
  img.change(at,wide(at,sym[name]-BASE,'b.w')+bytes.fromhex('00bf')*((n-4)//2),'B0 '+name)
 assert img.data[0x13dbe:0x13dc4]==b[0x13dbe:0x13dc4]
 print('R B0 bytes',len(data))
