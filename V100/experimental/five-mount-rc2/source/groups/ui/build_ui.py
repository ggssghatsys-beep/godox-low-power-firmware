"""Link native page handlers into owner-allocated spans of a composite image."""
import argparse, json, os, struct, subprocess, sys, tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from layout import MOUNTS,PARENTS,BASE,DIS,WORK,parent,sha256
from build import branch
ROOT=HERE.parents[1]
# Sender evidence from V100/source/v100_sender_e.py, find callees via actual BLs.
SITES={ # constructor, row loop, original zoom screen, outer drawer, LVGL delta
 'C':(0xdcc2,0xdb0c,0x41578,0x1502a,0x7d4),'F':(0xebd8,0xea16,0x416f0,0x15196,0x8b0),
 'S':(0xe7c4,0xe602,0x41748,0x152ea,0x920),'N':(0xdfb8,0xddf6,0x40dd0,0x14422,0),
 'O':(0xe0dc,0xdf1a,0x40b7c,0x1454a,-0x24c)}
def u32(b,i):return struct.unpack_from('<I',b,i)[0]
def elf(b):
    start=u32(b,32); stride,n,ns=struct.unpack_from('<3H',b,46)
    sections=[struct.unpack_from('<10I',b,start+i*stride) for i in range(n)]
    def contents(s):return b[s[4]:s[4]+s[5]]
    def string(table,i):return table[i:table.index(0,i)].decode()
    names=contents(sections[ns]);symbols={};result={}
    for s in sections:
        name=string(names,s[0]);result[name]=(s,contents(s))
        if s[1]==2:
            table=contents(sections[s[6]])
            for i,v,sz,typ,oth,idx in struct.iter_unpack('<3IBBH',contents(s)):
                if i and idx:symbols[string(table,i)]=v
    return result,symbols

def mapping(m):
    b=parent(m);s=MOUNTS[m];r,loop,z,quick,shift=SITES[m];j=0xb75d8 if m=='C' else 0xb761c
    def ins(off):return next(DIS.disasm(b[off:off+4],BASE+off))
    def target(off):
        op=ins(off);assert op.mnemonic=='bl',(m,hex(off),op.mnemonic);return int(op.op_str[1:],0)-BASE
    def literal(off):
        op=ins(off);assert op.mnemonic.startswith('ldr') and '[pc, #' in op.op_str
        return u32(b,((off+4)&~3)+int(op.op_str.split('#')[1][:-1],0))
    def ui(off):return BASE+off+shift-(4 if m=='C' and off in {0x2e240,0x2e348,0x2e360,0x2e508,0x27840,0x278dc} else 0)
    res=json.loads((ROOT/'space/resource-banks.json').read_text())[m]['resources'];pre=BASE+res[0]['start']+2048;lamp=BASE+res[1]['start']
    # Read the OEM language field offset from the same Zoom caption path.
    load = ins(z + 0x76)
    assert load.mnemonic == 'ldrb' and '[r' in load.op_str
    language = literal(z + 0x74) + int(load.op_str.split('#')[1][:-1], 0)
    const=dict(font=literal(j+0x720),language=language,ui_busy=literal(quick-0x184)+2,role=s.role,control=s.control)
    fns={k:ui(v) for k,v in dict(child=0x32c54,text=0x30c70,listen=0x3178c,hide=0x3182a,show=0x32152,erase=0x3228c,focus=0x2e240,editing=0x2e508,group=0x2e348,focused=0x2e360,size=0x35b44,align=0x31962,range=0x27840,value=0x278dc,opacity=0x35e4e).items()}
    fns.update({k:BASE+target(v) for k,v in dict(add=j+0x6e2,tile=j+0x714,label=j+0x72e,panel=z+0x18,bg=z+0x38,slider=target(target(loop+0xce)+0x1e)+0xe,original_rows=r).items()})
    fns.update(resize_mem=BASE+target(fns['listen']-BASE+0x36),release_mem=BASE+target(0x32348+shift),action=BASE+j+0x258,fields=pre+12,save=pre+16,apply=pre+20,lamp=lamp+20,selected=lamp+48,navigate=BASE+quick-0x18e)
    return j,r,quick,fns,const

