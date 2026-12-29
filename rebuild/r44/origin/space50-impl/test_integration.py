"""Compare menu2 and the built image through their own LVGL entry points."""
import argparse
import hashlib
import struct
import sys
from pathlib import Path

if not __debug__:
    raise SystemExit('Tests require assertions')
sys.dont_write_bytecode = True
from build import BASE, END, START, LIMIT, REFS, MOVE, PACK_IMAGES, PACK_FONTS, INPUT_SHA, CODE
from resources import App, direct_refs, faces, pictures
from unicorn import (Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_CODE, UC_HOOK_MEM_READ,
                     UC_PROT_READ, UC_PROT_EXEC)
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3
from unicorn.arm_const import UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC

REGS = (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)
STACK, STOP = 0x2001fb80, 0x08001000
CTX, STYLE, POS, CLIP, AREA, DSC, LINE, METRIC = range(0x20002000,0x20002800,256)
FB, DISPLAY, DRIVER = 0x20003000, 0x20002900, 0x20002a00
FW, FH = 156, 96
HEAP, HEAP_END = 0x10000000, 0x1000fd10
ALLOC, FREE = 0x0804b18c, 0x0804b33c

class Machine:
    def __init__(self, app, poison=False):
        self.u = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        u=self.u
        u.mem_map(0x08000000, 0x100000, UC_PROT_READ | UC_PROT_EXEC)
        u.mem_write(BASE,app.raw)
        if poison:
            u.mem_write(START,bytes(range(256))*200)
            def window_read(uc, *args):
                raise AssertionError(f'read from released window at {uc.reg_read(UC_ARM_REG_PC):#x}')
            u.hook_add(UC_HOOK_MEM_READ,window_read,begin=START,end=LIMIT-1)
            u.hook_add(UC_HOOK_CODE,window_read,begin=START,end=LIMIT-1)
        u.mem_map(0x20000000,0x20000)
        u.mem_map(HEAP,0x10000)
        # Run menu2's heap init, including its selective-radio startup and TLSF.
        # Flash before the application is erased for this boot configuration.
        u.mem_write(0x08000000,b'\xff'*(BASE-0x08000000))
        self.call(0x0804b364)
        assert self.word(0x2000113c) == HEAP
        self.call(0x08032608)   # register real built-in decoder in LVGL's list
        self.call(0x08045c1c,0,CTX)   # software draw context
        self.put(CTX,FB,AREA,CLIP)
        # Obtain the active display variable from the literal used by menu2.
        self.put(self.word(0x0803358c)+4,DISPLAY)
        self.put(DISPLAY,DRIVER)
        self.write(DRIVER,struct.pack('<hh',FW,FH))
        self.rect(AREA,0,0,FW-1,FH-1)
        self.rect(CLIP,0,0,FW-1,FH-1)

    def read(self,a,n):
        return bytes(self.u.mem_read(a,n))
    def write(self,a,data):
        self.u.mem_write(a,data)
    def word(self,a):
        return int.from_bytes(self.read(a,4),'little')
    def put(self,a,*words):
        self.write(a,struct.pack(f'<{len(words)}I',*words))
    def rect(self,a,*coords):
        self.write(a,struct.pack('<4h',*coords))
    def call(self,a,*args,stack=STACK):
        u=self.u
        for reg,value in zip(REGS,args):
            u.reg_write(reg,value)
        self.put(stack,*args[4:])
        u.reg_write(UC_ARM_REG_SP,stack)
        u.reg_write(UC_ARM_REG_LR,STOP|1)
        try:
            u.emu_start(a|1,STOP,count=2500000)
        except Exception as e:
            raise RuntimeError(f'call {a:#x}, PC={u.reg_read(UC_ARM_REG_PC):#x}') from e
        assert u.reg_read(UC_ARM_REG_PC)==STOP and u.reg_read(UC_ARM_REG_SP)==stack, (hex(a),hex(u.reg_read(UC_ARM_REG_PC)))
        return u.reg_read(UC_ARM_REG_R0)

def read_handle(app, m, old):
    refs = [p for p,v in direct_refs(app,old,old+1)]
    assert refs
    values = {m.word(p) for p in refs}
    assert len(values)==1
    new = values.pop()
    assert (old!=new)==(old in MOVE) and not START<=new<LIMIT
    if old in MOVE: assert refs==list(REFS[old])
    return new

