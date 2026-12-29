"""Build the pinned menu2 resource relocation. Execute from any directory."""
import argparse
import hashlib
import os
import struct
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

if not __debug__:
    raise SystemExit("Run without -O: resource invariants are mandatory")
sys.dont_write_bytecode = True
from resources import App, BASE, END, Face, align4, direct_refs, faces, pictures, verify_font_extent

HERE = Path(__file__).resolve().parent
INPUT_SHA = "45602cd3a1814554ad3616718cfb37dec1c5c09ad8184e389ddba76f8a8b6456"
START, LIMIT, SOURCE_END = 0x0808B058, 0x08097858, 0x08097BBC
CODE = 0x08086D10
PACK_FONTS = {0x0808463C, 0x08093200, 0x0808750C, 0x0807ECC8, 0x080747A8, 0x0807BEE4}
# Whole object destinations from the measured layout, keyed by OLD public handle.
MOVE = {
    0x0808F814:0x08099264, 0x08097BB0:0x08082318, 0x08093200:0x0807D868,
    0x0808CB58:0x0808A24C, 0x08090AF0:0x080839CC, 0x0808FF9C:0x0807B1C8,
    0x08093A3C:0x08073250, 0x0808D8F0:0x08073990, 0x0808D224:0x08086030,
    0x080942B8:0x080866FC, 0x08093CA4:0x08097858, 0x080900B0:0x0808430C,
    0x080901B0:0x0809B198, 0x080932FC:0x08097AC0, 0x080943A4:0x0808AF58,
}
REFS = {
    0x0808F814:(0x0805c5ac,0x0805ca24,0x0805ce54), 0x08097BB0:(0x0805706c,),
    0x08093200:(0x0802141c,), 0x0808CB58:(0x080163b4,),
    0x08090AF0:(0x08021414,), 0x0808FF9C:(0x08024c64,0x0805bdf4,0x0805e4bc),
    0x08093A3C:(0x0805b948,), 0x0808D8F0:(0x0805e9d8,), 0x0808D224:(0x0805e9dc,),
    0x080942B8:(0x0805f074,), 0x08093CA4:(0x0805b950,), 0x080900B0:(0x08021418,),
    0x080901B0:(0x08021410,), 0x080932FC:(0x0805ad20,0x0805e9ac), 0x080943A4:(0x0805f084,),
}
PACK_IMAGES = {0x0808b04c, 0x0808cb58, 0x08097bb0, 0x0809b3ac}

def word(n):
    return struct.pack('<I', n)

@dataclass
class Asset:
    handle: int
    start: int
    meta: int
    end: int
    raw: int
    pool: bytes
    spec: object
    offsets: tuple

    @property
    def dest(self):
        return MOVE.get(self.handle, self.start)

    def address(self, p):
        if p == self.start:
            return self.dest
        assert self.meta <= p < self.end
        return p if self.handle not in MOVE else self.dest + align4(len(self.pool)) + p - self.meta

def collect(app):
    assets = []
    for f in faces(app):
        if f.font not in MOVE and f.font not in PACK_FONTS:
            continue
        verify_font_extent(app, f)
        pool = bytearray()
        offsets = []
        for g in f.glyphs:
            encoded = f.font in PACK_FONTS and len(g.lz) < len(g.raw)
            value = len(pool)
            if encoded:
                assert value < 65536 and len(g.lz) < 32768 and len(g.raw) <= 1201
                value |= 0x80000000 | (len(g.lz) << 16)
            offsets.append(value)
            pool.extend(g.lz if encoded else g.raw)
        assets.append(Asset(f.font, f.bitmap, f.records, f.font+28, f.raw, bytes(pool), f, tuple(offsets)))
    for p in pictures(app):
        assert p.descriptor == align4(p.data + len(p.raw))
        pool = p.indexed if p.descriptor in PACK_IMAGES else p.raw
        assets.append(Asset(p.descriptor, p.data, p.descriptor, p.descriptor+12, len(p.raw), pool, p, ()))
    assert {a.handle for a in assets} == MOVE.keys() | PACK_FONTS | PACK_IMAGES
    moving = sorted((a.start, a.end) for a in assets if a.handle in MOVE)
    assert moving[0][0] == START and moving[-1][1] == SOURCE_END
    assert all(e == s for (_,e),(s,_) in zip(moving, moving[1:]))
    return assets