def build(m,original):
    j,r,quick,fns,const=mapping(m); name=PARENTS[m][0].split('/')[-1];reserv=json.loads((ROOT/'space/reservations.json').read_text())['reservations'][m]
    preset,=[c for c in reserv if c['owner']=='groups-presets']; delta=json.loads((HERE.parent/'presets/delta'/m/'overlay.json').read_text()); payload=delta['edits'][0]; end=int(payload['end_exclusive'],0); assert original[preset['start']:end]==bytes.fromhex(payload['after'])
    for off in ('lamp','selected'):assert next(DIS.disasm(original[fns[off]-BASE:],fns[off])).mnemonic=='b.w'
    regions=[((end+3)&~3,preset['end'])]+[(c['start'],c['end']) for c in reserv if c['owner']=='groups-ui'];regions.sort()
    with tempfile.TemporaryDirectory(dir=HERE) as t:
        t=Path(t);env=dict(os.environ,TMPDIR=str(t),ZIG_GLOBAL_CACHE_DIR=str(t/'global'),ZIG_LOCAL_CACHE_DIR=str(t/'local'),CLANG_MODULE_CACHE_PATH=str(t))
        def run(*cmd):subprocess.run(cmd,cwd=t,env=env,check=True)
        blocks=[]
        for src in ('menu.c','edge.S'):
            run('clang','-target','thumbv7em-none-eabi','-mcpu=cortex-m4','-mthumb','-Oz','-ffreestanding','-fno-builtin','-fno-unwind-tables','-ffunction-sections','-fdata-sections','-Wall','-Werror','-c',HERE/src,'-o',src+'.o')
            for k,(s,data) in elf((t/(src+'.o')).read_bytes())[0].items():
                if s[2]&2 and s[5] and not k.startswith('.ARM.exidx'):blocks.append((s[5],max(1,s[8]),src+'.o',k))
        used=[0]*len(regions);section=[[] for _ in regions]
        for n,a,obj,k in sorted(blocks,reverse=True):
            for i,(start,stop) in enumerate(regions):
                used_next=((used[i]+a-1)&-a)+n
                if start+used_next<=stop:break
            else:raise ValueError((k,n,used,regions))
            used[i]=used_next;section[i].append(f'{obj}({k})')
        defs={**{k:v|1 for k,v in fns.items()},**const};ld=[f'{k} = 0x{v:x};' for k,v in defs.items()]+['SECTIONS {']
        for i,(a,b) in enumerate(regions):ld.append(f'.p{i} 0x{BASE+a:x} : {{ '+ ' '.join(section[i])+' }')
        ld+=['/DISCARD/ : { *(.ARM.exidx*) *(.comment) *(.ARM.attributes) } }'];(t/'ui.ld').write_text('\n'.join(ld));run(WORK/'toolchain/ziglang/zig','ld.lld','-e','gr_hook','-T','ui.ld','menu.c.o','edge.S.o','-o','ui.elf')
        sections,sym=elf((t/'ui.elf').read_bytes());spans=[]
        for i,(a,b) in enumerate(regions):
            if not used[i]:continue
            header,data=sections[f'.p{i}'];assert header[3]==BASE+a and len(data)<=b-a
            spans.append((f'payload_{i}',a,b'\xff'*len(data),data))
        raw=parent(m)
        for k,off,fn in [('drawer_register',j+0x6d8,'register_tile'),('drawer_ready',j+0x6f8,'drawer_ready'),('gr_edge',r,'gr_hook')]:
            spans.append((k,off,raw[off:off+4],branch(off,(sym[fn]&~1)-BASE,True)))
        result=bytearray(original)
        for k,a,b,c in spans:
            assert result[a:a+len(b)]==b,(k,hex(a),'preimage');result[a:a+len(c)]=c
        assert result[quick:quick+4]==original[quick:quick+4] and result[0xb530c:0xb5310]==original[0xb530c:0xb5310]
        return result,dict(file=name,base_sha256=sha256(original).hexdigest(),sha256=sha256(result).hexdigest(),edits=[dict(name=k,offset=hex(a),end_exclusive=hex(a+len(b)),before=b.hex(),after=c.hex()) for k,a,b,c in spans],primitives=defs,entries={k:sym[k] for k in ('register_tile','drawer_ready','gr_hook','edge_install')})

def main():
    p=argparse.ArgumentParser();p.add_argument('--directory',type=Path,default=ROOT/'integration/interface');p.add_argument('--out',type=Path,default=HERE/'candidate');args=p.parse_args();args.out.mkdir(parents=True,exist_ok=True);records={}
    for m in MOUNTS:
        name=PARENTS[m][0].split('/')[-1];orig=(args.directory/name).read_bytes();result,rec=build(m,orig);records[m]=rec;(args.out/name).write_bytes(result);print(m,rec['sha256'],[(e['name'],e['offset'],len(e['after'])//2) for e in rec['edits']],flush=True)
    (args.out/'manifest.json').write_text(json.dumps(records,indent=2)+'\n')
if __name__=='__main__':main()
