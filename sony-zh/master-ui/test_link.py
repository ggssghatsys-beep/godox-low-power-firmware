"""Replay physical SET, dial and touch on the two Multi master images."""
from suite_guard import run_suite
from testit import launch, toggle_power, drawer, press, W, H, select
from test_drawer import frame

OUT = H / 'output/link'
OUT.mkdir(exist_ok=True)
E = 0x1000F550


def run(r):
    b = launch(r,0)
    b.capture('GrBadge')
    for y in (49,120):
        assert frame(b).crop((12,y,42,y+33)).histogram()[255]>40
    b = launch(r, 2)
    toggle_power(b)
    drawer(b, 0)
    b.poll(1)
    b.settle(3)
    img = frame(b)
    img.save(OUT / f'{r}-menu.png')
    assert img.getpixel((175, 105)) == img.getpixel((20, 105)) == (24, 24, 24)
    assert img.getpixel((220, 91)) == (255, 255, 255)
    colors = img.crop((200, 102, 273, 150)).getcolors(4096)
    assert any(rgb == (255, 255, 255) and count > 100 for count, rgb in colors)

    def step(event, pane, nav=0, cursor=None, field=1):
        if event == 'set':
            press(b)
        elif isinstance(event, tuple):
            b.tap(*event)
        else:
            b.poll(event)
        b.settle(2)
        state = (b.read(E+76), b.read(W+75), b.read(W+73))
        assert state == (pane, nav, field), (event, state, pane, nav, field)
        if cursor is not None:
            assert b.read(E+78) == cursor, (event, b.read(E+78), cursor)

    step('set', 0, cursor=1)
    from unicorn import UC_HOOK_CODE
    from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_LR
    # Stop at the actual Multi call target in each pinned image.
    local=[]
    def observe(cpu,pc,*_):
        local.append(pc)
        cpu.reg_write(UC_ARM_REG_PC,cpu.reg_read(UC_ARM_REG_LR))
    driver=0x8020f84 if r else 0x8020ef4
    b.u.hook_add(UC_HOOK_CODE,observe,begin=driver,end=driver)
    def check_lights(mask):
        local.clear()
        b.call(0x80181f4)
        assert local==([driver] if mask&1 else []),(mask,local)
        b.frames.clear()
        b.call(b.sym['multi_rf'],1,raw=True)
        power={i:v for _,i,k,v in b.frames if k==189}
        assert len(power)==16 and all(v==255 for i,v in power.items() if i!=10)
        assert (power[10]!=255)==bool(mask&2) and b.read(0x200009fa)==mask
    step((25,23),0,cursor=0)
    check_lights(1)
    step((110,150),1)
    step((60,150),1)
    assert b.read(W)>20 and b.read(W+3)==20
    step((35,16),1)
    assert b.read(W)==20
    step((154,18),0)
    step('set',0)
    step(-1,0,cursor=1)
    step('set', 0)
    check_lights(2)
    assert b.read(W+76, 4) == 2
    step(-1, 0, cursor=17)
    step(-1, 0, cursor=18)
    frame(b).save(OUT / f'{r}-pick.png')
    step(-1, 0, cursor=19)
    step((269, 150), 0, cursor=19)
    assert b.read(W+76,4)==3
    step('set',0,cursor=19)
    assert not b.read(W+76, 4)
    step((78,24), 0, cursor=1)
    step((80,150), 1)
    assert b.read(E+77) == 1
    step(-1, 1)
    if not b.read(E+72):
        step(1, 1)
    assert b.read(E+72)
    step('set', 1, 1)
    frame(b).save(OUT / f'{r}-value.png')
    step(-1, 1, 2)
    step('set', 1)
    assert not b.read(E+72)
    step('set', 1, 1)
    step(-1, 1, 4)
    step('set', 1)
    assert not b.read(E+77)
    for field in (2,3,4,1):
        prev = (field-2)%4+1
        step('set', 1, 1, field=prev)
        step('set', 2, field=prev)
        step(-1, 2, field=field)
        step('set', 1, field=field)
        step(-1, 1, field=field)
    assert any(b.u.mem_read(E+68,4))
    step('set', 1, 1)
    step(-1, 1, 2)
    step(-1, 1, 3)
    step('set', 1)
    assert not any(b.u.mem_read(E+68,8))
    step('set', 1, 1)
    step(1, 1, 7)
    step(1, 1, 6)
    step(1, 1, 5)
    step('set', 1)
    assert b.read(E+77)
    step('set', 1, 1)
    step(1, 1, 7)
    step(1, 1, 6)
    step('set', 0, cursor=1)
    step(-1, 0, cursor=17)
    step('set', 0, field=0)
    check_lights(3)
    frame(b).save(OUT / f'{r}-return.png')
    assert not b.get(0x20000db4)
    b = launch(r, 2)
    select(b, [])
    drawer(b, 0)
    b.poll(1)
    b.settle(3)
    step('set', 0, cursor=18)
    step('set', 1)
    step(-1, 1)
    assert not any(b.u.mem_read(E+68,8))
    step('set', 1, 1)
    step(-1, 1, 4)
    step((166,20), 0, cursor=18)
    step(-1, 0, cursor=17)
    step('set', 0, field=0)
    print('PASS Multi link',r)


def main():
    for model in (0,1):
        run(model)


if __name__ == "__main__":
    run_suite(__file__, main)
