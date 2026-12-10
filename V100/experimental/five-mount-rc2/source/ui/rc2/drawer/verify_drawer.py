"""Replay native ROM touch and encoder input and capture the native LCD flushes."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
PORT = HERE.parents[2]
sys.path.insert(0, str(PORT/'groups/select-light'))
from verify_ui import UI, BASE, Capture, peripheral_fixture, rect
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0

NAME = 'V100F_V1.03.bin'
OFFSETS = (0x40, 0x68, 0x6c, 0x48, 0x44, 0x64, 0x70)
SHOE, TX, RX, MENU, RADIO, SHOOT, PRESET, ZOOM, LAMP, STEP, SELECT, SYNC = range(12)
KEYS = (MENU, RADIO, SHOOT, PRESET, LAMP, STEP, SELECT, SYNC)
ENABLED = ({MENU, STEP}, set(KEYS), {MENU, RADIO, STEP})

class Replay:
    def __init__(self, image, language=0, model="F"):
        self.model = model
        self.delta = {"C":0x7d4,"F":0x8b0,"S":0x920,"N":0,"O":-0x24c}[model]
        record = json.loads((PORT/'groups/ui/candidate/manifest.json').read_text())[model]
        self.u = UI(model, image, record, language=language)
        self.stream, self.modes = peripheral_fixture(self.u)
        self.lcd = Capture(self.u, image)

    def scene(self): return self.u.u.mem_read(self.u.ui+7, 1)[0]
    def role(self): return self.u.u.mem_read(self.u.fn['role'], 1)[0]
    def root(self): return self.u.rd(self.u.ui + OFFSETS[self.scene()])
    def layout(self): self.u.call(0x36104 + self.delta, self.root())
    def key(self, index): return self.u.get(self.u.drawer(), index)

    def set_key(self, target):
        self.u.callfn('focus', target)
        self.u.feed('wheel', 1)
        self.u.feed('wheel', 0)
        self.u.settle()

    def swipe(self, x, y, dx, dy):
        for n in range(9): self.u.feed('touch', 1, x+n*dx//8, y+n*dy//8)
        self.u.feed('touch', 0, x+dx, y+dy)
        self.u.settle()
        self.layout()

    def enter(self, role):
        self.u.callfn('navigate', role, 5)
        self.u.settle()
        self.layout()
        self.swipe(10,40,210,0)
        assert self.scene() == 5

    def matrix(self, role):
        u = self.u
        keys = u.children(u.drawer())
        assert len(keys)==12
        assert self.role()==(0,3,4)[role]
        visible = {i for i,t in enumerate(keys) if not u.rd(t+28)&1}
        assert visible == set(KEYS)|{role}, visible
        cells = (MENU,RADIO,role,STEP,SYNC,PRESET,SHOOT,LAMP,SELECT)
        for n, i in enumerate(cells):
            col, row = n%3, n//3
            box = ((16,169,321)[col], 14+114*row, (158,310,463)[col], 117+114*row)
            assert rect(u,keys[i])==box,(i,rect(u,keys[i]),box)
            enabled = i in ENABLED[role] or i==role
            disabled = bool(u.u.mem_read(keys[i]+32,1)[0]&128)
            assert bool(u.rd(keys[i]+28)&2)==enabled and disabled!=enabled
        return keys

    def reject_gray(self, role):
        u = self.u
        keys = self.matrix(role)
        gray = set(KEYS)-ENABLED[role]
        for i in sorted(gray):
            before = (self.root(),u.children(self.root()),u.rd(0x1000ffe4),bytes(self.stream))
            u.click(keys[i]); u.settle()
            self.set_key(keys[i])  # stronger than an ordinary encoder traversal
            assert self.scene()==5 and before==(self.root(),u.children(self.root()),u.rd(0x1000ffe4),bytes(self.stream)),i
        seen = set()
        u.callfn('focus',keys[role])
        for delta in (1,-1):
            for _ in range(14):
                u.feed('wheel',diff=delta)
                idx = keys.index(u.callfn('focused',u.callfn('group')))
                assert idx not in gray and idx in ENABLED[role]|{role}, (role,idx)
                seen.add(idx)
        assert seen==ENABLED[role]|{role}, seen
        return {'rejected_touch_and_forced_focus_SET':sorted(gray),'encoder_reached':sorted(seen)}

    def local_lamp(self, out):
        u = self.u
        assert self.scene()==RX and self.role()==4
        self.swipe(240,6,0,340)
        root = self.root()
        panel = u.get(root,-1)
        body = u.get(u.get(panel,0),0)
        key = u.get(u.get(body,0),3)
        assert u.caption(u.get(key,0))=='造型灯' and rect(u,key)==(17,153,158,279)
        codes=[]
        def record(cpu,*_):
            event=cpu.reg_read(UC_ARM_REG_R0)
            if u.rd(event+4)==key: codes.append(cpu.mem_read(event+8,1)[0])
        cb=u.rd(u.rd(u.rd(key+8)+12))&~1
        self.local_cb=cb
        u.u.hook_add(UC_HOOK_CODE,record,begin=cb,end=cb)
        frames=[]
        for action in ('open','on','off'):
            if action!='open':
                codes.clear(); u.click(key); u.settle()
                assert 4 in codes and self.scene()==RX and u.get(root,-1)==panel, codes
            frames.append(self.lcd.take('rx-local-'+action,out))
        assert frames[0]['rgb565_sha256']!=frames[1]['rgb565_sha256']
        return frames


def run(image, out, model="F"):
    name=next((HERE/"candidate").glob(f"V100{model}_*.bin")).name
    image_name=name
    out.mkdir(parents=True,exist_ok=True)
    frames=[]; checks={}
    r=Replay(image,model=model); u=r.u; r.enter(TX)
    for role, name in [(TX,'tx'),(RX,'rx'),(SHOE,'shoe'),(TX,'tx-restored')]:
        keys=r.matrix(role)
        frames.append(r.lcd.take(name,out))
        if name=='tx':
            u.click(keys[SHOOT]);u.settle()
            assert u.rd(0x1000ffe4)==0x41534f4e
            frames.append(r.lcd.take('tx-shoot-on',out))
            pixel=(250*480+32)*2
            assert r.lcd.frames[-1][pixel:pixel+2]==b'\xe0\xff'
        elif role!=TX: checks[name]=r.reject_gray(role)
        else:
            assert u.rd(0x1000ffe4)==0x41534f4e
            u.click(keys[SHOOT]);u.settle();assert u.rd(0x1000ffe4)==0
            break
        u.click(keys[role]);u.settle();r.layout()
    u.click(r.key(TX));u.settle();r.layout(); r.swipe(470,65,-260,0)
    actual=r.local_lamp(out);frames.extend(actual)
    baseline=Replay((HERE.parent/'pictures/candidate'/image_name).read_bytes(),model=model); baseline.u.callfn('navigate',RX,5);baseline.u.settle();baseline.layout()
    with tempfile.TemporaryDirectory() as tmp:
        control=baseline.local_lamp(Path(tmp))
    assert [f['rgb565_sha256'] for f in actual]==[f['rgb565_sha256'] for f in control],(actual,control)
    assert r.local_cb==baseline.local_cb
    checks['rx_pull_down']={'native_callback':hex(r.local_cb|1),'original_frames_equal':3,'native_scene':2}
    for role in (SHOE,RX):
        r=Replay(image,model=model);r.enter(role);r.matrix(role)
        while r.role()!=3:
            r.u.click(r.key(SHOE if r.role()==0 else RX));r.u.settle();r.layout()
        r.u.click(r.key(SYNC));r.u.settle();r.layout();p=r.u.get(r.root(),-1)
        assert p!=r.u.drawer() and len(r.u.children(p))>=6
        r.set_key(r.u.get(p,-1));r.layout();value=r.u.get(r.root(),-1)
        assert 'Select' in r.u.caption(r.u.get(r.u.get(value,0),0))
    r=Replay(image,model=model);r.enter(TX);r.set_key(r.key(LAMP));r.layout();p=r.u.get(r.root(),-1)
    assert p!=r.u.drawer() and r.u.get(p,18+int(model!='C'))
    frames.append(r.lcd.take('tx-group-lamp',out));r.u.click(r.u.get(p,18+int(model!='C')));r.u.settle()
    assert r.u.get(r.root(),-1)==r.u.drawer()
    checks['tx_group_lamp']='SET opens group page, touch Back closes'
    checks['sync']='drawer built in shoe and receiver, switched to TX, picker -> Next -> values'
    result=dict(sha256=hashlib.sha256(image).hexdigest(),checks=checks,frames=frames)
    (out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS',result['sha256'],out)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--models',default='FCNOS')
    p.add_argument('--directory',type=Path,default=HERE/'candidate')
    p.add_argument('--tag',default='isolated')
    args=p.parse_args()
    for m in args.models:
        image,=args.directory.glob(f'V100{m}_*.bin')
        run(image.read_bytes(), HERE/'evidence'/f'{m}-{args.tag}', m)
