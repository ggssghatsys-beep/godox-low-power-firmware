"""Exercise only the new scene on ARM instructions from the actual candidate BIN."""
import hashlib
import json
import struct
import sys
from pathlib import Path
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_MCLASS, UC_MODE_THUMB, UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3,UC_ARM_REG_SP,UC_ARM_REG_PC,UC_ARM_REG_LR,UC_ARM_REG_R4

R=[UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_R3]
END=0x08001000
STACK=0x2002f000
DATA=0x20020100
ROOT=0x20020500
HERE=Path(__file__).resolve().parent
class Rig:
    def __init__(self, folder, mount=1, slot0=1):
        d=(folder/'iT32_V1.18.bin').read_bytes()
        manifest=json.loads((folder/'manifest.json').read_text())
        assert hashlib.sha256(d).hexdigest()==manifest['sha256']
        assert hashlib.md5(d[:0xe1000]).digest()==d[0xe1000:0xe1010]
        self.sym={k:int(v,16) for k,v in manifest['symbols'].items()}
        self.u=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS)
        for a,n in ((0x08000000,0x100000),(0x10000000,0x10000),(0x20000000,0x30000),(0x40020000,0x2000)):
            self.u.mem_map(a,n)
        self.u.mem_write(0x0800c000,d)
        # Restore the reset handler's UTF-8 operations table for real text measurement.
        init_copy=0x20024000
        self.call(0x0800c1c4,0x0809be60,init_copy,0x11a8)
        self.u.mem_write(0x20001164,self.read(init_copy+0x1164,32))
        self.t=1000
        self.spi=[]; self.frames=[]; self.text=[]; self.rects=[]; self.exits=[]
        self.stub(0x080533fc,lambda:self.t)
        self.stub(0x080273d0,lambda:None)
        self.stub(0x08053686,lambda:self.reg(0))
        self.stub(0x080a3584,self.pool)
        self.stub(0x0805d6ec,lambda:self.put(0x20000c3c,ROOT,4))
        self.stub(0x0804e398,lambda:None)
        self.stub(0x0803cdfc,lambda:self.exits.append(self.reg(0)))
        self.stub(0x080a4538,lambda:1)
        self.stub(0x08001040,self.rect)
        self.stub(0x0804359c,self.label)
        for a in (0x08022454,0x0803e508,0x0803d982,0x08036c28): self.stub(a,lambda:None)
        self.stub(0x0803e484,lambda:self.spi.append(self.reg(0)&255))
        self.put(0x20000828,3); self.put(0x200000c9,mount)
        self.put(0x20000829,5); self.put(0x2000082b,17)
        self.put(0x200000bc,3); self.put(0x20000be3,11)
        self.u.mem_write(0x20000afa,bytes([slot0,1,1,1,2]))
        for i in range(12): self.put(0x1000ffa0+2*i,1 if i in (0,3,8) else 2)
        self.put(0x40020810,0x1000,4)
        self.call(0x0804b36c,0x10000000,0xfd10,stop=0x0804b370)
        self.call(0x0802d7f4,stop=0x0802d7f8)
        self.ledger=self.read(0x1000fd10,32)
        self.tick(500)
        assert not self.frames
    def pool(self):
        assert self.reg(0)==0x10000000 and self.reg(1)==0xfc90
        return self.reg(0)
    def read(self,a,n):return bytes(self.u.mem_read(a,n))
    def get(self,a,n=1):return int.from_bytes(self.read(a,n),'little')
    def put(self,a,v,n=1):self.u.mem_write(a,(v%(1<<(8*n))).to_bytes(n,'little'))
    def reg(self,i):return self.u.reg_read(R[i])
    def call(self,a,*args,stop=END):
        if isinstance(a,str):a=self.sym[a]
        self.u.reg_write(UC_ARM_REG_SP,STACK); self.u.reg_write(UC_ARM_REG_LR,END|1)
        for r,v in zip(R,args):self.u.reg_write(r,v)
        self.u.emu_start(a|1,stop,count=400000)
        assert self.u.reg_read(UC_ARM_REG_PC)==stop,(hex(a),hex(self.u.reg_read(UC_ARM_REG_PC)))
        return self.reg(0)
    def stub(self,a,cb):
        def f(u,pc,size,user):
            val=cb()
            if isinstance(val,int):u.reg_write(R[0],val)
            u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
        self.u.hook_add(UC_HOOK_CODE,f,begin=a,end=a)
    def tick(self,dt):
        self.t=(self.t+dt)&0xffffffff
        self.spi=[]
        self.call(0x08055d6e,stop=0x08055d72)
        if self.spi:
            assert self.spi[0]==0x7f and self.spi[5:]==[0x35,0x3b],self.spi
            frame=bytes(self.spi[1:5])
            assert frame[0]==0xa9 and frame[1]<16 and frame[2] in (0xd3,0xd1),frame
            assert not self.frames or (self.t-self.frames[-1][0])&0xffffffff>=100
            self.frames.append((self.t,frame))
    def drain(self,n=36):
        for _ in range(n):self.tick(100)
    def touch(self,x,y,pressed):
        # Raw sample in the LVGL timer's stack frame. Exercise rotation,
        # the actual pointer trampoline, and the state forwarded to LVGL.
        indev, idev_driver, display, disp_driver = (0x20021000+i*0x100 for i in range(4))
        self.put(indev,idev_driver,4)
        self.put(idev_driver+16,display,4)
        self.put(display,disp_driver,4)
        self.u.mem_write(disp_driver,struct.pack('<hh',172,320))
        self.put(disp_driver+16,0x10) # rotation 1
        self.u.mem_write(STACK,struct.pack('<hh',y,319-x)+bytes(10)+bytes([pressed,0]))
        self.u.reg_write(UC_ARM_REG_R4,indev)
        self.call(0x08049674,0,idev_driver,stop=0x080496e4)
        assert struct.unpack('<hh',self.read(STACK,4))==(x,y)
        assert self.get(indev+4)==0
    def tap(self,x,y):self.touch(x,y,1);self.touch(x,y,0)
    def wheel(self,delta=0,down=False):
        self.put(0x20000094,delta,4);self.put(0x40020810,0 if down else 0x1000,4)
        self.call(0x0803b670,0,DATA)
        assert self.get(DATA+12,2)==0 and self.get(DATA+14)==0
    def set(self):self.wheel(down=True); self.wheel()
    def rect(self):
        box=struct.unpack('<hhhh',self.read(self.reg(2),8))
        self.rects.append((box,self.get(self.reg(1)+4,2)))
    def label(self):
        txt=self.read(self.reg(3),64).split(b'\x00')[0].decode()
        self.text.append((txt,self.get(self.reg(1)+12,2)))
    def draw(self):
        self.text=[];self.rects=[]
        self.put(DATA+16,0x08001041,4)
        self.call(0x0804e98c,ROOT,25,DATA,stop=0x0804e990)
        return self.text
    def values(self):return [f for _,f in self.frames]
