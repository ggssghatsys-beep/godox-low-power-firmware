"""Exercise native shortcuts and the remote mask on the rebuilt F image."""
from verify_drawer import (Replay, HERE, NAME, SHOE, TX, RX, MENU, RADIO, PRESET, STEP, SELECT,
                           BASE, UC_HOOK_CODE, UC_ARM_REG_R0)
import hashlib
import json
from pathlib import Path
import argparse


def run(image, out, composed,model="F"):
    from build_drawer import PORT,linker
    from profile_drawer import profile
    native=profile(model,linker,PORT)[0]
    out.mkdir(parents=True,exist_ok=True)
    frames=[]
    for role, key, destination in [(SHOE,MENU,3),(TX,RADIO,4),(RX,RADIO,4)]+[(s,STEP,6) for s in (SHOE,TX,RX)]:
        r=Replay(image,language=1,model=model);r.enter(role);r.set_key(r.key(key));r.layout()
        assert r.scene()==destination,(role,key,r.scene())
        if composed and key==STEP:
            page=r.u.get(r.root(),-1)
            assert [r.u.caption(r.u.get(b,0)) for b in r.u.children(page)][:6]==['1/128','1/256','1/512','1/1024','0.1','0.3']
            r.layout()
            r.u.click(r.u.get(page,6));r.u.settle();assert r.scene()==5
    r=Replay(image,language=1,model=model);r.enter(TX)
    frames.append(r.lcd.take('tx-english',out));r.set_key(r.key(PRESET));r.u.assert_title('P1')
    r=Replay(image,model=model);r.enter(TX);u=r.u;timers=[]
    def capture_timer(cpu,*_):
        t=cpu.reg_read(UC_ARM_REG_R0)
        if u.rd(t)==80: timers.append(t)
    u.u.hook_add(UC_HOOK_CODE,capture_timer,begin=(native['timer_create']-1+0x32),end=(native['timer_create']-1+0x32))
    def tick():u.call((u.rd(timers[-1]+8)&~1)-BASE,timers[-1])
    def open_picker():
        u.click(r.key(SELECT));u.settle();r.layout();page=u.get(r.root(),-1)
        assert len(u.children(page))==20 and u.caption(u.get(u.get(page,1),0))=='M' and not u.rd(u.get(page,1)+28)&2
        assert u.caption(u.get(u.get(page,19),0))=='\ue692'
        return page
    def modes():return [u.u.mem_read(r.modes+i,1)[0] for i in (0,2)]
    def tap(i):u.click(u.get(page,i));u.settle()
    page=open_picker();before=len(r.stream);tap(2)
    assert modes()==[2,1] and len(r.stream)>before
    tap(18);assert modes()==[1,1]
    tap(18);assert modes()==[2,2]
    tap(4);assert modes()==[2,1]
    frames.append(r.lcd.take('select-only-C',out))
    busy=0x20000035
    u.u.mem_write(busy,b'\x80');tap(19)
    assert u.caption(u.get(page,0))=='Busy'
    u.u.mem_write(busy,b'\0');tick();r.layout()
    assert u.get(r.root(),-1)==u.drawer() and modes()==[1,1]
    for i in (TX,RX,SHOE):u.click(r.key(i));u.settle();r.layout()
    page=open_picker();assert modes()==[2,1] and u.u.mem_read({'F':0x2000053c,'C':0x2000058b,'N':0x2000054a,'O':0x20000586,'S':0x2000058c}[model],1)==b'\1'
    u.u.mem_write(busy,b'\x80');u.callfn('erase',page)
    u.u.mem_write(busy,b'\0');tick();assert modes()==[1,1] and u.u.mem_read({'F':0x2000053c,'C':0x2000058b,'N':0x2000054a,'O':0x20000586,'S':0x2000058c}[model],1)==b'\0'
    if composed:
        r=Replay(image,model=model);r.enter(TX);r.swipe(470,65,-260,0);assert r.scene()==1
        r.swipe(456,54,-90,0);u=r.u;page=u.get(r.root(),-1)
        assert [u.caption(u.get(page,i)) for i in (1,4,7,10,13,16)]==['M','--','A','AUTO','B','AUTO']
        frames.append(r.lcd.take('zoom-from-gr',out));u.click(u.get(page,0));u.settle();assert r.scene()==1
    report={'sha256':hashlib.sha256(image).hexdigest(),'step_roles':[0,3,4], 'receiver_radio':True, 'preset':'P1',
            'remote_mask':'A and C mode bytes and SPI output, All/none, restore after role cycle and busy delete',
            'frames':frames,'composed_zoom_from_gr':composed}
    (out/'entries.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS',report['sha256'])

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--models',default='FCNOS')
    parser.add_argument('--composed',action='store_true')
    parser.add_argument('--directory',type=Path,default=HERE/'candidate')
    parser.add_argument('--tag',default='isolated')
    args=parser.parse_args()
    for m in args.models:
        image,=args.directory.glob(f'V100{m}_*.bin')
        run(image.read_bytes(),HERE/'evidence'/f'{m}-{args.tag}',args.composed,m)
