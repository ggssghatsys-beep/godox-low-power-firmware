"""Touch-driver replay and 480x360 LCD capture from the linked candidate ROM."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
PORT=HERE.parents[2]
sys.path.insert(0,str(PORT/'groups/select-light'))
from verify_ui import UI, BASE, Capture, rect
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_R1


def replay(m):
    rec=json.loads((HERE/'candidate'/f'{m}.json').read_text())
    image=(HERE/'candidate'/rec['file']).read_bytes()
    assert hashlib.sha256(image).hexdigest()==rec['sha256']
    ui=UI(m,image,json.loads((PORT/'groups/ui/candidate/manifest.json').read_text())[m]);cap=Capture(ui,image)
    out=HERE/'evidence'/m
    out.mkdir(exist_ok=True,parents=True)
    frames={}
    writes=[]
    ram=json.loads((PORT/'link/page/native.json').read_text())[m]['ram']
    ui.u.mem_write(ram['mode']+1,b'\x01')
    ui.u.mem_write(ram['power']+1,b'\x32')
    def setter(u,*_):
        writes.append((u.reg_read(UC_ARM_REG_R0),u.reg_read(UC_ARM_REG_R1)))
    ui.u.hook_add(UC_HOOK_CODE,setter,begin=0x080bcda0,end=0x080bcda0)
    def state(): return [ui.call(0x080bcda4-BASE,i) for i in range(16)]
    def shot(name): frames[name]=cap.take(name,out)
    def sid(): return ui.u.mem_read(ui.ui+7,1)[0]
    def root(): return ui.get(ui.screen(),-1)
    def swipe(x,y,dx=0,dy=0):
        for k in range(9): ui.feed('touch',1,x+dx*k//8,y+dy*k//8)
        ui.feed('touch',0,x+dx,y+dy)
        ui.settle(); ui.layout_now()
    def tap(x,y): swipe(x,y)
    def rows():
        p=root(); assert len(ui.children(p))==19,('zoom widgets',sid(),len(ui.children(p)))
        return [(ui.caption(ui.get(p,1+6*i)),ui.caption(ui.get(p,4+6*i))) for i in range(3)]
    def gr():
        assert sid()==1 and not ui.rd(ui.get(ui.screen(),13)+28)&1
    def back(): tap(441,25)
    def label(i): return ui.caption(ui.get(ui.get(root(),i),0))
    # Compare native decoder output on the composed image against known same-mount pixels.
    shot('drawer')
    icons=json.loads((HERE.parent/'pictures/evidence'/m/'results.json').read_text())['icons']
    for icon in icons.values():
        x,y,w,h=icon['rect'];frame=cap.frames[-1]
        crop=b''.join(frame[2*(480*r+x):2*(480*r+x+w)] for r in range(y,y+h))
        assert hashlib.sha256(crop).hexdigest()==icon['rgb565_sha256']
    initial=state(); assert initial==[255]*16
    ui.open(True); ui.layout_now()
    assert rows()==[('M','--'),('A','AUTO'),('B','AUTO')]
    back_obj=ui.get(root(),0)
    assert rect(ui,back_obj)==(402,0,479,51) and ui.caption(ui.get(back_obj,0))=='\ue692'
    shot('first')
    tap(417,104);swipe(160,126,150,0)
    assert state()==initial and writes==[]
    values=['AUTO','24mm','28mm','35mm','50mm','70mm','80mm','105mm','135mm','200mm']
    for i in range(1,10):
        tap(416,195)
        assert rows()[1:]==[('A',values[i]),('B','AUTO')] and state()==[i]+initial[1:]
    tap(416,195);assert state()[0]==9
    for i in reversed(range(9)):
        tap(98,195);assert rows()[1]==('A',values[i]) and state()[0]==i
    tap(98,195);assert state()[0]==0
    swipe(137,228,202,0); tap(416,297)
    assert rows()==[('M','--'),('A','200mm'),('B','24mm')] and state()==[9,1]+initial[2:]
    shot('A-200-B-24')
    last_write=len(writes)
    names='MABCDEF0123456789'
    for i in range(1,15):
        swipe(230,316,0,-100)
        assert ''.join(g for g,v in rows())==names[i:i+3]
    swipe(230,316,0,-100)
    assert len(writes)==last_write and state()==[9,1]+initial[2:]
    swipe(137,328,202,0)
    assert rows()==[('7','AUTO'),('8','AUTO'),('9','200mm')] and state()==[9,1]+[255]*13+[9]
    shot('bottom-9-200')
    for i in range(6): swipe(210,66,0,270)
    assert rows()==[('M','--'),('A','200mm'),('B','24mm')]
    back(); assert sid()==5 and not ui.rd(ui.drawer()+28)&1
    # Enter the same page from Gr with each type of parked view present.
    ui.open();ui.layout_now();ui.click(ui.keys()[1]);ui.assert_title('P8')
    swipe(310,318,-96,0);gr();swipe(456,54,-90,0)
    assert rows()[1]==('A','200mm');back();gr();swipe(110,150,100,0)
    assert sid()==5;ui.assert_title('P8');shot('preset-restored')
    swipe(310,318,-96,0);gr();swipe(10,40,210,0);assert sid()==5
    tile=next(t for t in ui.children(ui.drawer()) if ui.get(t,0) and ui.caption(ui.get(t,0))=='Sync')
    ui.callfn('focus',tile);ui.feed('wheel',1);ui.feed('wheel',0);ui.layout_now()
    ui.click(ui.get(root(),1));assert label(1)=='*B'
    ui.click(ui.get(root(),-1));ui.layout_now()
    ui.click(ui.get(root(),1));ui.click(ui.get(root(),3));assert label(1)=='*All +0.10'
    swipe(350,321,-100,0);gr();swipe(479,335,-90,0);assert rows()[2]==('B','24mm')
    swipe(32,185,120,0);gr();swipe(110,150,100,0)
    assert sid()==5 and label(1)=='*All +0.10' and label(0)==' Select +0.00';shot('sync-restored')
    ui.click(ui.get(root(),6));ui.layout_now();assert label(1)=='*B'
    swipe(350,321,-100,0)
    if sid()==5:
        ui.click(ui.get(root(),-1));ui.layout_now();ui.click(ui.get(root(),7));ui.settle();ui.layout_now()
    gr();swipe(110,150,100,0);assert rows()[1:]==[('A','200mm'),('B','24mm')];back();gr()
    assert state()==[9,1]+[255]*13+[9]
    report=dict(model=m,sha256=rec['sha256'],initial=initial,final=state(),setter_calls=writes,frames=frames,
                passed=['drawer icon pixels','drawer Zoom','M read only','all A settings and clamps','row isolation',
                        'vertical scroll no setter','group 9 rail','edge entry with parked Preset and Sync',
                        'P8 restored','Sync B and All +0.10 restored','unparked Gr -> Zoom','native return'])
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    print(m,rec['sha256'],'PASS',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--models',default='FCNOS')
    for model in p.parse_args().models: replay(model)
