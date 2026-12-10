"""Feed a shoe B6 into the native master parser, and its emitted A9s into a separate receiver."""
from pathlib import Path
import sys
from check_radio import radio, IMAGE, b as receiver, packet, mode, energy
sys.path.insert(0,str(IMAGE.parents[2]/'it32-exit-tests'))
from lifecycle import Board
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_PC, UC_ARM_REG_LR

HDR={1:0x10,2:0x30,3:0x20,4:0x50,5:0x40,7:0x60}
OFFSET={3:(17,17),4:(10,9),5:(11,2),7:(10,5)}

def expected(mount, val, hss):
    if mount==1: return 0x98
    if mount==2: x=(((val+128)&255)-75 if hss else val-59)*2/3
    else: x=(val-OFFSET[mount][hss])*4/5
    return min(255,max(0,112+round(x)))

def sender(image,mount,hss,tx):
    board=Board(image, mount=mount)
    for address,value in ((0x200009f6,mount),(0x20000828,3),(0x200000cf,1),(0x200000c8,int(mount!=1)),(0x20000b26+int(mount!=1),0),(0x1000fa56,tx),(0x40003808,2)):
        board.put(address,value)
    board.put(0x20001638,0x40003800,4)
    # Native active TTL bit in the saved group descriptor.
    board.put(0x1000ffc0+6*int(mount!=1)+3,128)
    payload=[hss,0,0x98,0x98,0x98,0x98,0]
    for value in (0xb6,*payload,(0xb7+sum(payload))&255):board.call(0x080289b8,value)
    data=bytes(board.spi)
    frames=[tuple(data[i+2:i+5]) for i in range(len(data)-6) if data[i:i+2]==b'\x7f\xa9' and data[i+5:i+7]==b'\x35\x3b']
    return frames

if __name__=='__main__':
    image=IMAGE.read_bytes(); base=(IMAGE.parents[2]/'it32-auto-off/oem-shoe/candidate/iT32_V1.18.bin').read_bytes()
    for mount in HDR:
        for hss in (0,1):
            stock=sender(base,mount,hss,0)
            assert sender(image,mount,hss,0)==stock
            direct=sender(image,mount,hss,1)
            assert [f for f in direct if f[1] not in (0xe0,0xe5)]==stock
            b9=next(i for i,f in enumerate(direct) if f[:2]==(10,0xb9))
            triple=direct[b9-1:b9+2]; target=expected(mount,triple[1][2],hss)
            assert triple==[(80,0xe0,HDR[mount]|hss),triple[1],(10,0xe5,target)],(mount,hss,triple,target)
            for rx in (0,1):
                receiver.put(mode,rx);receiver.put(0x20000b87,mount);receiver.put(0x1000fa51,0)
                for g,k,v in triple:packet(g,k,v,k==0xb9 or (rx and k==0xe5))
                assert receiver.byte(energy)==(target if rx else triple[1][2]),(mount,rx)
                packet(10,0xb9,0x74,True);assert receiver.byte(0x20000b87)==mount
            print(f'PASS mount {mount}, HSS {hss}, B9 {triple[1][2]:02x}, E5 {target:02x}')