def a9(g,op,value):return bytes((0xa9,(g+10)%16,op,value))

WHITE, YELLOW, GRAY = 0xffff, 0xfd20, 0x8410
BACK = '\ue692'
UP = '\ue6be'
NAMES = list('MABCDEF0123456789')
SYNC_TAP = (132,149)
BACK_TAP = (289,149)
LEVEL_TAP = (205,149)

def verify_package(folder, base_path):
    from build import BASE, START, END as WINDOW_END, DIGEST, HOOKS, MENU_SHA, elf_info, branch
    meta = json.loads((folder/'manifest.json').read_text())
    package = (folder/'iT32_V1.18.bin').read_bytes()
    base = base_path.read_bytes()
    menu = (HERE.parent/'drawer50/menu2.bin').read_bytes()
    elf = (folder/'model.elf').read_bytes()
    payload, symbols = elf_info(elf)
    assert hashlib.sha256(menu).hexdigest() == MENU_SHA
    assert hashlib.sha256(base).hexdigest() == meta['base_sha256']
    assert hashlib.sha256(package).hexdigest() == meta['sha256']
    assert len(package) == meta['package_bytes'] == len(base) == len(menu) == 0xe1028
    assert meta['symbols'] == {k:hex(v) for k,v in symbols.items()}
    assert (meta['payload_bytes'], meta['window_free']) == (len(payload), WINDOW_END-START-len(payload))
    assert base[START-BASE:WINDOW_END-BASE] == bytes([255])*(WINDOW_END-START)
    assert package[0xa0000:DIGEST] == menu[0xa0000:DIGEST]
    assert package[DIGEST+16:] == menu[DIGEST+16:]
    expected = bytearray(base)
    expected[START-BASE:START-BASE+len(payload)] = payload
    for site, preimage, name, link in HOOKS:
        off = site-BASE
        assert expected[off:off+4] == bytes.fromhex(preimage)
        expected[off:off+4] = branch(site,symbols[name],link)
    if 'integration' in meta:
        import runpy
        expected[DIGEST:DIGEST+16] = hashlib.md5(expected[:DIGEST]).digest()
        assert hashlib.sha256(expected).hexdigest() == meta['model_sha256']
        names=meta['layers']
        assert names in (['menu-iteration'], ['menu-iteration','multi-iteration'],
                         ['menu-iteration','multi-iteration','sr-iteration','journal-iteration'])
        for name in names:
            runpy.run_path(str(HERE.parent/name/'overlay.py'))['apply'](expected)
    expected[DIGEST:DIGEST+16] = hashlib.md5(expected[:DIGEST]).digest()
    assert expected == package
    print('BIN', meta['sha256'], ' ELF', hashlib.sha256(elf).hexdigest())
    print('BASE', meta['base_sha256'], ' MD5', package[DIGEST:DIGEST+16].hex())
    print(f'PASS package {len(package)} B; ELF payload {len(payload)} B; {len(HOOKS)*4} B hooks; '
          f'{meta.get("contiguous_tail_bytes",meta["window_free"])} B contiguous free; X5 and footer match original')

