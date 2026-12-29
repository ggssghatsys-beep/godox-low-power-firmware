"""The R scanner loads PC13, PC1 and PC14 into bits 0, 2 and 1."""
from struct import unpack_from
from power.manual_r import BASE
from build_ring import branch

def install(img,symbols):
    at=0x12160
    assert __debug__ and img.base==BASE
    assert img.data[at:at+6]==bytes.fromhex('0027b74db74e')
    assert img.data[0x12124:at]==img.original[0x12124:at]
    for pos,value in [(0x1243c,0x40020800),(0x12440,0x200000a4),
                      (0x12444,0x20000078),(0x12448,0x20000b88),
                      (0x12450,0x2000009d),(0x2a6f4,0x20000be0),
                      (0x21004,0x20000c84),(0x9e70,0x20001570)]:
        assert unpack_from('<I',img.data,pos)[0]==value,hex(pos)
    dest=symbols['chord_sample']&~1
    img.change(at,branch(BASE+at,dest,False),'R MENU and SET debounced sample')
    assert img.instruction(at).op_str==f'#{dest:#x}'
