"""Rebuild the iT32R V1.02 Test8 image over the pinned first port."""
from groups import RImage,b,BASE,native,wide,make
from link_r import ROOT,link,SRC,WORK
from v2 import ttl
from v3 import drawer
from v4 import linker,fonts,policy
from v4.camera import hooks as cam
from v4.idle import hooks as idle
from v4.select import hooks as qs
V4=ROOT/'v4'
from v3.chord import hooks as chord
from v2.multi import hooks
from pathlib import Path
from hashlib import sha256,md5
from struct import unpack_from,pack,iter_unpack
import ast,os,subprocess,json,shutil
OUT=ROOT/'engineering/v8'
V=ROOT/'v3'
V2=ROOT/'v2'
OUT.mkdir(exist_ok=True)
R1='27b7a75c0b06d0cbdde7060f08bdd546a5e62ddf40d038cd53710d0cb02d6f08'
def assets(img,pair):
 old=bytes(img.data)
 start=pair[0][0]
 end=pair[-1][1]+12
 out=bytearray()
 for offset,desc,ref in pair:
    header,n,ptr=unpack_from('<III',old,desc)
    assert ptr==BASE+offset and header&31==5 and offset+n<=desc
    assert n==3*((header>>10)&2047)*(header>>21)
    for i,k in ((desc,ref),(offset,desc+8)):
        w=pack('<I',BASE+i)
        assert old.count(w)==1 and old.find(w)==k,(hex(i),old.count(w))
    raw=old[offset:offset+n]
    pixels=list(iter_unpack('<HB',raw))
    lut=dict.fromkeys(pixels)
    assert len(lut)<=256
    table=bytearray(1024)
    for i,(w,a) in enumerate(lut):
        table[4*i:4*i+4]=bytes([(w&31)<<3,(w>>5&63)<<2,(w>>11)<<3,a])
        lut[w,a]=i
    indices=bytes(lut[p] for p in pixels)
    def decoded(i):
        blue,g,r,alpha=table[i*4:i*4+4]
        return pack('<HB',(blue>>3)|((g>>2)<<5)|((r>>3)<<11),alpha)
    assert b''.join(map(decoded,indices))==raw
    pos=BASE+start+len(out)
    out+=table+indices
    out+=bytes(-len(out)%4)
    img.change(ref,pack('<I',BASE+start+len(out)),'indexed resource')
    out+=pack('<III',header&~31|10,1024+len(indices),pos)
 free=start+len(out)
 img.change(start,out+b'\xff'*(end-free),'indexed pair')
 return BASE+free,BASE+end

def compile_v4(bounds,ttl_syms):
 from v6.overlay import patch
 def get(name):return (WORK/name).read_text(encoding='utf8')
 for name in ['link_zh_font.h','follow_zh_font.h','zoom_label_font.h']:
    shutil.copy(WORK/name,OUT/name)
 (OUT/'ui.c').write_text(patch(get('it32_zoom_step.c'),OUT,V),encoding='utf8')
 asm=get('it32_zoom_step_hooks.S').replace('bl service_zoom','bl service_zoom\n    bl model_rf_poll\n    bl fourth_service\n    bl fec_service').replace('bl note_direct_tx','bl note_direct_tx\n    bl model_rf_note_tx\n    bl fec_note')
 (OUT/'ui_hooks.S').write_text(asm,encoding='utf8')
 old=link.PATCH_RANGES
 linker.caption(ROOT,OUT)
 shutil.copy(WORK/'it32_zoom_step.ld',OUT/'it32_zoom_step.ld')
 zig=os.environ.get('IT32_ZIG',str(ROOT.parent/'TEMP/ip-audit-20261206/tools/ziglang/zig.exe'))
 cc=[zig,'cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4','-Oz','-g','-ffreestanding','-fno-builtin','-fno-stack-protector','-nostdlib','-fno-unwind-tables','-fno-asynchronous-unwind-tables']
 objects=[]
 chord_src=(V/'chord/chord.S').read_text(encoding='utf-8-sig').replace('ldr r0,=0x0802edc9','ldr r0,=energy_accept')
 (OUT/'chord.S').write_text(chord_src)
 for f in [OUT/'ui.c',OUT/'ui_hooks.S',OUT/'card.S',V/'drawer.S',V2/'lamp_entry.S',V2/'model_rf/model_rf.c',V2/'multi/multi.c',V2/'multi/multi_hooks.S',OUT/'chord.S',V/'ttl/page.c',V/'ttl/font.S',V/'preset/page.c',V/'preset/pre3_fonts.S',V/'model/lamp3.c',
           V4/'glyph.c',V4/'energy.c',V4/'wake.S',V4/'idle/idle.c',V4/'idle/idle.S',
           V4/'camera/camera4.S',V4/'camera/camera4.c',V4/'select/select.S',V4/'select/select.c',V4/'qsui/qsui.c',ROOT/'v5/ttl_refresh.c',ROOT/'v6/sony.S',ROOT/'v7/rx7.S',ROOT/'v8/rx7.c',ROOT/'v8/local.S']:
    obj=f.parent.name+'_'+f.stem+'_'+f.suffix[1:]+'.o'
    extra=['-ffunction-sections','-fdata-sections','-mllvm','-enable-machine-outliner=always'] if f.suffix=='.c' else []
    subprocess.run(cc+extra+['-I'+str(V),'-I'+str(V2),'-I'+str(V2/'model_rf'),'-c',str(f),'-o',obj],cwd=OUT,check=True)
    objects.append(obj)
 ranges=linker.layout(OUT,objects,bounds,ttl_syms)
 subprocess.run(cc+['-Wl,--no-gc-sections','-Wl,-e,logical_touch_hook','-Wl,-T,test4.ld',*objects,'-o','test8.elf'],cwd=OUT,check=True)
 try:
    link.PATCH_RANGES=ranges
    payloads,syms=link.read_elf(OUT/'test8.elf')
 finally:link.PATCH_RANGES=old
 for n,l,h in ranges:print(n,hex(l),len(payloads[l]),'of',h-l)
 return payloads,syms

