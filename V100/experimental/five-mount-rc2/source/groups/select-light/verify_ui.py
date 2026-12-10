#!/usr/bin/env python3
"""Replay V100 select-light gestures on a binary and capture native LCD flushes."""
import argparse
import binascii
from hashlib import sha256
import json
from pathlib import Path
import runpy
import struct
import sys
import zlib

HERE = Path(__file__).resolve().parent
PORT = HERE.parents[1]
sys.path[:0] = [str(PORT.parent.parent / '2026-12-08/gen/work/toolchain'), str(HERE.parent / 'ui')]
from test_ui import UI, BASE, path
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_R0, UC_ARM_REG_PC, UC_ARM_REG_R1, UC_ARM_REG_R2

WIDTH, HEIGHT = 480, 360
LCD = (0, 0, WIDTH - 1, HEIGHT - 1)


def require(condition, detail):
    if not condition:
        raise AssertionError(detail)


def png(rgb565):
    def chunk(tag, data):
        crc = binascii.crc32(tag + data) & 0xffffffff
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', crc)
    rgb = bytearray()
    for i, (v,) in enumerate(struct.iter_unpack('<H', rgb565)):
        if i % WIDTH == 0:
            rgb.append(0)
        rgb.extend(((v >> 11) * 255 // 31, ((v >> 5) & 63) * 255 // 63, (v & 31) * 255 // 31))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>2I5B', WIDTH, HEIGHT, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(rgb, 9)) + chunk(b'IEND', b''))


class Capture:
    def __init__(self, ui, image):
        self.ui = ui
        self.frames = []
        # Adjacent lv_disp_flush_ready and lv_disp_get_default in the reference ROM.
        signature = path('F').read_bytes()[0x29646:0x2965a]
        require(image.count(signature) == 1, 'cannot identify native display routines')
        ready = image.index(signature)
        display = ui.call(ready + 14)
        driver = ui.rd(display)
        self.timer = ui.rd(display + 4)
        self.refresh = (ui.rd(self.timer + 8) & ~1) - BASE
        flush_addr = ui.rd(driver + 0x14) & ~1
        self.addresses = dict(driver=hex(driver), refresh=hex(BASE + self.refresh), flush=hex(flush_addr))

        def flush(u, *_):
            rect = struct.unpack('<4h', u.mem_read(u.reg_read(UC_ARM_REG_R1), 8))
            require(rect == LCD, ('partial LCD flush', rect))
            pixels = u.reg_read(UC_ARM_REG_R2)
            self.frames.append(bytes(u.mem_read(pixels, WIDTH * HEIGHT * 2)))
            u.reg_write(UC_ARM_REG_PC, (BASE + ready) | 1)
        ui.u.hook_add(UC_HOOK_CODE, flush, begin=flush_addr, end=flush_addr)

    def take(self, name, out):
        self.frames.clear()
        self.ui.call(self.refresh, self.timer)
        require(self.frames, f'no native flush for {name}')
        frame = self.frames[-1]
        data = png(frame)
        (out / (name + '.png')).write_bytes(data)
        return dict(file=name + '.png', flushes=len(self.frames), area=LCD, rgb565_sha256=sha256(frame).hexdigest(),
                    png_sha256=sha256(data).hexdigest())


def rect(ui, obj):
    return struct.unpack('<4h', ui.u.mem_read(obj + 0x14, 8))


def contains(outer, inner):
    x, y, X, Y = inner
    return outer[0] <= x <= X <= outer[2] and outer[1] <= y <= Y <= outer[3]


def swipe(ui, points):
    for x, y in points:
        ui.feed('touch', 1, x, y)
    ui.feed('touch', 0, x, y)
    ui.settle()
    ui.layout_now()


def captions(ui, obj, label_class):
    if ui.rd(obj + 28) & 1:
        return []
    if ui.rd(obj) == label_class:
        return [(obj, ui.caption(obj))]
    return [item for child in ui.children(obj) for item in captions(ui, child, label_class)]


def drawer_entries(ui, label_class):
    return [(tile, [text for _, text in captions(ui, tile, label_class)]) for tile in ui.children(ui.drawer())
            if not ui.rd(tile + 28) & 1]


def peripheral_fixture(ui):
    # Only model the transmit endpoints and busy-wait delay. The candidate runs
    # its actual page callbacks, group suppression/restoration and A9 writer.
    work = PORT.parent.parent / '2026-12-08/gen/work'
    sys.path.insert(0, str(work / 'model-light-rf'))
    from probe_v100 import MODELS
    _, _, _, _, _, cs, write, _, gpio, _, _ = MODELS[ui.m]
    delay = BASE + runpy.run_path(str(PORT / 'radio/build.py'))['SITES'][ui.m][3]
    stream = bytearray()
    ui.u.mem_map(0x40000000, 0x30000)
    def endpoint(u, pc, *_):
        if pc == write:
            stream.append(u.reg_read(UC_ARM_REG_R0) & 255)
        u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))
    for pc in (cs, write, gpio, delay):
        ui.u.hook_add(UC_HOOK_CODE, endpoint, begin=pc, end=pc)
    # Use distinct enabled manual A/C groups so UI toggles have an observable
    # effect on each live native mode byte and on the corresponding FIFO power.
    ram = json.loads((PORT / 'link/page/native.json').read_text())[ui.m]['ram']
    for idx, power in ((0, 42), (2, 48)):
        ui.u.mem_write(ram['mode'] + idx, b'\x01')
        ui.u.mem_write(ram['power'] + idx, bytes([power]))
    return stream, ram['mode']