def metadata(app, a, entry):
    meta = bytearray(app.view(a.meta, a.end-a.meta))
    def put(p, n):
        struct.pack_into('<I', meta, p-a.meta, n)
    def relocate(field):
        p = app.u32(field)
        if p:
            put(field, a.address(p))
    if isinstance(a.spec, Face):
        f = a.spec
        for field in (f.desc, f.desc+4, f.desc+8, f.desc+12, f.font+16):
            relocate(field)
        maps, kern = app.unpack("II",f.desc+8)
        for i in range(app.unpack('H',f.desc+18)[0] & 511):
            cm = maps + 20*i
            relocate(cm+8)
            _, length, first, _, _, _, kind = app.unpack('IHHIIHBx',cm)
            # This BIN tests delta <= range_length. At the high edge of a
            # terminal dense cmap OEM would read a record beyond the table.
            if kind == 2 and first + length == len(f.glyphs) + 1:
                struct.pack_into('<H',meta,cm+4-a.meta,length-1)
        if kern:
            relocate(kern)
            relocate(kern+4)
        assert app.unpack("II", f.font+20) == (0,0) and app.view(f.font+12,1)[0] & 3 == 0
        if f.font in PACK_FONTS:
            assert list(direct_refs(app,f.records,f.records+1))==[(f.desc+4,f.records)]
            assert list(direct_refs(app,f.desc,f.desc+1))==[(f.font+16,f.desc)]
            for g, index in zip(f.glyphs,a.offsets):
                put(g.record,index)
            put(f.font+4,entry)
            # Original record 0 is never returned for a valid glyph. Store the
            # inclusive last ID for the callback's guard against malformed lookup.
            assert app.u32(f.records) == 0
            put(f.records,len(f.glyphs))
    else:
        if a.handle in PACK_IMAGES:
            put(a.meta,(a.spec.header & ~31) | 10)
            put(a.meta+4,len(a.pool))
        relocate(a.meta+8)
    return bytes(meta)

def compile_runtime(zig, assets, tmp):
    imgs = sorted(a.address(a.handle) for a in assets if a.handle in PACK_IMAGES)
    (tmp/'images.h').write_text(''.join(f'#define IMG{i} {p:#010x}u\n' for i,p in enumerate(imgs)))
    elf = tmp/'runtime.elf'
    cache = HERE/'.cache'
    env = {**os.environ,'ZIG_GLOBAL_CACHE_DIR':str(cache/'global'),
           'ZIG_LOCAL_CACHE_DIR':str(cache/'local'),'TMPDIR':str(tmp)}
    subprocess.run([str(zig),'cc','-target','thumb-freestanding-eabi','-mcpu=cortex_m4',
                    '-Oz','-g','-ffreestanding','-fno-stack-protector','-fno-builtin','-nostdlib',
                    '-fno-unwind-tables','-fno-asynchronous-unwind-tables','-I',str(tmp),
                    '-Wl,-e,get_bitmap','-Wl,--no-gc-sections','-Wl,-T,'+str(HERE/'runtime.ld'),str(HERE/'runtime.c'),str(HERE/'hooks.S'),
                    '-o',str(elf)],env=env,cwd=tmp,check=True)
    data = elf.read_bytes()
    assert data[:7] == b'\x7fELF\x01\x01\x01' and struct.unpack_from('<H',data,18)==(40,)
    off, = struct.unpack_from('<I',data,32)
    size,count,_ = struct.unpack_from('<HHH',data,46)
    sections = [struct.unpack_from('<10I',data,off+i*size) for i in range(count)]
    [code] = [s for s in sections if s[2]&2 and s[5]]
    assert code[2]==6 and code[3]==CODE and code[1]==1
    names = {}
    for s in sections:
        if s[1] != 2: continue
        strings = sections[s[6]]
        for pos in range(s[4],s[4]+s[5],s[9]):
            name,val,_,info,_,index=struct.unpack_from('<IIIBBH',data,pos)
            if info & 15 == 2 and index == sections.index(code):
                pos0=strings[4]+name
                names[data[pos0:data.index(0,pos0)].decode()]=val
    return data[code[4]:code[4]+code[5]], names

def branch(at, entry, link):
    assert entry & 1
    delta = (entry & ~1) - at - 4
    assert delta%2 == 0 and -(1<<24) <= delta < 1<<24
    s = (delta >> 24) & 1
    j1, j2 = (1 ^ s ^ ((delta >> shift) & 1) for shift in (23,22))
    return struct.pack('<HH',0xf000 | s<<10 | ((delta>>12)&1023),
                       (0xd000 if link else 0x9000) | j1<<13 | j2<<11 | ((delta>>1)&2047))