def check_home(folder):
    r = Rig(folder)
    home = r.draw()
    assert [label for label,_ in home[:18]] == NAMES+['ALL']
    assert ('闪灭',WHITE) in home and ('同步',WHITE) in home and (BACK,WHITE) in home
    assert ('A',WHITE) in home and ('D',GRAY) in home
    assert ((95,9,99,13),WHITE) in r.rects
    assert ((251,9,255,13),WHITE) not in r.rects
    r.tap(228,24)  # gray D
    r.wheel(1)
    r.set()  # A
    r.tap(180,22)  # C
    assert ('A',YELLOW) in r.draw() and ('C',YELLOW) in r.text and ('B',WHITE) in r.text
    r.tick(74)
    assert not r.frames
    r.tick(1)
    r.tick(99)
    assert r.values() == [a9(0,0xd3,1)]
    r.tick(1)
    assert r.values() == [a9(0,0xd3,1),a9(2,0xd3,1)]
    r.tap(285,105)  # ALL, mixed -> on. Already-sent A and C stay on.
    r.drain()
    enabled_external = (0,1,2,4,7,12)
    assert r.values()[2:] == [a9(i,0xd3,1) for i in enabled_external if i not in (0,2)]
    assert r.get(0x20000ae8) == r.get(0x2000153d) == 1
    assert ('ALL',YELLOW) in r.draw()
    n = len(r.frames)
    r.set()  # focused ALL, all on -> off
    r.drain()
    assert r.values()[n:] == [a9(i,0xd3,0) for i in enabled_external]
    assert r.get(0x20000ae8) == r.get(0x2000153d) == 0
    assert r.read(0x1000fd10,32) == r.ledger
    for mount,mode,local_ok,inter_ok in ((1,0,True,True),(1,1,True,True),
                                         (1,2,False,True),(1,255,False,True),(0,1,False,False)):
        q = Rig(folder,mount,mode)
        assert ('M',WHITE if local_ok else GRAY) in q.draw()
        q.tap(24,22)
        assert q.get(0x20000ae8) == q.get(0x2000153d) == local_ok
        q.tap(51,149)
        assert q.get(0x20000af1) == q.get(0x20001548) == inter_ok
        q.tap(*BACK_TAP)
        q.call(0x0802d7f4,stop=0x0802d7f8)
        assert ('闪灭',YELLOW if inter_ok else GRAY) in q.draw()
        q.tap(51,149)
        assert q.get(0x20000af1) == q.get(0x20001548) == 0
        q.drain()
        assert not q.frames
    print('PASS scene11 grid, pointer rotation, encoder SET, A/C yellow, B white, D gray, ALL both ways')
    print('PASS M mount + slot 0 TTL/manual gate; local power mirrors; Inter preset with slot disabled; no remote Inter')

