"""Run the stock touch/wheel drivers, actual LVGL objects and native menu code."""
from pathlib import Path
import argparse,sys,json,struct
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'ttl'))
from test_menu import Screen,BASE,j,path
class UI(Screen):
    def __init__(self,m,image,record,pages=j.BLANK,language=1):
        super().__init__(m,image,pages,language)
        self.fn = record['primitives']
        for field, expected in [('language', self.ram['language']), ('ui_busy', self.ui + 2)]:
            assert self.fn[field] == expected, (m, field, hex(self.fn[field]), hex(expected))
        self.u.mem_write(self.fn['role'],b'\x03\x01\x00\x07')
        self.u.mem_write(self.fn['control'],b'\x00')
        self.callfn('navigate',5,0)
        self.settle()
    def settle(self):
        d=path(self.m).read_bytes();c=path('C').read_bytes()
        tick=d.index(c[0x39c7e:0x39c8a])-2
        anim=d.index(c[0x1b2ce:0x1b2da])-0x2a
        for _ in range(3):self.call(tick,300);self.call(anim,0)
        for off in (0x78,0x74):
            tm=self.rd(self.ui+off);self.call((self.rd(tm+8)&~1)-BASE,tm)
        assert not self.u.mem_read(self.ui+2,1)[0]
    def callfn(self,fn,*args):return self.call((self.fn[fn]&~1)-BASE,*args)
    def screen(self):return self.rd(self.ui+{5:0x64,1:0x68}[self.u.mem_read(self.ui+7,1)[0]])
    def children(self,obj):
        r=[]
        for i in range(64):
            v=self.get(obj,i)
            if not v:break
            r.append(v)
        return r
    def caption(self,o):return bytes(self.u.mem_read(self.rd(o+0x24),32)).split(b'\0')[0].decode()
    def keys(self):return self.children(self.children(self.screen())[-1])[1:8]
    def labels(self):return [self.caption(self.get(k,0)) if not self.rd(k+0x1c)&1 else '' for k in self.keys()]
    def assert_title(self,expected):
        self.layout_now()
        title=self.get(self.children(self.screen())[-1],0)
        actual=self.caption(title)
        assert actual==expected,(self.m,actual,expected)
        # Full localized title stays on the screen to the left of the Back tile.
        left,top,right,bottom=struct.unpack('<4h',self.u.mem_read(title+0x14,8))
        back_left,=struct.unpack('<h',self.u.mem_read(self.keys()[0]+0x14,2))
        assert 0<=left<=right<back_left and 0<=top<=bottom<92,(self.m,expected,right,back_left)
    def click(self,obj):
        rect=struct.unpack('<4h',self.u.mem_read(obj+0x14,8));x=(rect[0]+rect[2])//2;y=(rect[1]+rect[3])//2
        assert 0<=x<480 and 0<=y<360,(hex(obj),rect)
        self.feed('touch',1,x,y);self.feed('touch',0,x,y)
    def drawer(self):
        # Original preset handler stores the drawer tile container in this literal.
        joff=0xb75d8 if self.m=='C' else 0xb761c;off=joff+0x67a
        addr=BASE+((off+4)&~3)+4*self.u.mem_read(BASE+off,1)[0];return self.rd(self.rd(addr))
    def open(self,zoom=False):
        b=self.get(self.drawer(),7 if zoom else 6); self.callfn('focus',b);self.feed('wheel',1);self.feed('wheel',0);return b
    def layout_now(self):self.call(0x358c8+{'C':0x7d4,'F':0x8b0,'S':0x920,'N':0,'O':-0x24c}[self.m],self.screen())