def build():
 path=ROOT/'engineering/link.bin'
 if not path.exists() or not (WORK/'it32_zoom_step.c').exists():
    raw=bytes(make(True,True).data)
    assert sha256(raw).hexdigest()==R1
    path.write_bytes(raw)
 first=path.read_bytes()
 assert sha256(first).hexdigest()==R1
 img=RImage(b)
 img.data=bytearray(first)
 img.free=0x902e0
 t=ttl.install(img)
 assert img.free<=0x90574
 img.change(0x3f2ee,img.assemble(0x3f2ee,'movw r1,#0xf720'),'CCM')
 limits=[assets(img,p) for p in [[(0x7d1c0,0x7ecc0,0xa314),(0x7eccc,0x807cc,0xa318)],[(0x88034,0x8b824,0x4aff0),(0x8b830,0x8f020,0x4aff4)]]]
 print('indexed space',sum(h-l for l,h in limits))
 if (0x87f2c,6) not in fonts.FACES:fonts.FACES.append((0x87f2c,6))
 if (0x84764,16) not in fonts.FACES:fonts.FACES.append((0x84764,16))
 limits.extend(fonts.face(img,*item)for item in fonts.FACES)
 limits.sort()
 for (l,h),(l2,h2) in zip(limits,limits[1:]):assert l<h<=l2<h2
 payloads,syms=compile_v4(limits,t)
 def put(j,data,name):
    if img.data[j:j+len(data)]!=data:img.change(j,data,name)
 for at,data in payloads.items():put(at-BASE,data,'V4 '+hex(at))
 tree=ast.parse((SRC/'build_zoom_step.py').read_text())
 fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='build')
 table=next(n.value for n in fn.body if isinstance(n,ast.Assign) and getattr(n.targets[0],'id','')=='hooks')
 rows=[(r.elts[0].value-BASE,r.elts[2].value,r.elts[3].value) for r in table.elts]
 rows.append((0x24b48,'tx_direct_observer_hook',False))
 for at,name,call in rows:
    if 'screen_standby' in name:continue
    j=native(at)
    put(j,wide(j,syms[name]-BASE,'bl' if call else 'b.w'),name)
    assert int(img.instruction(j).op_str[1:],16)==syms[name]
 assert img.data[0x9e2e:0x9e32]==bytes.fromhex('01200490')
 put(0x9e2e,wide(0x9e2e,syms['lamp_card_hook']-BASE,'b.w'),'native modeling tile')
 hooks.install(img,syms)
 drawer.install(img,syms)
 chord.install(img,syms)
 for mod in (fonts,cam,idle,qs,policy):mod.install(img,syms)
 assert img.data[0x111f0:0x111f4]==bytes.fromhex('95f807b0')
 put(0x111f0,wide(0x111f0,syms['sony_local']-BASE,'b.w'),'Sony on-camera M')
 assert int(img.instruction(0x1a90e).op_str[1:],16)==t['rx']
 put(0x1a90e,wide(0x1a90e,syms['receive7']-BASE,'b.w'),'Matched TTL metering')
 assert img.data[0x19e8a:0x19e8e]==bytes.fromhex('65480078')
 put(0x19e8a,wide(0x19e8a,syms['remote_fec']-BASE,'b.w'),'Remote TTL: no stacked receiver trim')
 d=img.data
 assert len(d)==len(b)
 for l,h in [(0,0x2c0),(0x5664a,0x5678e),(0x567a2,0x56858),(0x5686c,0x56b30),(0x8f994,0x8fee4),(0xa0000,0xe1000),(0xe1010,len(b))]:
    assert d[l:h]==b[l:h],hex(l)
 d[0xe1000:0xe1010]=md5(d[:0xe1000]).digest()
 (OUT/'symbols.json').write_text(json.dumps({**syms,**t},indent=2))
 (OUT/'iT32R_V1.02.bin').write_bytes(d)
 print('sealed',len(d),sha256(d).hexdigest())
if __name__=='__main__':build()
