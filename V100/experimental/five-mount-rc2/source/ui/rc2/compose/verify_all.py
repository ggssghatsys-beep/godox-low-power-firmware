"""Exercise the integrated mount image with native LVGL touch, wheel and LCD flush."""
import json
from pathlib import Path
import hashlib
import sys
HERE = Path(__file__).resolve().parent
RC2 = HERE.parent
PORT = HERE.parents[2]
OUT = HERE/'candidate'
sys.path[:0] = [str(PORT/'groups/select-light'), str(RC2/'step')]
from verify_ui import UI, Capture, swipe, peripheral_fixture
import subprocess


def verify(model):
    assert __debug__
    record = json.loads((OUT/f'{model}.json').read_text())
    image = (OUT/record['file']).read_bytes()
    assert record['sha256'] == hashlib.sha256(image).hexdigest()
    groups = json.loads((PORT/'groups/ui/candidate/manifest.json').read_text())[model]
    ui = UI(model, image, groups)
    cap = Capture(ui, image)
    out = HERE/'evidence'/model
    out.mkdir(exist_ok=True, parents=True)
    frames = {}
    def shot(name):
        frames[name] = cap.take(name, out)
    def slide(x,y,dx):
        swipe(ui, [(x+dx*i//8, y) for i in range(9)])
    def page():
        return ui.u.mem_read(ui.ui+7,1)[0]
    def tile(i):
        return ui.get(ui.drawer(),i)
    def panel():
        return ui.get(ui.screen(),-1)
    def label(i):
        return ui.caption(ui.get(ui.get(panel(),i),0))
    def rows():
        assert len(ui.children(panel())) == 19
        return [(ui.caption(ui.get(panel(),1+6*i)), ui.caption(ui.get(panel(),4+6*i))) for i in range(3)]
    stream, modes = peripheral_fixture(ui)
    roles = []
    for role, index in [(3,1), (4,2), (0,0), (3,1)]:
        ui.layout_now()
        assert ui.u.mem_read(ui.fn['role'],1)[0] == role
        assert len(ui.children(ui.drawer())) == 12
        visible = [i for i in range(12) if not ui.rd(tile(i)+28)&1]
        disabled = [i for i in visible if ui.rd(tile(i)+32)&128]
        assert visible == [index,3,4,5,6,8,9,10,11], visible
        assert disabled == {3:[],4:[5,6,8,10,11],0:[4,5,6,8,10,11]}[role], disabled
        if disabled:
            ui.click(tile(11)); ui.settle(); ui.layout_now()
            assert page()==5 and not ui.rd(ui.drawer()+28)&1 and panel()!=tile(11)
        roles.append(dict(role=role,visible=visible,disabled=disabled))
        shot('drawer-'+str(role))
        if len(roles)<4:
            ui.click(tile(index)); ui.settle()
    # Exercise the picker compiled for this mount through its native touch entry.
    ui.click(tile(10)); ui.settle(); ui.layout_now()
    picker = panel()
    assert len(ui.children(picker)) == 20
    names = [ui.caption(ui.get(ui.get(picker,i),0)) for i in range(1,20)]
    assert names == list('MABCDEF0123456789') + ['All','\ue692'], names
    start_bytes = len(stream)
    def ac_modes():
        return [ui.u.mem_read(modes+i,1)[0] for i in (0,2)]
    def picker_press(name):
        ui.click(ui.get(picker, names.index(name)+1)); ui.settle()
    initial = ac_modes()
    picker_press('M'); assert ac_modes()==initial and len(stream)==start_bytes
    picker_press('A'); assert ac_modes()==[2,1] and len(stream)>start_bytes
    picker_press('All'); assert ac_modes()==[1,1]
    picker_press('All'); assert ac_modes()==[2,2]
    picker_press('C'); assert ac_modes()==[2,1]; shot('picker-C')
    picker_press('\ue692'); assert ac_modes()==[1,1] and panel()==ui.drawer()
    ui.open(); ui.layout_now(); ui.click(ui.keys()[1]); ui.assert_title('P8')
    slide(310,318,-96); assert page()==1
    slide(456,54,-90); assert rows()==[('M','--'),('A','AUTO'),('B','AUTO')]
    ui.feed('touch',1,416,195); ui.feed('touch',0,416,195); ui.layout_now()
    assert rows()[1:]==[('A','24mm'),('B','AUTO')]; shot('edge-zoom-24mm')
    slide(32,185,120); assert page()==1
    slide(110,150,100); assert page()==5; ui.assert_title('P8'); shot('preset-restored')
    slide(310,318,-96); assert page()==1
    slide(10,40,210); assert page()==5
    ui.click(tile(11)); ui.layout_now(); ui.click(ui.get(panel(),1)); assert label(1)=='*B'
    ui.click(ui.get(panel(),-1)); ui.layout_now()
    ui.click(ui.get(panel(),1)); ui.click(ui.get(panel(),3)); assert label(1)=='*All +0.10'
    slide(350,321,-100); assert page()==1
    slide(479,335,-90); assert rows()[1]==('A','24mm')
    slide(32,185,120); assert page()==1
    slide(110,150,100); assert page()==5 and label(1)=='*All +0.10'; shot('sync-restored')
    ui.click(ui.get(panel(),6)); ui.layout_now(); assert label(1)=='*B'
    slide(350,321,-100)
    if page()==5:
        ui.click(ui.get(panel(),-1)); ui.layout_now(); ui.click(ui.get(panel(),7)); ui.settle(); ui.layout_now()
    assert page()==1
    slide(110,150,100); assert rows()[1:]==[('A','24mm'),('B','AUTO')]
    # RF and power harnesses import different modules named 'probe'. Keep both pristine.
    subprocess.run([sys.executable, '-B', RC2/'step/test_rom.py', '--models', model,
                    '--directory', OUT, '--evidence', HERE/'evidence/step'], check=True)
    step_results = json.loads((HERE/'evidence/step'/model/'results.json').read_text())
    assert all(r['sha256']==record['sha256'] for r in step_results)
    report = dict(model=model, sha256=hashlib.sha256(image).hexdigest(), roles=roles, frames=frames, step=step_results,
                  passed=['role cycle and disabled Sync','Select groups A/C, All and return',
                          'P8 via edge Zoom and restore','Sync B/All +0.10 via edge Zoom and restore',
                          'Gr body opens Zoom with empty bookmark','en/zh Step touch, wheel, roles and native pack'])
    (out/'results.json').write_text(json.dumps(report,indent=2)+'\n')
    print(model,'PASS',report['sha256'],flush=True)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--models', default='CNOSF')
    for mount in parser.parse_args().models:
        verify(mount)
