"""Verify native draw transforms, forced low-memory reads and composition."""
import argparse
import json
import struct
import sys

sys.dont_write_bytecode = True
from build_pictures import HERE, PORT, MOUNTS, BASE, reference, layer, load, require
sys.path[:0] = [str(PORT/'space'),str(PORT.parent.parent/'2026-12-08/gen/work/toolchain')]
from draw import check_draw
from native import Machine, DSC
from pictures import assets
from space import image


def low_memory(model, candidate, original, records, profile):
    m = Machine(candidate,model)
    hook = profile['hook']
    slot = hook['slot']
    read = (struct.unpack_from('<I',candidate,slot+4)[0] & ~1) - BASE
    # Occupy the real CCM heap with live 1 KiB blocks. This leaves less
    # than the smallest compressed full frame available to the decoder.
    allocations = []
    for _ in range(80):
        block = m.call(hook['allocator'],1024)
        if not block:
            break
        allocations.append(block)
    require(0 < len(allocations) < 80 and not block,'bounded CCM allocation')
    total = 0
    for r in records:
        w,h,off = r['width'],r['height'],r['offset']
        require(m.call(m.symbols['open'],DSC,BASE+r['descriptor'],0,0)==1,'native open')
        decoder, = struct.unpack('<I',m.u.mem_read(DSC,4))
        ptr, = struct.unpack('<I',m.u.mem_read(DSC+24,4))
        if r['packed']:
            require(not ptr and not any(m.u.mem_read(DSC+36,4)), f'expected scanline path {r} {ptr:#x}')
            guard = b'\xf1'*8
            buf = DSC+512
            for y in range(h):
                for x,count in ((0,w),(w//3,w-w//3),(w-1,1),(0,0)):
                    pos = off + 3*(y*w+x)
                    length = count*3
                    m.u.mem_write(buf-8,guard+b'\xcc'*length+guard)
                    require(m.call(read,decoder,DSC,x,y,count,buf)==1, 'scanline read')
                    require(m.u.mem_read(buf-8,length+16)==guard+original[pos:pos+length]+guard,
                            f'{model}: row {y} x={x} length={count}')
                    total += 1
        else:
            require(m.u.mem_read(ptr,3*w*h)==original[off:off+3*w*h], 'direct pixels')
        m.call(m.symbols['close'],DSC)
    return total


def test(model):
    filename, base = reference(model)
    candidate = (HERE/'candidate'/filename.name).read_bytes()
    generated, manifest = layer(model,base)
    require(generated == candidate,'reproducible build')
    revert=bytearray(candidate)
    for edit in manifest['edits']:
        revert[edit['start']:edit['end']]=bytes.fromhex(edit['before'])
    require(revert==base,'rollback')
    original=image(model)
    profile=load(PORT/'space/resource-banks.json')[model]
    extra=load(PORT/'space/extra-banks.json')[model]
    packed={r['descriptor'] for r in profile['resources']} | {extra['descriptor']}
    records=[dict(descriptor=d,offset=o,width=w,height=h,packed=d in packed) for d,o,w,h in assets(original)]
    frames=check_draw(model,original,candidate,records)
    reads=low_memory(model,candidate,original,records,profile)
    # Simulate another layer occupying our default window. Require a conflict
    # there and verify every decoded row after relocating beyond it.
    peer=bytearray(base)
    occupied=manifest['edits'][1]['start']
    peer[occupied]=0x51
    try:
        layer(model,peer)
    except ValueError as exc:
        require('collision' in str(exc),'wrong conflict reason')
    else:
        raise AssertionError('overlap accepted')
    relocated,_=layer(model,peer,0x500)
    require(relocated[occupied]==peer[occupied],'composition lost existing edit')
    require(low_memory(model,relocated,original,records,profile)==reads,'relocated decoder')
    return dict(model=model,assets=len(records),packed=len(packed),native_render_comparisons=frames,
                guarded_reads=reads,relocated_guarded_reads=reads,relocated_bank_offset='0x500',
                rebuild='identical',rollback='identical',overlap='rejected',disjoint_edit='preserved')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model',choices=MOUNTS)
    args=parser.parse_args()
    for model in args.model or MOUNTS:
        result=test(model)
        folder=HERE/'evidence'/model
        folder.mkdir(parents=True,exist_ok=True)
        (folder/'assets.json').write_text(json.dumps(result,indent=2)+'\n')
        print(json.dumps(result),flush=True)