def check_details(folder):
    r = Rig(folder)
    r.tap(80,22)  # A on, no remembered value
    r.drain()
    assert r.values() == [a9(0,0xd3,1)]
    for x,y in ((20,12),(80,65),(182,102),(132,140)):
        r.touch(x,y,1)
        r.touch(x,y+27,1)
        assert ('ALL',WHITE) in r.draw()
        r.wheel(down=True)
        r.touch(x,y+28,1)
        assert ('\ue694',WHITE) in r.draw()  # before lifting the finger
        r.touch(112,79,1)
        r.wheel(3,down=True)
        r.touch(112,79,0)
        r.wheel()
        assert ('\ue694',WHITE) in r.draw() and r.call('strength',2)==0
        r.tap(63,30)
    r.tap(*LEVEL_TAP)
    for page,count in ((0,10),(1,7)):
        labels = r.draw()
        assert labels[:2] == [(UP,WHITE),(('\ue695' if page else '\ue694'),WHITE)]
        if not page: assert ('A',YELLOW) in labels and ('B',WHITE) in labels and ('D',GRAY) in labels
        assert [s for s,_ in labels[2::2]] == NAMES[page*10:page*10+count]
        # Exercise both edges of every row, the header seam and unused cells.
        for col in range(2):
            for row in range(5):
                idx = page*10+5*col+row
                for x,y in ((col*160,32+28*row),(col*160+159,59+28*row)):
                    assert r.call('key_at',x,y) == (idx if idx<17 else 255)
        assert r.call('key_at',159,30)==21 and r.call('key_at',160,30)==22
        assert r.call('key_at',200,31)==255
        r.tap(319 if page else 160,30)
    assert r.values() == [a9(0,0xd3,1)]
    r.touch(12,73,1)  # start on A's name, cross B, release over the other column
    r.touch(80,106,1)
    r.drain(4)
    assert r.call('strength',2)==64 and r.values()==[a9(0,0xd3,1),a9(0,0xd1,64)]
    r.touch(200,140,0)
    r.drain(3)
    assert r.values() == [a9(0,0xd3,1),a9(0,0xd1,64),a9(0,0xd1,100)]
    assert r.call('strength',4)==0 and r.call('strength',1<<5)==0
    r.tap(1,88)  # left of B's rail, unknown -> stage 10
    assert r.call('strength',4)==10
    r.tap(159,59) # right edge M -> local level 10
    assert r.get(0x20000ae9)==9
    r.set()
    r.wheel(-3)
    assert r.get(0x20000ae9)==9 and ('7',WHITE) in r.draw()
    r.set()
    assert r.get(0x20000ae9)==6
    r.wheel(1)  # M -> A
    r.set()
    r.wheel(-7)
    r.drain(2)
    assert r.call('strength',2)==100 and ('93%',YELLOW) in r.draw()
    r.set()
    r.drain(2)
    assert r.values()[-1]==a9(0,0xd1,93)
    r.tap(300,10)
    r.tap(115,128)  # numeric group 6 on page 2
    assert r.call('strength',1<<13)==99
    r.tap(315,170)  # unused row
    r.drain(2)
    assert len(r.frames)==4
    r.tap(300,10)  # page 1, PAGE retains focus
    r.wheel(-1)    # BACK
    r.set()
    assert ('ALL',WHITE) in r.draw() and not r.exits
    r.tap(125,22)
    r.drain(2)
    assert r.values()[-2:] == [a9(1,0xd3,1),a9(1,0xd1,10)]
    r.tap(125,22)
    r.drain(1)
    assert r.values()[-1]==a9(1,0xd3,0)
    n = len(r.frames)
    r.tap(*LEVEL_TAP)
    r.tap(159,100)  # B OFF, new value stages
    r.drain(4)
    assert len(r.frames)==n
    r.tap(0,0)
    r.tap(125,22)
    r.drain(3)
    assert r.values()[n:]==[a9(1,0xd3,1),a9(1,0xd1,100)]
    print('PASS grid pull opens at 28 px before release, held SET and touch swallowed; both header and 28 px row boundaries')
    print('PASS 10+7 ordered rows, full-row clamp, locked cross-column drag, empty cells, M and RF dial preview/SET, return')
    print('PASS unknown/off tap stages level, remembered open D3 then D1, held drag and release both reach RF')