def disjoint(a, b):
    return a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1]


def layout_snapshot(ui, root, label_class):
    bounds = rect(ui, root)
    require(bounds == LCD, ('modal bounds', bounds))
    items = []
    for obj in ui.children(root):
        if ui.rd(obj + 28) & 1:
            continue
        box = rect(ui, obj)
        require(contains(bounds, box), ('object clipped', box))
        names = []
        for label, name in captions(ui, obj, label_class):
            child_box = rect(ui, label)
            require(contains(box, child_box), ('label clipped', name, box, child_box))
            names.append(dict(text=name, box=child_box))
        for other in items:
            require(disjoint(box, other['box']), ('visible items overlap', names, other))
        items.append(dict(box=box, labels=names))
    return items


def run(model, filename, language, out, baseline):
    image = filename.read_bytes()
    out.mkdir(parents=True, exist_ok=True)
    report = dict(image=str(filename.resolve()), model=model, language=language, sha256=sha256(image).hexdigest(),
                  scope='baseline' if baseline else 'candidate', steps=[])
    try:
        record = json.loads((HERE.parent / 'ui/candidate/manifest.json').read_text())[model]
        ui = UI(model, image, record, language=int(language == 'en'))
        if not baseline:
            stream, mode = peripheral_fixture(ui)
        ui.call(ui.transition, 1, 0)
        ui.settle()
        capture = Capture(ui, image)
        report['lcd'] = capture.addresses
        def take(name, **detail):
            report['steps'].append(dict(**capture.take(name, out), **detail))
        def page_id():
            return ui.u.mem_read(ui.ui + 7, 1)[0]
        require(page_id() == 1, 'Gr setup')
        take('01-gr')
        swipe(ui, [(x, 40) for x in range(10, 221, 30)])
        require(page_id() == 5, 'left-edge swipe failed to enter mode menu')
        label_class = ui.rd(ui.get(ui.get(ui.drawer(), 0), 0))
        entries = drawer_entries(ui, label_class)
        take('02-menu', captions=[labels for _, labels in entries])
        if not baseline:
            test_page(ui, label_class, stream, mode, take)
        report['status'] = 'PASS'
    except Exception as exc:
        report.update(status='FAIL', error=repr(exc))
        raise
    finally:
        (out / 'result.json').write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n')


