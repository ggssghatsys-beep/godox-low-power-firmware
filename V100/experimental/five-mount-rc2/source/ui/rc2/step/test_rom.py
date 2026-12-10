"""Drive native touch/encoder timers, read the active backend and capture LCD flushes."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

HERE=Path(__file__).resolve().parent
PORT=HERE.parents[2]
sys.path[:0]=[str(PORT.parent.parent/'2026-12-08/gen/work/toolchain'),str(PORT/'groups/select-light'),str(PORT/'space/power')]
from verify_ui import Capture, UI, BASE, rect
from build_cap import SITES, literal, target

def run(m,d,lang,evidence=HERE/'evidence'):
    groups=json.loads((PORT/'groups/ui/candidate/manifest.json').read_text())[m]
    abi=int(json.loads((PORT/f'space/power/candidate-cap/{m}/overlay.json').read_text())['start'],0)
    s=UI(m,d,groups,language=lang)
    capture=Capture(s,d)
    out=evidence/m;out.mkdir(parents=True,exist_ok=True)
    def page():return s.u.mem_read(s.ui+7,1)[0]
    def choice():return s.call(abi),s.u.mem_read(0x2000005a,1)[0]
    def draw(off):
        root=s.rd(s.ui+off)
        s.call(0x36104+{'C':0x7d4,'F':0x8b0,'S':0x920,'N':0,'O':-0x24c}[m],root)
        return root
    def drawer():
        draw(0x64);s.click(s.get(s.drawer(),9));s.settle();return controls()
    def controls():
        assert page()==6
        panel=s.get(draw(0x70),-1);buttons=s.children(panel)
        names=[s.caption(s.get(b,0)) for b in buttons]
        assert names==['1/128','1/256','1/512','1/1024','0.1','0.3','<'],(m,names)
        for b in buttons:
            x,y,X,Y=rect(s,b);assert 0<=x<X<=479 and 0<=y<Y<=359,(m,rect(s,b))
        return buttons
    b=drawer()
    s.click(b[4]);s.click(b[2]);assert choice()==(90,0),choice()
    s.click(b[5]);assert choice()==(90,1),choice()
    frame=capture.take('512-third-'+('en' if lang else 'zh'),out)
    # Sample each tile away from its text and rounded border in the native LCD frame.
    raw=capture.frames[-1]
    fills=[]
    for button in b[:6]:
        x,y,_,_=rect(s,button)
        fills.append(struct.unpack_from('<H',raw,2*(480*(y+16)+x+24))[0])
    assert fills==[0x2124,0x2124,0x39a4,0x2124,0x2124,0x39a4],fills
    frame['tile_fills_rgb565']=[hex(color) for color in fills]
    s.click(b[1]);assert choice()==(80,1),choice()
    s.feed('wheel',diff=1);assert choice()==(90,1),choice()
    s.feed('wheel',diff=8);assert choice()==(100,1),choice()
    s.feed('wheel',diff=-8);assert choice()==(70,1),choice()
    s.feed('wheel',diff=2);assert choice()==(90,1),choice()
    s.feed('wheel',1);s.feed('wheel',1);assert page()==6
    s.feed('wheel',0);s.settle();assert page()==5,(m,page())
    b=drawer();assert choice()==(90,1)
    s.click(b[6]);s.settle();assert page()==5,(m,page())
    # Native menu row is resolved by its OEM caption, separately from the shortcut.
    s.callfn('navigate',3,5);s.settle()
    def enter_menu():
        assert page()==3
        scroll=s.rd(s.ui+0xd8)
        draw(0xd8)
        for i in range(len(s.rows)):
            title=s.rd(s.ram['handles']+4*(31+i))
            if s.caption(title)==('Power Type' if lang else '功率显示'):
                s.click(s.get(scroll,i));s.settle();return controls()
        raise AssertionError('Power Type missing')
    def set_role(role):
        # Execute the existing role-switch hook to refresh the live stride.
        site=SITES[m][3]+0x22
        s.call(site,role,stop=site+4)
    def leave_menu(b):
        s.click(b[6]);s.settle();assert page()==3
    set_role(2);b=enter_menu();s.click(b[1]);s.click(b[4]);assert choice()==(80,0)
    leave_menu(b);set_role(4);b=enter_menu();assert choice()==(80,0)
    s.click(b[5]);assert choice()==(80,1);s.click(b[0]);assert choice()==(70,1)
    leave_menu(b);set_role(2);b=enter_menu();assert choice()==(70,1)
    s.click(b[4]);assert choice()==(70,0)
    leave_menu(b);set_role(3);b=enter_menu();assert choice()==(90,1)
    # Pack the actual GUI-edited values with the record writer's native packer.
    writer=SITES[m][-2];work=literal(d,writer+6);s.call(target(d,writer+8),work)
    record=bytes(s.u.mem_read(work,80));field=0x4f if m=='S' else 0x4e
    assert record[0x44]==0x88 and record[field]==0xaa,(m,record.hex())
    for x in range(354,233,-15):s.feed('touch',1,x,128)
    s.feed('touch',0,234,128);s.settle();assert page()==3 and choice()==(90,1)
    return dict(model=m,language=lang,sha256=hashlib.sha256(d).hexdigest(),frame=frame,
                drawer_back=5,menu_back=3,wheel_caps=[90,100,70,90],
                common=[70,0],sender=[90,1],record_cap=record[0x44],record_stride=record[field])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--models',default='FCNOS')
    p.add_argument('--directory',type=Path,default=HERE/'candidate')
    p.add_argument('--evidence',type=Path,default=HERE/'evidence')
    args=p.parse_args()
    for m in args.models:
        f,=args.directory.glob(f'V100{m}_*.bin')
        data=f.read_bytes()
        rows=[run(m,data,lang,args.evidence) for lang in (1,0)]
        (args.evidence/m/'results.json').write_text(json.dumps(rows,indent=2)+'\n')
        print(m,'PASS',rows[0]['sha256'],flush=True)
