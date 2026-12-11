from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
from runpy import run_path
import struct
import sys
from tempfile import TemporaryDirectory

ROOT=Path.cwd()
sys.path.insert(0,str(ROOT/'ui/rc9'))
from rollout_lamp import BASE, FONT_TOOL, MOUNTS, OUT as REPO_OUT, input_name, load_manifest, audit_fonts, audit_images, unique
from verify_rollout_gr import Replay
from verify_rollout_ttl import INVALIDATE_BODY
from native import Machine, DSC

WORK=Path(__file__).parent
TRIAL=WORK/'three-page-init'
OUT=Path(__file__).with_suffix('')
LIVE=Path('rc9-base/V100')
FACES={
 'C':(0x805ad94,0x809e63c), 'S':(0x805ad10,0x809e5cc),
 'F':(0x805ad80,0x809e63c), 'O':(0x805a03c,0x809d8f8),
}
TARGETS=((28330,153,4),(299,1,1))

def ink(w,h,x,y,depth,data):
    top=-h-y
    level=(1<<depth)-1
    return {(x+i%w,top+i//w):v*15//level for i in range(w*h)
            if (v:=data[i*depth//8]>>(8-depth-i*depth%8)&level)}

def native_glyph(sim,face,text,following,dsc,bitmap):
    sim.u.mem_write(DSC,bytes(16))
    assert sim.call((dsc&~1)-BASE,face,DSC,ord(text),following)==1
    _,adv,boxw,boxh,x,y,bpp,placeholder=struct.unpack('<IHHHhhBB',sim.u.mem_read(DSC,16))
    ptr=sim.call((bitmap&~1)-BASE,face,ord(text))
    if boxw*boxh:
        assert ptr
        payload=sim.u.mem_read(ptr,(boxw*boxh*bpp+7)//8)
        pixels=ink(boxw,boxh,x,y,bpp,payload)
    else: pixels={}
    return adv,placeholder,pixels

def atlas(m,data,face_chars,out,check_base):
    r=Replay(data,model=m); u=r.u;r.enter(1)
    live=(LIVE/input_name(m)).read_bytes()
    invalidate=unique(live,INVALIDATE_BODY)-12
    native=load_manifest(ROOT/'link/page/native.json')[m]['native']
    colors=(0xffff,0x18e3)
    n=0; captures=[]
    for face,chars in face_chars.items():
        for pos in range(0,len(chars),90):
            parent=u.call(native['obj'],r.root())
            assert parent
            u.call(native['size'],parent,480,360)
            u.call(native['align'],parent,9,0,0)
            u.callfn('bg',parent,colors[1],0)
            u.callfn('opacity',parent,255,0)
            for i,ch in enumerate(chars[pos:pos+90]):
                string=0x200e9000+8*i
                u.u.mem_write(string,ch.encode()+b'\x00')
                u.u.mem_write(0x200fb000,struct.pack('<III',face,colors[0],string))
                obj=u.callfn('label',parent,1,8+46*(i%10),8+37*(i//10))
                assert obj and u.caption(obj)==ch
            r.layout();u.call(invalidate,r.root())
            r.lcd.take(f'atlas-{face:x}-{pos}',out)
            frame=r.lcd.frames[-1]
            assert len(set(struct.iter_unpack('<H',frame)))>2 or (len(chars)==1 and len(set(struct.iter_unpack('<H',frame)))==2)
            captures.append(sha256(frame).hexdigest()); n+=1
            u.call(native['delete_obj'],parent)
    if check_base is not None: assert captures==check_base,(m,captures,check_base)
    return captures

def repack(m,scratch):
    name=input_name(m)
    src=(TRIAL/m/name).read_bytes()
    assert sha256(src).hexdigest()==load_manifest(TRIAL/m/'result.json')['sha256']
    stock=load_manifest(REPO_OUT/m/'build.json')
    callbacks=struct.unpack_from('<II',src,MOUNTS[m][3]-BASE)
    font=run_path(str(FONT_TOOL))
    font['CALLBACKS']=font['inventory'].__globals__['CALLBACKS']=callbacks
    f=lambda face:font['inventory'](src,face)
    all_fonts={ma.start()+BASE:f(ma.start()+BASE)
               for ma in re.finditer(re.escape(struct.pack('<II',*callbacks)),src)}
    out=bytearray(src); patches=[]; banks=[]; face_chars={}; figures=[]
    patch_spans=stock['changed_ranges']+load_manifest(TRIAL/m/'result.json')['banks']

    def write(at,value):
        end=at+len(value)
        assert 0x100<=at<end<=0xb8000 and all(end<=a or b<=at for a,b in [*patch_spans,*patches,stock['icon_range']])
        patches.append((at,end)); out[at:end]=value

    for face,(original_bytes,count,target_bpp) in zip(FACES[m],TARGETS):
        d,table,meta=all_fonts[face]
        assert d==4 and len(table)==count
        descriptor=font['font'](src,face)[-2]-BASE
        bitmap,=struct.unpack_from('<I',src,descriptor)
        assert sum(b-a for _,a,b in set(table.values()))==original_bytes
        chars=sorted(table,key=lambda ch:table[ch][1:]); face_chars[face]=chars
        glyphs=sorted({(a,b) for _,a,b in table.values() if a<b})
        start,end=glyphs[0][0],glyphs[-1][1]
        assert all(b==a2 for (_,b),(a2,_) in zip(glyphs,glyphs[1:]))
        assert end-start==original_bytes and bitmap==BASE+start
        own_fields=[(s,s+8) for s,_,_ in table.values()]+[(descriptor,descriptor+24)]
        for other,(depth,records,structures) in all_fonts.items():
            if other==face:continue
            occupied=[*structures,*[(s,s+8) for s,_,_ in records.values()],*[(a,b) for _,a,b in records.values()]]
            assert all(a>=z or b<=y for a,b in occupied for y,z in [(start,end),*own_fields]),(m,hex(face),hex(other))
        pointers=[]
        for at in range(0,len(src)-3,4):
            ptr,=struct.unpack_from('<I',src,at)
            if BASE+start<=ptr<BASE+end and not start<=at<end: pointers.append(at)
        assert pointers==[descriptor],(m,hex(face),pointers)

        packed=bytearray(); seen=set()
        for ch in chars:
            slot,a,b=table[ch]
            if slot in seen or a==b:continue
            seen.add(slot)
            advance,w,h,left,bottom,raster=font['samples'](src,face,ch)
            active=[(x,y) for y,row in enumerate(raster) for x,v in enumerate(row) if v]
            assert active,(m,face,ch)
            X,Y=zip(*active)
            new=[row[min(X):max(X)+1] for row in raster[min(Y):max(Y)+1]]
            if target_bpp==1:
                assert all(v in (0,15) for row in new for v in row)
                new=[[v//15 for v in row] for row in new]
            offset=start+len(packed)-(bitmap-BASE)
            width,height=len(new[0]),len(new)
            write(slot,struct.pack('<IBBbb',(advance<<20)|offset,width,height,left+min(X),bottom+h-1-max(Y)))
            packed.extend(font['pack'](new,target_bpp))
        if target_bpp!=d:
            assert len(seen)==len(table)
            flags,=struct.unpack_from('<H',src,descriptor+18)
            write(descriptor+18,struct.pack('<H',(flags&511)|(target_bpp<<9)))
        write(start,packed.ljust(original_bytes,b'\xff'))
        free=(start+len(packed)+3)&~3
        assert free<end
        banks.append((free,end&~3))
        figures.append(dict(face=hex(face),before=original_bytes,after=len(packed),freed=original_bytes-len(packed),
                            aligned_bank=[hex(free),hex(end&~3)],aligned_bank_bytes=(end&~3)-free))
    assert sorted(audit_images(src,patches,cf5_packed=True,mount=m))==stock['image_descriptors']
    assert sorted(audit_images(out,patches,cf5_packed=True,mount=m))==stock['image_descriptors']
    assert audit_fonts(out,font,banks)==stock['font_faces_audited']
    for face,chars in face_chars.items():
        for ch in chars:
            assert font['ink'](font['samples'](src,face,ch))==font['ink'](font['samples'](out,face,ch)),(m,face,ch)
    sims=[Machine(dat,m) for dat in (src,bytes(out))]
    tests=0
    for face,chars in face_chars.items():
        for ch in chars:
            for following in (0, ord('A')):
                lhs,rhs=(native_glyph(sim,face,ch,following,*callbacks) for sim in sims)
                assert lhs==rhs,(m,face,ch,following)
                tests+=1
    # Rendering with non-empty bytes in the reclaimed space also exercises the new bounds.
    poison=bytearray(out)
    for a,b in banks:poison[a:b]=b'\xa5'*(b-a)
    before=scratch/(m+'-before'); before.mkdir()
    after=scratch/(m+'-after'); after.mkdir()
    frames=atlas(m,src,face_chars,before,None)
    atlas(m,bytes(poison),face_chars,after,frames)

    report=dict(mount=m,sha256=sha256(out).hexdigest(),fonts=figures,native_glyph_checks=tests,
                identical_atlas_frames=len(frames),banks=banks,total_aligned_bytes=sum(b-a for a,b in banks))
    dest=OUT/m;dest.mkdir(parents=True,exist_ok=True)
    (dest/name).write_bytes(out)
    (dest/'compression.json').write_text(json.dumps(report,indent=2)+'\n')
    return report

if __name__=='__main__':
    with TemporaryDirectory() as t, ThreadPoolExecutor(max_workers=4) as p:
        jobs=[p.submit(repack,m,Path(t)) for m in (sys.argv[1] if len(sys.argv)>1 else 'CSFO')]
        for f in as_completed(jobs): print(f.result(),flush=True)