def check_gesture(folder):
    r = Rig(folder)
    r.tap(*LEVEL_TAP)
    r.tap(53,72)  # A stages 37%
    r.touch(49,72,1)
    r.touch(52,72,1)
    r.tick(100)
    assert ('A',WHITE) in r.draw() and ('37%',WHITE) in r.text and not r.frames
    r.call(0x08030d42,stop=0x08030d46)  # native RF traffic just before the slide
    r.touch(53,72,1)  # exactly 4 px, same as the staged level
    assert ('A',YELLOW) in r.draw() and ('37%',YELLOW) in r.text
    assert r.call('switch_state',2)==2

    # Feed samples faster than the edit debounce, including over B and across columns.
    start = r.t
    for x in (55,57,59,61,63,65,68,71,74,78,85,95,105,115,200):
        r.touch(x,100,1)
        r.tick(20)
    assert r.frames==[(start+100,a9(0,0xd3,1)),
                      (start+200,a9(0,0xd1,62)),(start+300,a9(0,0xd1,100))]
    assert ('A',YELLOW) in r.draw() and ('B',WHITE) in r.text
    assert r.call('strength',4)==0 and r.call('strength',1<<7)==0

    # Return to the last transmitted value inside one interval, then hold it.
    r.touch(53,72,1)
    r.tick(50)
    r.touch(200,100,1)
    r.tick(50)
    r.touch(201,100,1)
    r.tick(100)
    assert len(r.frames)==3
    r.put(0x1000ff90,1,2)
    r.touch(78,100,1)
    r.tick(100)
    r.touch(53,100,0)  # release on B while RF is busy; A keeps 37%
    r.tick(100)
    assert len(r.frames)==3 and r.call('strength',2)==37 and r.call('strength',4)==0
    r.put(0x1000ff90,0,2)
    r.tick(1)
    assert r.values()[3:]==[a9(0,0xd1,37)]

    r.touch(49,72,1)
    r.touch(53,72,1)
    r.tick(100)
    r.touch(53,72,0)
    r.tick(100)
    assert len(r.frames)==4
    r.tap(0,0)
    r.tap(80,22)  # A off after its 37% was submitted
    r.tick(100)
    r.tap(*LEVEL_TAP)
    r.touch(57,72,1)
    r.touch(53,72,0)  # threshold first reached on release, moving left
    r.drain(3)
    assert r.values()[4:]==[a9(0,0xd3,0),a9(0,0xd3,1),a9(0,0xd1,37)]
    r.touch(53,157,1)  # disabled D dragged into A
    r.touch(80,157,1)  # lock horizontal navigation on the gray row
    r.touch(80,72,1)
    r.touch(100,72,0)
    r.tick(100)
    assert ('D',GRAY) in r.draw() and r.call('strength',2)==37 and len(r.frames)==7
    print('PASS 4 px slide opens A, D3 then held D1 62/100 at 100 ms intervals, busy release D1 37, dedup and row lock')

    # Start B before A's release value has reached the radio. Both need 62%.
    r.touch(70,72,1)
    r.touch(78,72,0)
    r.touch(70,100,1)
    r.touch(76,100,1)
    r.touch(78,72,1)  # finger is back over A, gesture still belongs to B
    r.drain(3)
    r.touch(78,72,0)
    r.tick(100)
    assert r.values()[7:]==[a9(0,0xd1,62),a9(1,0xd3,1),a9(1,0xd1,62)]
    print('PASS consecutive A/B gestures retain each pending value even at the same percentage')

    for mount,mode,available in ((1,0,True),(1,1,True),(1,2,False),(0,1,False)):
        q = Rig(folder,mount,mode)
        q.tap(*LEVEL_TAP)
        q.touch(49,46,1)
        q.touch(53,46,1)
        assert ('M',YELLOW if available else GRAY) in q.draw()
        assert q.get(0x20000ae8)==q.get(0x2000153d)==available
        assert q.get(0x20000ae9)==(3 if available else 0)
        q.tick(100)
        q.touch(200,100,0)
        q.drain(2)
        assert q.get(0x20000ae9)==(9 if available else 0) and not q.frames
    print('PASS M mount and mode gate, immediate local power mirrors and quantized level, no external frames')

