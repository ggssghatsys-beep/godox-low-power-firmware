"""Capture the firmware LCD and exercise protocol selection and Back on a cold board."""
from hashlib import sha256
from pathlib import Path
import struct
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / 'it32-remember'))
import storage_fixture as sf
sys.path.insert(0, str(ROOT / 'it32-ui-work/drawer-icons'))
import replay

IMAGE = HERE / 'candidate/iT32_V1.18.bin'
CARD, PAGE, MODE = 0x1000fa40, 0x1000fa44, 0x1000fa4c


def ticks(board, count):
    for _ in range(count):
        replay.fg.advance(board, 1)


def tap(drawer, x, y):
    for down in (True, True, True, False, False):
        drawer.sample(x, y, down)
        ticks(drawer.b, 1)
    ticks(drawer.b, 4)


def boot(sector, language):
    def board(image, mount):
        return sf.Device(image, sector, mount, pool_end=0x1000fa40)
    with patch.object(replay.fg, 'Board', board):
        drawer = replay.Drawer(IMAGE)
    b = drawer.b
    for i in range(13):
        b.put(0x200000d0 + i, i)
    b.put(0x2000152c + b.get(0x200000d8), language)
    b.put(0x20000a23, 1)
    b.call(0x080478e0, b.get(0x20001888, 4), 4, b.get(0x2000104c, 4))
    ticks(b, 25)
    assert b.get(0x20000be3) == 3
    card = b.get(CARD, 4)
    def bounds():
        return struct.unpack('<4h', b.u.mem_read(card + 20, 8))
    b.call(0x0804f808, b.get(0x20000cd4, 4), bounds()[0] - 128, 0)
    ticks(b, 8)
    x, y, right, bottom = bounds()
    assert 0 <= x < right < 320 and 0 <= y < bottom < 172, bounds()
    replay.png(HERE / ('candidate/entry-en.png' if language else 'candidate/entry-zh.png'), drawer.fb)
    tap(drawer, (x + right) // 2, (y + bottom) // 2)
    ticks(b, 12)
    assert b.get(PAGE, 4)
    return drawer


def run():
    replay.fg.PINS[IMAGE] = sha256(IMAGE.read_bytes()).hexdigest()
    sector = sf.ERASED
    states = ((1,0),(1,1),(0,1),(0,0),(1,0))
    for idx,(old,new) in enumerate(zip(states,states[1:])):
        language=idx%2
        drawer=boot(sector,language)
        b=drawer.b
        def state(): return (b.get(MODE),b.get(MODE+10))
        assert state()==old and not b.ops,(state(),old)
        col=int(old[1]!=new[1]); row=new[col]
        x,y=82+154*col,86+51*row
        tap(drawer,x,y)
        assert state()==new and not b.get(MODE+4) and b.ops
        ops=b.ops[:]
        tap(drawer,x,y)
        replay.png(HERE/('candidate/protocol-en.png' if language else 'candidate/protocol-zh.png'),drawer.fb)
        for x,down in ((29,True),(29,True),(100,True),(100,False)):
            drawer.sample(x,20,down); ticks(b,1)
        assert b.get(PAGE,4)
        tap(drawer,29,20)
        assert not b.get(PAGE,4) and b.get(0x20000be3)==3
        assert state()==new and b.ops==ops
        sector=b.sector()
        print('PASS cold boot, tap, repeat without write, drag, Back:',old,'->',new,flush=True)
    final=boot(sector,0)
    assert (final.b.get(MODE),final.b.get(MODE+10))==states[-1]
    replay.png(HERE/'candidate/protocol-zh.png',final.fb)

if __name__=='__main__':run()
