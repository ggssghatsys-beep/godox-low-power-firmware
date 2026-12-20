"""Exercise the actual LCD during Multi transitions, before any forced redraw."""
from suite_guard import run_suite
from testit import H, W, launch, params, press, toggle_power
from test_drawer import frame

OUT = H / 'output/multi'
OUT.mkdir(exist_ok=True)


def local_controls(r, role):
    from test_drawer import board, paths
    b = board(r, role, 2, path=H / 'output/it' / paths[r])
    # These tests start after reset. Supply the C runtime's whitespace table
    # for strtol on the numeric-only labels used by the native Hz wheels.
    table = bytearray(256)
    for ch in b' \t\n\r\v\f':
        table[ch] = 1
    b.u.mem_write(0x20038000, bytes(table))
    b.u.mem_write(b.read(0x800c7b8, 4) + 4, (0x20038000).to_bytes(4, 'little'))
    a = 0x1000ff34 + role // 2
    b.settle(2)
    for step in (0, 1):
        b.set(0x20000115, step)
        b.tap(36, 122)
        saved = b.read(a)
        assert 20 < saved <= 100
        b.tap(156, 111)
        assert b.read(a) == 255
        img = frame(b)
        # Exclude the Power focus border from the OFF glyph measurement.
        assert img.getpixel((160, 83 if role else 87)) == (255, 255, 255)
        box = img.crop((12, 92, 308, 150)).getbbox()
        assert abs(box[0] + box[2] - 296) <= 2 and box[3] - box[1] == 32, box
        img.save(OUT / f'{r}-{role}-off.png')
        b.tap(160, 111)
        assert b.read(a) == saved
    b.tap(250, 52)
    img = frame(b)
    img.save(OUT / f'{r}-{role}-Hz.png')
    for x in (104, 216):
        b.tap(x, 105)
        assert b.read(a) == saved
    b.tap(284, 20)
    assert not b.get(0x20000b1a)
    b.drag(210, 115, 122, 115)
    assert b.read(a) != 255
    print('PASS local Multi OFF and Hz', r, role)


def quick_stress(r):
    from testit import select, mask, visible
    b = launch(r, 2)
    b.dir = OUT
    select(b, [2, 5, 16])
    assert visible(b) == mask(2, 5, 16)
    for selected in (5, 16, 2):
        before = frame(b).crop((3, 30, 60, 170))
        b.touch(28, 132, 1)
        b.call(b.sym['multi_restore'], raw=True)
        b.touch(28, 95, 1)
        b.touch(28, 95, 2)
        b.settle(3)
        assert b.read(W + 52) == selected
        assert before != frame(b).crop((3, 30, 60, 170))
    b.drag(300, 150, 90, 150)
    assert params(b, 2)[0] == 100 and not b.read(W + 69)
    b.tap(265, 53)
    assert frame(b).getpixel((3, 64)) == (255, 255, 255)
    b.drag(92, 92, 215, 92)
    pixels = memoryview(b.frame).cast('H')
    assert pixels[94 * 320 + 105] == pixels[64 * 320 + 3] == 0xfce1
    frame(b).save(OUT / f'{r}-zoom-drag.png')
    press(b)
    b.settle(2)
    assert pixels[64 * 320 + 3] == 65535
    print('PASS quick selection, wheel, slider and zoom focus', r)


def check_off(r):
    b = launch(r, 2)
    b.dir = OUT
    b.capture(f'{r}-initial')
    original = params(b, 1)
    assert original[0] == 148
    for focus in (1, 2, 3, 0, 1):
        press(b)
        b.settle(2)
        assert b.read(W + 53) == focus and params(b, 1) == original
        pixel = memoryview(b.frame).cast('H')[132 * 320 + 191]
        assert (pixel == 0xfd00) == (focus == 1), (focus, hex(pixel))
    frame(b).save(OUT / f'{r}-off-focus.png')
    for power, direction in ((20, 1), (97, -1)):
        b.u.mem_write(W + 3, bytes([power | 128, 1, 1]))
        b.poll(direction)
        assert params(b, 1) == (power, 1, 1)
        b.poll(direction)
        assert (params(b, 1)[0] - power) * direction > 0
    toggle_power(b)
    saved = params(b, 1)
    assert saved[0] & 128
    for _ in range(3):
        press(b)
    b.poll(1)
    assert b.read(W + 52) != 1 and params(b, 1) == saved
    print('PASS Multi SET OFF', r)


