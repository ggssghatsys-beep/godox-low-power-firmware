"""Render two adjacent physical wheel detents from the candidate's actual draw hooks."""
import argparse
import struct
import sys
from pathlib import Path
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'model-light-integration'))
from capture_screen import App, Machine, png, FB, WIDTH, HEIGHT, CTX, AREA, CLIP, DRIVER, Sender

STATE = 0x1000fc90
ROOT = 0x20007000

def check(folder, out):
    path = folder / 'iT32_V1.18.bin'
    board = Machine(App(path))
    board.u.mem_map(0x22000000, 0x2000)
    board.call(0x0800c1c4, 0x0809be60, 0x22000000, 0x11a8)
    board.write(0x20001164, board.read(0x22001164,32))
    board.u.mem_map(FB, 0x20000)
    board.put(CTX, FB, AREA, CLIP)
    board.call(0x08042d94, DRIVER)
    board.write(DRIVER, struct.pack('<hh', WIDTH, HEIGHT))
    board.rect(AREA, 0, 0, WIDTH-1, HEIGHT-1)
    board.put(0x20000c3c, ROOT)
    def accept_event(u, *_):
        u.reg_write(UC_ARM_REG_R0, 1)
        u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))
    board.u.hook_add(UC_HOOK_CODE, accept_event, begin=0x080a4538, end=0x080a4538)
    rig = Sender(folder)
    rig.tap(80,22)
    for address,size in ((0x200000c9,1),(0x20000afa,5),(0x1000ffa0,24),(0x20000be3,1)):
        board.write(address, rig.read(address,size))
    def frame():
        board.write(STATE, rig.read(STATE,128))
        board.write(FB, bytes(WIDTH*HEIGHT*2))
        for y in range(0, HEIGHT, 16):
            board.rect(CLIP,0,y,WIDTH-1,min(y+15, HEIGHT-1))
            assert board.call(rig.sym['draw_post'], ROOT, 25, CTX)==1
        return board.read(FB, WIDTH*HEIGHT*2)
    out.mkdir(parents=True,exist_ok=True)
    def pixel(frame,x,y):
        return struct.unpack_from('<H',frame,2*(y*WIDTH+x))[0]
    assert rig.get(STATE+91)==1
    selected=frame()
    assert pixel(selected,97,11)==pixel(selected,79,4)==0xfd20, 'A selected & focused'
    assert pixel(selected,149,11)==0xffff, 'B available'
    assert pixel(selected,253,11)==0x18c3, 'D unavailable'
    png(out/'开灯焦点.png',selected)
    rig.wheel(1)
    available=frame()
    assert pixel(available,128,4)==pixel(available,149,11)==0xffff, 'B focused & available'
    assert pixel(available,97,11)==pixel(available,79,4)==0xfd20, 'A selected & unfocused'
    rig.set()  # A and B on, focus B
    rig.drain(3)
    on_b=frame()
    rig.wheel(-1)
    on_a=frame()
    rig.wheel(1)
    assert frame()==on_b
    for img,focused,other in ((on_b,131,79),(on_a,79,131)):
        assert [pixel(img,focused,y) for y in range(4,8)] == [0xfd20]*3+[0x18c3]
        assert [pixel(img,other,y) for y in range(4,8)] == [0xfd20]+[0x18c3]*3
        assert pixel(img,97,11)==pixel(img,149,11)==0xfd20
    differences=[(x,y) for y in range(HEIGHT) for x in range(WIDTH)
                 if pixel(on_a,x,y)!=pixel(on_b,x,y)]
    assert differences and all(4<=y<=43 and (54<=x<=103 or 106<=x<=155) for x,y in differences)
    for x,y in differences:
        assert 0xffff not in (pixel(on_a,x,y),pixel(on_b,x,y))
    rig.set()
    rig.drain(2)
    assert rig.values()==[bytes.fromhex(f) for f in ('a90ad301','a90bd301','a90bd300')]
    assert frame()==available
    print(f'PASS A/B both ON: focus moves 3 px yellow border, {len(differences)} RGB565 pixels differ, SET only closes B')
    for _ in range(24):
        if rig.get(STATE+91)==20:
            break
        rig.wheel(1)
    assert rig.get(STATE+91)==20
    before=frame()
    rig.wheel(1)
    assert rig.get(STATE+91)==21
    after=frame()
    assert before[:132*WIDTH*2]==after[:132*WIDTH*2]
    assert before!=after
    assert len(set(struct.iter_unpack('<H',after[:132*WIDTH*2])))>=6
    out.mkdir(parents=True,exist_ok=True)
    png(out/'快选.png', before)
    png(out/'快选-返回焦点.png', after)
    rig.touch(120,115,1)
    rig.touch(120,75,1)
    rig.touch(120,75,0)
    rig.tick(100)
    rig.touch(70,100,1)
    rig.touch(94,100,0)
    assert rig.call('strength',4)==55
    png(out/'亮度第一页.png',frame())
    rig.tap(220,16)
    rig.tick(100)
    png(out/'亮度第二页.png',frame())
    print('PASS physical wheel level→back, 320×132 upper region pixel-identical and footer focus changes')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('folder',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    check(a.folder,a.out)