def check_navigation(folder):
    r = Rig(folder)
    suspends = []
    # This branch owns recognition through the external suspend_model() entry.
    r.stub(r.sym['suspend_model'],lambda: suspends.append(r.t))
    r.tap(*LEVEL_TAP)
    for x,y,end_x in ((200,15,172),(312,45,284),(115,156,87)):
        # Page 1 to 2, using header, right screen edge and disabled D respectively.
        r.touch(x,y,1)
        r.touch(end_x+1,y,1)
        assert ('\ue694',WHITE) in r.draw()
        r.touch(end_x,y,1)
        assert ('\ue695',WHITE) in r.draw()
        r.touch(x,73,1)
        r.touch(x,73,0)
        assert ('\ue695',WHITE) in r.draw()
        back_x,back_y = (7,129) if y==45 else (230,157)  # left edge or empty row
        r.touch(back_x,back_y,1)
        r.touch(back_x+28,back_y,0)
        assert ('\ue694',WHITE) in r.draw()

    # A reverse swipe that returns to its key, and a downward row gesture
    # followed by horizontal motion, must consume both the motion and the tap.
    for x,y,dx,dy in ((230,12,40,0),(7,72,35,0),(53,72,5,32)):
        r.touch(x,y,1)
        r.touch(x+dx,y+dy,1)
        r.touch(x+50,y,1)
        r.touch(x,y,0)
        assert ('\ue694',WHITE) in r.draw() and ('A',WHITE) in r.text
    r.tap(160,30)
    r.touch(230,12,1)
    r.touch(180,12,1)  # page 2 has no further page to its left
    r.touch(230,12,0)
    assert ('\ue695',WHITE) in r.draw()
    assert r.call('strength',2)==0 and r.get(0x20000ae8)==r.get(0x20000ae9)==0
    r.drain(3)
    assert not r.frames and not suspends

    for count,y in enumerate((129,72),start=1):  # second page, then first
        r.touch(51,y,1)
        r.touch(56,y-9,1)  # vertical intent with >4 px of horizontal jitter
        r.touch(70,y-27,1)
        assert len(suspends)==count-1
        r.touch(70,y-28,1)
        assert len(suspends)==count
        r.touch(110,y,1)
        r.touch(110,y,0)
        assert len(suspends)==count and not r.exits
        if count==1: r.tap(160,30)
    r.tick(100)
    assert not r.frames and r.call('strength',2)==r.call('strength',1<<13)==0
    r.touch(78,72,1)
    r.touch(74,72,1)  # lock A, then move through the upward and leftward thresholds
    r.touch(74,12,1)
    r.touch(7,12,0)
    r.drain(2)
    assert ('\ue694',WHITE) in r.draw() and len(suspends)==2
    assert r.values()==[a9(0,0xd3,1),a9(0,0xd1,10)]
    r.tap(159,30)
    assert (BACK,WHITE) in r.draw() and not r.exits
    r.touch(132,149,1)  # HOME footer SYNC, swipe up through the ordinary BACK path
    r.touch(136,121,1)
    assert r.exits==[0] and not r.call('session')
    r.touch(136,121,0)
    r.tick(100)
    assert len(r.frames)==2 and len(suspends)==2
    print('PASS 160 px header keys, directional navigation from header/edges/gray/empty rows, reverse swipes consumed')
    print('PASS vertical jitter locks before dimming, both pages dispatch suspend once, header and HOME use ordinary BACK')

