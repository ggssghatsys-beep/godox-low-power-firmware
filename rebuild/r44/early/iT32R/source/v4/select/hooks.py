from struct import unpack_from
from power.manual_r import BASE
from build_ring import branch

def install(img,syms):
    sites=[
        (0x7abc,'fbf728f9','ttl',1),(0x7bc0,'fbf7a6f8','ttl',1),(0x7ce6,'fbf713f8','ttl',1),
        (0x7acc,'fcf7a6fe','manual',1),(0x7bce,'fcf725fe','manual',1),(0x7cf4,'fcf792fd','manual',1),
        (0xc0c4,'42484349','test',0),(0x171c8,'d5220349','d5',0),
        (0x16e8c,'4ff0a90c','normal',0),(0x16ecc,'4ff0a90c','fast',0),
        (0x24b5a,'0df085fc','observe',1)]
    assert __debug__ and img.base==BASE
    for at,value in [(0xc1d0,0x20000085),(0xc1d4,0x20000084),(0x171d8,0x20000863),
                     (0x16eb8,0x20000863),(0x16ef8,0x20000863),(0x24ba8,0x20000863)]:
        assert unpack_from('<I',img.data,at)[0]==value,hex(at)
    for at,old,name,link in sites:
        assert img.data[at:at+4]==bytes.fromhex(old),hex(at)
        assert syms['qs_'+name]
    for at,old,name,link in sites:
        dst=syms['qs_'+name]&~1
        img.change(at,branch(BASE+at,dst,bool(link)),'Quick-select '+name)
        assert img.instruction(at).op_str==f'#{dst:#x}'