def check_ui_references(app, m):
    # Execute each PC-relative literal load at its original UI instruction.
    owners={r:handle for handle,refs in REFS.items() for r in refs}
    reached=set()
    n=0
    for i in range(0,0x08062dbe-BASE,2):
        h,l=struct.unpack_from('<HH',app.raw,i)
        pc=(BASE+i+4)&~3
        if h&0xf800==0x4800:
            target,reg=pc+4*(h&255), (h>>8)&7
        elif h in (0xf8df,0xf85f):
            target,reg=pc+(l&4095)*(1 if h==0xf8df else -1),l>>12
        else: continue
        if target not in owners: continue
        m.u.emu_start((BASE+i)|1,STOP,count=1)
        value=m.u.reg_read(UC_ARM_REG_R0+reg)
        assert value==m.word(target) and value!=owners[target] and not START<=value<LIMIT
        reached.add(target)
        n+=1
    assert reached==owners.keys() and n==24
    print(f'PASS UI literal loads: {n} Thumb instructions for {len(reached)} relocated references')

def check_fonts(app, before, after):
    total=encoded=draws=kern=0
    largest=None
    for f in faces(app):
        if f.font not in PACK_FONTS | MOVE.keys(): continue
        h=read_handle(app,after,f.font)
        assert (after.word(h+4)!=0x08047999) == (f.font in PACK_FONTS)
        descriptor=after.word(h+16)
        assert after.word(descriptor+20)==app.u32(f.desc+20)
        glyphs={g.code:g for g in f.glyphs}
        def metrics(cp,next_cp):
            results=[]
            for m,handle in ((before,f.font),(after,h)):
                m.write(METRIC,b'\x00'*16)
                ok=m.call(0x080479d8,handle,METRIC,cp,next_cp)
                resolved=m.word(METRIC)
                results.append((ok,resolved==handle,m.read(METRIC+4,12)))
            assert results[0]==results[1], (hex(h),cp,next_cp)
        for cp in [*glyphs,0,9,0x10ffff]:
            metrics(cp,0)
            g=glyphs.get(32 if cp==9 else cp)
            p=after.call(0x080479c6,h,cp)
            ref=before.call(0x080479c6,f.font,cp)
            assert bool(p)==bool(ref)==bool(g),(hex(h),cp)
            if g:
                assert after.read(p,len(g.raw))==before.read(ref,len(g.raw))==g.raw
                if HEAP<=p<HEAP_END:
                    assert p+len(g.raw)<=HEAP_END and len(g.lz)<len(g.raw) and f.font in PACK_FONTS
                    encoded+=1
                    after.call(FREE,p)
                    if largest is None or len(g.raw)>len(largest[1].raw):
                        largest=(h,g)
                else: assert BASE<=p<END
        maps=app.u32(f.desc+8)
        for i in range(app.unpack('H',f.desc+18)[0] & 511):
            start,length,first,_,_,_,kind=app.unpack('IHHIIHBx',maps+20*i)
            if kind==2 and first+length==len(f.glyphs)+1:
                cp=start+length
                assert cp not in glyphs
                assert after.call(0x080479c6,h,cp)==0
                assert after.call(0x080479d8,h,METRIC,cp,0)==0
        for m,handle in ((before,f.font),(after,h)):
            m.write(STYLE,bytes(40))
            m.put(STYLE,handle)
            m.write(STYLE+12,b'\xef\xf7')
            m.write(STYLE+26,b'\xff')
            m.rect(POS,22,10,0,0)
        for g in f.glyphs:
            if not g.raw: continue
            for m in (before,after):
                m.write(FB,b'\x11'*(FW*FH*2))
                m.call(m.word(CTX+0x20),CTX,STYLE,POS,g.code)
            assert before.read(FB,FW*FH*2)==after.read(FB,FW*FH*2),(hex(h),g.code)
            draws+=1
        k=app.u32(f.desc+12)
        if k:
            ids,_,count=app.unpack('III',k)
            for l,r in struct.iter_unpack('BB',app.view(ids,2*count)):
                metrics(f.glyphs[l-1].code,f.glyphs[r-1].code)
                kern+=1
        total+=len(f.glyphs)
    assert largest and len(largest[1].raw)==1201
    # Two active results stay distinct, including across another whole draw.
    h,g=largest
    p=after.call(0x080479c6,h,g.code)
    q=after.call(0x080479c6,h,g.code)
    assert p!=q and abs(p-q)>=len(g.raw)
    after.put(STYLE,h)
    after.call(after.word(CTX+0x20),CTX,STYLE,POS,g.code)
    for ptr in (q,p):
        assert after.read(ptr,len(g.raw))==g.raw
        after.call(FREE,ptr)
    print(f'PASS fonts: {total} glyphs, {encoded} compressed, {draws} framebuffer comparisons, {kern} kern pairs')
    return largest