def check(m,image,rec):
    from hashlib import sha256
    for e in rec['edits']:
        start,end=[int(e[k],0) for k in ('offset','end_exclusive')]
        assert image[start:end]==bytes.fromhex(e['after']),(m,e['name'],'wrong layer')
    d=UI(m,image,rec)
    # Read actual OEM and Groups widget captions in both language settings.
    for ui, captions in [(d, ('Wi-Off', 'Preset', 'Zoom', ['+ Power', '+ Zoom', '+ Lamp'])),
                         (UI(m,image,rec,language=0), ('机顶', 'P1-P8', '变焦', ['+ 功率', '+ 变焦', '+ 造型灯']))]:
        tiles = ui.children(ui.drawer())
        assert [ui.caption(ui.get(tiles[k],0)) for k in (0,6,7)] == list(captions[:3])
        ui.open()
        ui.layout_now()
        ui.click(ui.keys()[4])
        assert ui.labels()[1:4] == captions[3], (m, ui.labels())
        if ui is not d:
            ui.click(ui.keys()[4])
            ui.assert_title('P1 功率 变焦 造型灯')
            ui.click(ui.keys()[0])
            continue
        for _ in range(2):
            ui.layout_now()
            ui.click(ui.keys()[0])
    def key(i):
        d.layout_now();obj=d.keys()[i];assert not d.rd(obj+28)&1;d.click(obj)
    def swipe(x,y,x2,y2):
        d.layout_now();d.feed('touch',1,x,y);d.feed('touch',1,x2,y2);d.feed('touch',0,x2,y2)
    def finish_switch():
        d.settle();d.layout_now()
    def getz(g):return d.call(0xb4da4,g)
    def setz(g,v):return d.call(0xb4da0,g,v)
    def field(slot=0):return d.callfn('fields',slot)
    def slot():return d.u.mem_read(j.STATE,1)[0]
    def noflash(before):assert d.pages()==before
    drawer=d.children(d.drawer());assert len(drawer)>=11
    d.open();assert d.labels()==['Back','P-','P+','Go','Save','Del','Clear']
    d.assert_title('P1')
    before=d.pages()
    for i in range(8):key(2);assert slot()==(i+1)%8
    key(1);assert slot()==7;key(2);assert slot()==0;noflash(before)
    setz(0,8);d.callfn('lamp',1,5);pw=j.ADAPTER[m][2];d.u.mem_write(pw,b'\x40');key(4)
    assert d.labels()==['Cancel','+ Power','+ Zoom','+ Lamp','OK','',''];key(1);key(2);key(3)
    assert not d.labels()[4];key(0);noflash(before)
    key(4);key(4);assert field()==7
    d.assert_title('P1 Power Zoom Lamp')
    before=d.pages();key(4);key(1);key(3);key(4);assert d.labels()==['Cancel','','','','OK','','']
    for diff in (1,1,-1,-1):
        d.feed('wheel',0,diff=diff);assert d.callfn('focused',d.group) in (d.keys()[0],d.keys()[4])
    d.u.mem_write(d.ui+2,b'\1');key(4);noflash(before);assert field()==7;d.u.mem_write(d.ui+2,b'\0');key(0);noflash(before);assert field()==7
    d.assert_title('P1 Power Zoom Lamp')
    key(4);key(1);key(3);key(4);key(4);assert field()==2
    d.assert_title('P1 Zoom')
    setz(0,1);d.u.mem_write(pw,b'\x55');d.callfn('lamp',1,3);key(3)
    assert d.labels()==['Cancel','','+ Zoom','','OK','',''];key(4)
    assert getz(0)==8 and d.u.mem_read(pw,1)==b'\x55' and d.call((d.fn['lamp']&~1)-BASE-16,1)==3
    before=d.pages();key(6);key(0);noflash(before);assert getz(0)==8
    key(6);key(4);noflash(before);assert getz(0)==255 and field()==2 and d.call((d.fn['lamp']&~1)-BASE-16,1)==0xffffffff
    d.assert_title('P1 Zoom')
    key(5);key(0);noflash(before);key(5);key(4);assert field()==0
    d.assert_title('P1')
    key(1);key(4);key(1);key(4)
    d.assert_title('P8 Zoom Lamp')
    key(2);d.assert_title('P1');key(1);d.assert_title('P8 Zoom Lamp')
    swipe(464,279,463,201);assert d.u.mem_read(d.ui+7,1)==b'\x01';finish_switch()
    for x in range(10,221,30):d.feed('touch',1,x,40)
    d.feed('touch',0,220,40);finish_switch();assert slot()==7 and d.labels()[4]=='Save'
    d.assert_title('P8 Zoom Lamp');key(0)
    before=d.pages();d.open(True);assert d.labels()[4]=='--';key(1)
    assert d.caption(d.get(d.children(d.screen())[-1],0))=='9';key(2)
    for i in range(16):
        assert d.caption(d.get(d.children(d.screen())[-1],0))=='ABCDEF0123456789'[i];key(2)
    # Native LVGL slider hit test and input samples reach the normal zoom setter.
    swipe(25,298,419,299);assert getz(0)==9 and d.labels()[4]=='200mm'
    key(4);d.feed('wheel',0,diff=-1);assert getz(0)==8 and d.labels()[4]=='135mm'
    key(3);assert getz(0)==0 and d.labels()[4]=='AUTO';key(0);noflash(before)
    d.callfn('navigate',1,0);finish_switch();swipe(466,165,401,165);assert d.labels()[4]=='AUTO'
    swipe(45,321,150,322);assert d.u.mem_read(d.ui+7,1)==b'\x01'
    d.callfn('navigate',5,0);finish_switch();d.u.mem_write(d.fn['role'],b'\x04');before=d.pages();n=len(d.children(d.screen()));d.open();assert len(d.children(d.screen()))==n;noflash(before)
    print(m,sha256(image).hexdigest(),len(drawer),'drawer tiles; EN/CN titles and bounds, native touch/wheel, P8 wrap, subset, overwrite, cancel, Del, Clear, exclusive focus, resume P8, 16 zoom groups, edge/return and role gate PASS',flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--directory',type=Path,default=HERE/'candidate');p.add_argument('--models',default='CFSNO');args=p.parse_args();records=json.loads((HERE/'candidate/manifest.json').read_text());
    for m in args.models:check(m,(args.directory/path(m).name).read_bytes(),records[m])