def build(src, zig, tmp):
    original = src.read_bytes()
    if hashlib.sha256(original).hexdigest() != INPUT_SHA:
        raise ValueError('input SHA-256 differs from pinned menu2.bin')
    app = App(src)
    assert app.raw == original[:END-BASE]
    assets = collect(app)
    from audit_refs import audit
    audit(app,assets,MOVE,START,SOURCE_END)
    runtime, symbols = compile_runtime(zig,assets,tmp)
    out = bytearray(original)
    used = []
    def write(addr, data):
        end = addr+len(data)
        assert BASE <= addr < end <= END
        assert end <= START or addr >= LIMIT
        assert all(end<=lo or addr>=hi for lo,hi in used), hex(addr)
        used.append((addr,end))
        out[addr-BASE:end-BASE] = data
    # Donors are strictly inside the old raw pools; preserve old padding.
    donors = [(a.start+align4(len(a.pool)), a.start+(a.raw & ~3)) for a in assets if a.handle not in MOVE]
    donors.append((LIMIT,SOURCE_END))
    def place(addr,data):
        assert any(s<=addr and addr+len(data)<=e for s,e in donors), hex(addr)
        write(addr,data)
    assert LIMIT-START == 50*1024
    out[START-BASE:SOURCE_END-BASE]=b'\xff'*(SOURCE_END-START)
    for lo,hi in donors:
        out[lo-BASE:hi-BASE]=b'\xff'*(hi-lo)
    place(CODE,runtime)
    for a in assets:
        meta = metadata(app,a,symbols['get_bitmap'])
        if a.handle in MOVE:
            place(a.dest, a.pool + bytes(align4(len(a.pool))-len(a.pool)) + meta)
            for ref in REFS[a.handle]:
                assert app.u32(ref)==a.handle
                write(ref,word(a.address(a.handle)))
        else:
            assert align4(len(a.pool)) <= a.raw
            assert list(direct_refs(app,a.start,a.start+a.raw)) == [
                (a.spec.desc if isinstance(a.spec,Face) else a.handle+8, a.start)]
            write(a.start,a.pool)
            write(a.meta,meta)
    refs = {(r,h) for h,rr in REFS.items() for r in rr}
    outside = {(r,h) for r,h in direct_refs(app,START,SOURCE_END) if not START<=r<SOURCE_END}
    assert outside == refs | {(0x0803eeac,0x0808ea40)} and len(refs)==20
    for at,old,name in [(0x08032644,0x080488ed,'open_image'),(0x08032648,0x08048b1d,'read_image'),
                        (0x0803264c,0x080487fd,'close_image')]:
        assert app.u32(at)==old and symbols[name]&1
        write(at,word(symbols[name]))
    # 48 extra stack bytes for the 40-byte decoder and AAPCS alignment.
    # Include the predicated early returns. All original stack locals retain
    # their SP-relative offsets.
    for at in (0x080368d4,0x080368e0,0x080368f4,0x08036ade,0x08036b3a):
        old = b'\x89\xb0' if at==0x080368d4 else b'\x09\xb0'
        assert app.view(at,2)==old
        write(at,bytes((old[0]+12,old[1])))
    for at,old,name,link in [(0x08045f32,'f2f78ffc','draw_and_release',True),
                             (0x08036972,'b8690028','prepare_hook',False),
                             (0x08036b30,'14f0f2fb','release_row_hook',True),
                             (0x08036ad0,'14f022fc','release_row_hook',True),
                             (0x080368ec,'fbf760fe','open_draw_hook',True),
                             (0x0803898e,'12f03dfc','glyph_mask_hook',False),
                             (0x080457c4,'05f022fd','color_buffer_hook',False),
                             (0x080457cc,'05f01efd','alpha_buffer_hook',False),
                             (0x0804b286,'f0f7a1fa','temp_failure',False),
                             (0x0804b30a,'f0f75ffa','temp_failure',False),
                             (0x08036a52,'14f0dbfb','row_hook',True)]:
        assert app.view(at,4).hex()==old,(hex(at),app.view(at,4).hex())
        write(at,branch(at,symbols[name],link))
    assert out[START-BASE:LIMIT-BASE] == b'\xff'*(LIMIT-START)
    assert out[END-BASE:] == original[END-BASE:]
    out[0xe1000:0xe1010] = hashlib.md5(out[:0xe1000]).digest()
    return bytes(out)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input', type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--zig',type=Path,default=HERE.parent/'toolchain/ziglang/zig')
    args=p.parse_args()
    if args.output.exists():
        p.error('choose a new output filename')
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        tmp=Path(tmp)
        data=build(args.input,args.zig.resolve(),tmp)
        staged=tmp/'verify.bin'
        staged.write_bytes(data)
        from test_integration import verify
        verify(args.input,staged)
        # No partially written deliverable and no overwrite on a concurrent build.
        with tempfile.NamedTemporaryFile(dir=args.output.parent,delete=False) as dest:
            path=Path(dest.name)
            try:
                dest.write(data)
                dest.flush()
                os.link(path,args.output)
            finally:
                path.unlink(missing_ok=True)
    print(f'{args.output}  {hashlib.sha256(data).hexdigest()}')

if __name__ == '__main__':
    main()