def check(r):
    b = launch(r, 2)
    b.dir = OUT
    home = frame(b)
    home.save(OUT / f'{r}-off.png')
    b.capture(f'{r}-redraw')
    assert home.crop((0,30,320,172)) == frame(b).crop((0,30,320,172))
    box = home.crop((110,75,270,135)).getbbox()
    print('OFF', r, box)
    assert box[3]-box[1] == 32
    toggle_power(b)
    assert params(b,1)[0] == 20
    b.u.mem_write(W+3, bytes([97,100,100]))
    b.u.mem_write(0x1000fd80, bytes([9]))
    b.capture(f'{r}-wide')
    home = frame(b)
    for x,end,h in [(62,215,21),(215,320,19)]:
        a = home.crop((x,30,end,76)).getbbox()
        assert a[3]-a[1] == h and a[0]>0 and a[2]<end-x, a
    toggle_power(b)
    assert params(b,1)[0] == 225
    toggle_power(b)
    assert params(b,1)[0] == 97
    home = frame(b)
    saved = params(b,1)

    def pull(ys):
        frames = []
        for y in ys:
            b.touch(150,y,1)
            b.settle(1)
            grid = b.get(0x20000c88,4)
            bottom = b.read(grid+26,2)+1
            if 0 < bottom < 172:
                img = frame(b)
                bottom_crop = (0,max(30,bottom),310,172)
                assert img.crop(bottom_crop) == home.crop(bottom_crop), (r,y,bottom)
                frames.append((bottom,img))
        b.touch(150,ys[-1],2)
        b.settle(6)
        return frames
    pull([3,17,36,14,3])
    assert not b.get(0x20000db4)
    slides = pull([3,18,35,50,80,110,155])
    assert b.get(0x20000db4) and slides
    menu = frame(b)
    for bottom,img in slides:
        assert img.crop((10,0,310,bottom)) == menu.crop((10,172-bottom,310,172)), bottom
    slides[-2][1].save(OUT / f'{r}-slide.png')
    for _ in range(2):
        b.drag(154,155,154,5)
        if not b.get(0x20000db4):
            break
    assert not b.get(0x20000db4)
    home.save(OUT / f'{r}-before.png')
    frame(b).save(OUT / f'{r}-return.png')
    # A closed drawer returns focus to the group. The only changes are the
    # badge background and the bar highlight. SET restores the original frame.
    assert b.read(W+53) == 0 and params(b,1) == saved
    assert frame(b).crop((62,30,320,145)) == home.crop((62,30,320,145))
    press(b)
    assert frame(b).crop((0,30,320,172)) == home.crop((0,30,320,172))
    for thirds in (0,1):
        b.set(0x20000115,thirds)
        def drag(x,dx,delay):
            b.u.mem_write(W+3,bytes([60,1,1]))
            b.touch(x,150,1)
            b.call(0x8053410,delay)
            b.touch(x+dx,150,1)
            v=params(b,1)[0]
            b.touch(x+dx,150,2)
            assert params(b,1)[0] == v and v<128
            return v
        assert drag(150,8,100) == (57 if thirds else 59)
        slow=drag(115,32,100)
        assert slow == drag(205,32,100)
        fast=drag(115,32,0)
        assert 20 <= fast < slow < 60
        print('slow/fast',r,thirds,slow,fast)
        b.touch(135,150,1)
        b.touch(302,150,1)
        assert params(b,1)[0]==20
        b.call(0x8053410,100)
        b.touch(294,150,1)
        assert params(b,1)[0]==(23 if thirds else 21)
        b.touch(294,150,2)
    print('PASS Multi transitions and power',r)


def main():
    for model in (0,1):
        for role in (0, 2):
            local_controls(model, role)
        quick_stress(model)
        check_off(model)
        check(model)


if __name__ == "__main__":
    run_suite(__file__, main)