def test_page(ui, label_class, stream, mode, take):
    entries = drawer_entries(ui, label_class)
    candidates = [tile for tile, names in entries if any(n.lower() in ('选灯', 'select light') for n in names)]
    require(len(candidates) == 1, ('expected one select-light menu tile', entries))
    target = candidates[0]
    for _ in range(4):
        if contains(LCD, rect(ui, target)):
            break
        swipe(ui, [(235, y) for y in range(318, 44, -15)])
    require(contains(LCD, rect(ui, target)), ('menu tile unreachable', rect(ui, target)))
    if not contains(LCD, rect(ui, ui.get(target, 0))):
        raise AssertionError('menu entry caption clipped')
    for own_label, _ in captions(ui, target, label_class):
        require(contains(rect(ui, target), rect(ui, own_label)), 'menu caption spills outside tile')
    grid = ui.drawer()
    root_before = ui.screen()
    # The menu capture above may already include the entire entry. Capture only
    # after actual input, so every PNG comes from a fresh native LCD flush.
    if rect(ui, target)[1] > 170:
        swipe(ui, [(235, y) for y in range(318, 44, -15)])
    require(contains(LCD, rect(ui, target)), ('scrolled tile out of bounds', rect(ui, target)))
    take('03-menu-entry', button=rect(ui, target), labels=captions(ui, target, label_class))
    ui.click(target)
    ui.settle()
    ui.layout_now()
    root = ui.children(ui.screen())[-1]
    require(root != grid, 'menu tile did not open a modal page')
    encoder = ui.rd(ui.ram['group'] - 8)
    def focused():
        return ui.call(ui.focused, ui.rd(encoder + 0x54))
    def states():
        return [ui.u.mem_read(mode + i, 1)[0] for i in (0, 2)]
    layout = layout_snapshot(ui, root, label_class)
    objs = {}
    for obj in ui.children(root):
        names = [name.strip(' +-✓●○') for _, name in captions(ui, obj, label_class)]
        if len(names) == 1 and (names[0] in list('ABCDEF0123456789') or names[0] in ('返回', 'Back', 'Return')):
            require(names[0] not in objs, ('duplicate page key', names))
            objs[names[0]] = obj
    require(set('ABCDEF0123456789').issubset(objs), ('missing group controls', layout))
    back, = [v for k, v in objs.items() if k in ('返回', 'Back', 'Return')]
    take('04-page', layout=layout, modes_AC=states())
    def click_group(key, name, use_wheel=False):
        before = states()
        index = 0 if key == 'A' else 1
        expected = list(before)
        require(expected[index] in (1, 2), ('unexpected fixture mode', before))
        expected[index] = 3 - expected[index]  # manual <-> muted
        stream.clear()
        if use_wheel:
            ui.feed('wheel', 1)
            ui.feed('wheel', 0)
        else:
            ui.click(objs[key])
        ui.settle()
        ui.layout_now()
        after = states()
        require(after == expected, (key, before, expected, after))
        require(len(stream) > 0 and len(stream) % 7 == 0, ('missing SPI frames', stream.hex()))
        wire = 10 + 2 * index
        power = (42, 48)[index] if expected[index] == 1 else 255
        frames = [bytes(stream[i:i+7]) for i in range(0, len(stream), 7)]
        require(bytes([127, 169, wire, 188, power, 53, 59]) in frames, ('group power frame', wire, power, frames))
        take(name, modes_AC=after, wire=[f.hex() for f in frames], input='SET' if use_wheel else 'touch', key=key)
    click_group('A', '05-touch-A')
    click_group('C', '06-touch-C')
    def seek(target):
        visited=[]
        for _ in range(32):
            current=focused()
            visited.append(next((k for k, o in objs.items() if o == current), hex(current)))
            if target == current:
                return visited
            ui.feed('wheel', diff=1)
            ui.settle()
        raise AssertionError(('unreachable by wheel', visited))
    before = states()
    route = seek(objs['A'])
    require(len(route) > 1 and states() == before, ('wheel must move focus only', route, states(), before))
    take('07-wheel-focus', route=route, modes_AC=states())
    click_group('A', '08-wheel-set-A', use_wheel=True)
    route = seek(back)
    ui.feed('wheel', 1)
    ui.feed('wheel', 0)
    ui.settle()
    ui.layout_now()
    require(ui.screen() == root_before and ui.children(ui.screen())[-1] == grid, 'Back did not restore menu')
    require(ui.rd(encoder + 0x54) == ui.group and focused() == target, 'Back did not restore menu focus')
    require(states() == [1, 1], ('mode restore', states()))
    take('09-back', route=route, restored_menu_focus=True, modes_AC=states())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--directory', type=Path, default=HERE / 'candidate')
    p.add_argument('--models', default='CFSNO')
    p.add_argument('--languages', nargs='+', choices=['zh', 'en'], default=['zh', 'en'])
    p.add_argument('--output', type=Path, default=HERE / 'evidence')
    p.add_argument('--baseline', action='store_true', help='only exercise Gr and the OEM menu gesture')
    args = p.parse_args()
    if not __debug__:
        p.error('requires enabled ROM fixture assertions')
    failures = []
    for m in args.models:
        for lang in args.languages:
            name = path(m).name
            try:
                run(m, args.directory / name, lang, args.output / ('baseline' if args.baseline else 'candidate') / m / lang, args.baseline)
                print(f'PASS {m}/{lang}', flush=True)
            except Exception as e:
                import traceback
                traceback.print_exc()
                failures.append(f'{m}/{lang} {e!r}')
    if failures:
        sys.exit('\n'.join(failures))


if __name__ == '__main__':
    main()