def cycle(on, levels=None):
    levels = levels or {}
    frames = []
    for i in range(16):
        frames.append(a9(i,0xd3,int(i in on)))
        if i in on and i in levels:
            frames.append(a9(i,0xd1,levels[i]))
    return frames

def check_sync(folder):
    for mount in (0,1):
        r = Rig(folder,mount)
        r.tap(*SYNC_TAP)
        assert ('同步',WHITE) in r.draw() and (BACK,WHITE) in r.text
        assert len(r.text)==22 and not any(s=='取消' for s,_ in r.text)
        for addr,size,value in ((0x200000a5,1,0x80),(0x1000ff90,2,1)):
            r.put(addr,value,size)
            r.drain(4)
            assert not r.frames
            r.put(addr,0,size)
        r.drain()
        assert r.values()==cycle([])
        r.drain()
        assert r.values()==cycle([])
    # Make the native wrapper decline a send after the scheduler's first
    # busy check. No SPI submission means this group must still be pending.
    q = Rig(folder)
    q.tap(*SYNC_TAP)
    late_busy = q.u.hook_add(UC_HOOK_CODE,lambda *_: q.put(0x200000a5,128),
                             begin=0x08022dbc,end=0x08022dbc)
    q.tick(100)
    assert not q.frames
    q.u.hook_del(late_busy)
    q.put(0x200000a5,0)
    q.drain()
    assert q.values()==cycle([])
    r = Rig(folder)
    r.tap(80,22)
    r.tap(180,22)
    # Seed known levels without involving gesture timing in RF scheduling checks.
    r.call('set_strength',1<<1,37,0)
    r.call('set_strength',1<<2,62,0)
    r.drain()
    n=len(r.frames)
    r.tap(*SYNC_TAP)
    r.tick(100)
    assert r.values()[n:]==[a9(0,0xd3,1)]
    r.tap(80,22)  # A already went out. Its pending D1 must disappear.
    r.tap(125,22) # B now yellow/known, C yellow/unknown
    r.tap(*SYNC_TAP)
    r.tap(*SYNC_TAP)
    r.drain()
    expected=cycle({1,2},{1:62})
    assert r.values()[n+1:]==expected
    assert r.read(0x1000fd10,32)==r.ledger
    n=len(r.frames)
    r.tap(*SYNC_TAP)
    r.drain(2)  # A off then B on
    r.put(0x20000afc,2) # disable B before its forced D1
    r.drain()
    assert r.values()[n:]==[a9(0,0xd3,0),a9(1,0xd3,1),a9(1,0xd3,0)]+cycle({2})[2:]
    n=len(r.frames)
    r.tap(*SYNC_TAP)
    r.drain(1)
    r.tap(80,22)  # sent A off this pass. Edit after dispatch without re-sync.
    r.drain()
    assert r.values()[n:]==[a9(0,0xd3,0)]+cycle({0,2},{0:37})
    print('PASS explicit zero-selection sync: both mounts, 16 addressed OFF, busy retry, no idle repeat')
    print('PASS forced sync restarts from latest request, known yellow D3+D1, unknown yellow D3, white/gray D3 OFF')
    print('PASS pending D1 suppressed after disable or deselection, latest edit after dispatched group')
    print('TRACE restarted sync:', ' '.join(f.hex() for f in expected))