def check_images(app,before,after):
    lines=draws=0
    for p in pictures(app):
        h=read_handle(app,after,p.descriptor)
        assert after.call(0x08048f04,h,METRIC)==1
        packed = p.descriptor in PACK_IMAGES
        assert after.word(METRIC)==((p.header & ~31)|10 if packed else p.header)
        assert after.call(0x08048f64,DSC,h,0,0)==1
        if packed:
            assert after.word(DSC+24)==0
            for y in range(p.height):
                for x,n in ((0,p.width),(1,p.width-2)):
                    after.write(LINE,b'\xa5'*(3*n+4))
                    assert after.call(0x08049040,DSC,x,y,n,LINE)==1
                    k=3*(p.width*y+x)
                    assert after.read(LINE,3*n+4)==p.raw[k:k+3*n]+b'\xa5'*4
                    lines+=1
            assert after.call(0x08049040,DSC,p.width-1,0,2,LINE)==0
        else:
            assert after.read(after.word(DSC+24),len(p.raw))==p.raw
        after.call(0x08048ed8,DSC)
        for angle,zoom,clip in ((0,256,(0,0,FW-1,FH-1)),(0,256,(12,23,101,38)),
                                (315,256,(0,0,FW-1,FH-1)),(0,330,(11,8,112,61))):
            for m,handle in ((before,p.descriptor),(after,h)):
                m.write(FB,b'\x35\xa7'*(FW*FH))
                m.write(STYLE,bytes(28))
                m.write(STYLE,struct.pack('<hHhh',angle,zoom,p.width//2,p.height//2))
                m.write(STYLE+11,b'\xff')
                m.rect(POS,8,14,7+p.width,13+p.height)
                m.rect(CLIP,*clip)
                assert m.call(0x080368cc,CTX,STYLE,POS,handle)==1
            ref=before.read(FB,FW*FH*2)
            assert ref!=b'\x35\xa7'*(FW*FH) and after.read(FB,len(ref))==ref,(hex(h),angle,zoom,clip)
            draws+=1
    print(f'PASS images: {lines} full/clipped lines, {draws} framebuffer comparisons including rotation and zoom')

def nested_image(stock, before, after):
    # Suspend the outer draw exactly at its first decoded-line consumer.
    # Execute a second real draw further down the same stack. The inner
    # framebuffer and descriptor are separate, like two rendering contexts.
    large,small=list(pictures(stock))[-1],list(pictures(stock))[1]
    inner_ctx,inner_style,inner_pos,inner_fb=0x20002b00,0x20002c00,0x20002d00,0x2000b000
    def setup(m):
        m.put(CTX,FB,AREA,CLIP)
        m.rect(CLIP,0,0,FW-1,FH-1)
        m.write(STYLE,struct.pack('<hH',0,256)+bytes(7)+b'\xff'+bytes(16))
        m.rect(POS,8,14,7+large.width,13+large.height)
        m.write(inner_ctx,m.read(CTX,0x58))
        m.put(inner_ctx,inner_fb)
        m.write(inner_style,struct.pack('<hHhh',300,256,24,24)+bytes(3)+b'\xff'+bytes(16))
        m.rect(inner_pos,12,2,11+small.width,1+small.height)
        for fb in (FB,inner_fb): m.write(fb,b'\x35'*(FW*FH*2))
    for m in (before,after): setup(m)
    assert before.call(0x080368cc,CTX,STYLE,POS,large.descriptor)==1
    assert before.call(0x080368cc,inner_ctx,inner_style,inner_pos,small.descriptor)==1
    u=after.u
    consumer=after.word(CTX+0x18)&~1
    for r,v in zip(REGS,(CTX,STYLE,POS,read_handle(stock,after,large.descriptor))):
        u.reg_write(r,v)
    u.reg_write(UC_ARM_REG_SP,STACK)
    u.reg_write(UC_ARM_REG_LR,STOP|1)
    pause=u.hook_add(UC_HOOK_CODE,lambda uc,*args: uc.emu_stop(),begin=consumer,end=consumer)
    u.emu_start(0x080368cd,STOP,count=500000)
    u.hook_del(pause)
    assert u.reg_read(UC_ARM_REG_PC)==consumer
    saved=u.context_save()
    assert after.call(0x080368cc,inner_ctx,inner_style,inner_pos,read_handle(stock,after,small.descriptor),
                      stack=u.reg_read(UC_ARM_REG_SP)&~7)==1
    u.context_restore(saved)
    u.emu_start(consumer|1,STOP,count=2500000)
    assert u.reg_read(UC_ARM_REG_PC)==STOP and u.reg_read(UC_ARM_REG_SP)==STACK
    for fb in (FB,inner_fb):
        assert before.read(fb,FW*FH*2)==after.read(fb,FW*FH*2)
    print('PASS nested image draws: independent live row and transformed source, both framebuffers match')

def check_pressure(m,largest,pic):
    # Drop LVGL's idle reusable draw masks, then compare TLSF's largest
    # successful native allocation before and after repeated draws.
    def largest_block():
        lo,hi=0,HEAP_END-HEAP
        while hi-lo>1:
            mid=(hi+lo)//2
            p=m.call(ALLOC,mid)
            if p:
                m.call(FREE,p)
                lo=mid
            else: hi=mid
        return lo
    m.call(0x0804b1c0)
    capacity=largest_block()
    assert capacity>60000,capacity
    h,g=largest
    m.rect(CLIP,0,0,FW-1,FH-1)
    m.write(STYLE,bytes(40))
    m.put(STYLE,h)
    m.write(STYLE+26,b'\xff')
    for _ in range(5):
        m.call(m.word(CTX+0x20),CTX,STYLE,POS,g.code)
    m.call(0x0804b1c0)
    assert largest_block()==capacity
    all_mem=m.call(ALLOC,capacity)
    assert all_mem
    assert m.call(0x080479c6,h,g.code)==0
    m.call(m.word(CTX+0x20),CTX,STYLE,POS,g.code)
    for angle in (0,315):
        m.write(STYLE,struct.pack('<hH',angle,256)+bytes(7)+b'\xff'+bytes(16))
        assert m.call(0x080368cc,CTX,STYLE,POS,pic)==0
    m.call(FREE,all_mem)
    assert largest_block()==capacity
    # Leave one contiguous run that fits the maximum glyph but not its
    # additional 156-byte draw mask. Observe the real TLSF failure branch.
    held=[]
    while True:
        block=m.call(ALLOC,32)
        if not block: break
        held.append(block)
    for _ in range(34):
        m.call(FREE,held.pop())
    m.write(STYLE,bytes(40))
    m.put(STYLE,h)
    m.write(STYLE+26,b'\xff')
    m.rect(POS,8,8,55,55)
    failures=[]
    def observe_failure(uc,pc,*unused):
        failures.append(pc)
    watch=m.u.hook_add(UC_HOOK_CODE,observe_failure,begin=0x0804b30a,end=0x0804b30a)
    m.call(m.word(CTX+0x20),CTX,STYLE,POS,g.code)
    m.u.hook_del(watch)
    assert failures==[0x0804b30a]
    for block in reversed(held): m.call(FREE,block)
    assert largest_block()==capacity
    # Fill all 16 OEM temp slots. TLSF still has room for glyph/image
    # scratch, forcing failure at the *following* OEM mask/color allocation.
    for free_slots in (0,1):
        held=[m.call(0x0804b20c,8) for _ in range(16-free_slots)]
        assert len(set(held))==len(held) and all(HEAP<=p<HEAP_END for p in held)
        m.write(STYLE,bytes(40))
        m.put(STYLE,h)
        m.write(STYLE+26,b'\xff')
        m.rect(POS,8,8,55,55)
        m.call(m.word(CTX+0x20),CTX,STYLE,POS,g.code)
        m.write(STYLE,struct.pack('<hH',315,256)+bytes(7)+b'\xff'+bytes(16))
        assert m.call(0x080368cc,CTX,STYLE,POS,pic)==1
        for ptr in held:
            m.call(0x0804b318,ptr)
        m.call(0x0804b1c0)
        assert largest_block()==capacity
    m.write(FB,b'\x99'*(FW*FH*2))
    assert m.call(0x080368cc,CTX,STYLE,POS,pic)==1
    assert m.read(FB,FW*FH*2)!=b'\x99'*(FW*FH*2)
    print(f'PASS native TLSF pool: {capacity} B largest block recovered, allocator exhaustion and retry')
    return capacity

def verify(src,dst):
    stock=App(src)
    assert stock.sha==INPUT_SHA
    raw=dst.read_bytes()
    original=src.read_bytes()
    assert len(raw)==len(original) and raw[END-BASE:0xe1000]==original[END-BASE:0xe1000]
    assert raw[0xe1000:0xe1010]==hashlib.md5(raw[:0xe1000]).digest() and raw[0xe1010:]==original[0xe1010:]
    assert raw[START-BASE:LIMIT-BASE]==b'\xff'*51200
    before=Machine(stock)
    after=Machine(App(dst),True)
    check_ui_references(stock,after)
    largest=check_fonts(stock,before,after)
    check_images(stock,before,after)
    nested_image(stock,before,after)
    check_pressure(after,largest,after.word(0x080163b0))
    print('PASS menu2 wrapper, 20 external reference words, 15 relocated objects, poisoned 51200 B window')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('menu2',type=Path)
    parser.add_argument('candidate',type=Path)
    args=parser.parse_args()
    verify(args.menu2,args.candidate)