def check_background(folder):
    r = Rig(folder)
    r.call('set_strength',1<<1,37,0)
    r.tap(80,22)
    r.drain(2)
    n=len(r.frames)
    r.tap(*SYNC_TAP)
    r.tick(100)
    r.tap(*BACK_TAP)
    assert r.exits==[0] and not r.call('session')
    r.put(0x20000be3,1) # stock navigation stub completed return to master
    r.put(0x1000ff90,1,2)
    r.drain(6)
    assert r.values()[n:]==[a9(0,0xd3,1)]
    r.put(0x1000ff90,0,2)
    r.call(0x08030d42,stop=0x08030d46) # native trigger traffic in ordinary scene
    r.tick(99)
    assert len(r.frames)==n+1
    r.tick(1)
    r.drain(35)
    assert r.values()[n:]==cycle({0},{0:37})
    n=len(r.frames)
    r.drain(50)
    r.put(0x20000be3,11)
    r.call(0x0802d7f4,stop=0x0802d7f8)
    assert ('A',YELLOW) in r.draw() and r.call('strength',2)==37
    r.drain(3)
    assert len(r.frames)==n

    q=Rig(folder)
    q.tap(180,22)
    q.put(0x20000be3,1)  # native navigation with an ordinary group edit pending
    q.drain(20)
    assert q.values()==[a9(2,0xd3,1)] and not q.call('session')
    conflicts = (
        ('CH',0x20000829,8),('ID',0x2000082b,99),('identity',0x200000bc,2),
        ('mount',0x200000c9,0),('RF role',0x20000828,4),('receiver role',0x20000af9,2),
        ('TEST muted',0x1000fd14,1),('TEST active',0x1000fd16,1),('TEST closing',0x1000fd17,1),
        ('TEST busy',0x1000fd19,1),('TEST screen',0x1000fda3,4))
    for background in (False,True):
        for name,addr,value in conflicts:
            q=Rig(folder)
            q.tap(80,22)
            q.call('set_strength',1<<1,37,0)
            q.tap(*SYNC_TAP)
            q.tick(100)
            assert q.values()==[a9(0,0xd3,1)]
            if background:
                q.tap(*BACK_TAP)
                q.put(0x20000be3,1)
            original=q.get(addr)
            q.put(addr,value)
            q.drain(4)
            assert not q.call('session') and q.get(addr)==value, name
            q.put(addr,original)
            q.put(0x20000be3,11)
            q.call(0x0802d7f4,stop=0x0802d7f8)
            q.drain(35)
            assert q.values()==[a9(0,0xd3,1)] and q.call('strength',2)==0, name
    print('PASS one-tap drawer return, background D1 + remaining D3, RF quiet interval, same-context re-entry and no idle repeat')
    print(f'PASS {len(conflicts)} ownership changes x foreground/background cancel before next D1/D3 and stay cancelled on re-entry')

def main(folder, base=None, gesture_only=False, alignment_only=False):
    verify_package(folder, base or HERE.parent/'space50-impl/menu2-space50.bin')
    # Keep the older gesture contract available for previously built images.
    symbols = json.loads((folder/'manifest.json').read_text())['symbols']
    if 'advance_transition' in symbols:
        from test_ui_iteration import (check_colors, check_relative, check_navigation as check_pages,
                                       check_wake_dial, check_set_touch)
        check_colors(folder)
        if alignment_only:
            check_home(folder)
            return
        check_relative(folder)
        check_pages(folder)
        check_wake_dial(folder)
        check_set_touch(folder)
        if not gesture_only:
            check_home(folder)
            check_sync(folder)
            check_background(folder)
        return
    if alignment_only:
        check_home(folder)
        return
    check_details(folder)
    check_gesture(folder)
    check_navigation(folder)
    if gesture_only:
        return
    check_home(folder)
    check_sync(folder)
    check_background(folder)

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path,nargs='?',default=HERE/'final')
    parser.add_argument('--base',type=Path)
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--gesture',action='store_true',help='run only level input, live-slide and navigation checks')
    group.add_argument('--alignment',action='store_true',help='verify image packaging and grid actions including ALL')
    args=parser.parse_args()
    main(args.folder,args.base,args.gesture,args.alignment)
