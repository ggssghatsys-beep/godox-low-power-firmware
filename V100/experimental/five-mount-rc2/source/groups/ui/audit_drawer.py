"""Read an ordinary image and replay the documented gestures from a parked preset."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

from test_ui import HERE, UI, j


def swipe(ui, points):
    for x, y in points:
        ui.feed('touch', 1, x, y)
    ui.feed('touch', 0, x, y)
    ui.settle()
    ui.layout_now()


def inspect_image(directory, model):
    record = json.loads((HERE / 'candidate/manifest.json').read_text())[model]
    image = (directory / record['file']).read_bytes()
    ui = UI(model, image, record)
    swipe(ui, [(235, y) for y in range(318, 44, -15)])
    tiles = ui.children(ui.drawer())
    visible = [ui.caption(ui.get(tile, 0)) for tile in tiles if not ui.rd(tile + 28) & 1]
    print(model, hashlib.sha256(image).hexdigest(), 'visible mode-page labels', visible)
    preset = next(tile for tile in tiles if ui.caption(ui.get(tile, 0)) in ('Preset', 'P1-P8'))
    ui.click(preset)
    ui.layout_now()
    assert ui.labels()[4] == 'Save'
    ui.click(ui.keys()[1])  # P1 -> P8
    ui.click(ui.keys()[4])  # Save Zoom only
    for k in (1, 3, 4):
        ui.layout_now()
        ui.click(ui.keys()[k])
    assert ui.callfn('fields', 7) == 2
    title = ui.caption(ui.get(ui.children(ui.screen())[-1], 0))
    print('  touch -> saved mask=2; main title', repr(title), 'controls', ui.labels())
    swipe(ui, [(465, y) for y in range(277, 170, -10)])
    screen_id = lambda: ui.u.mem_read(ui.ui + 7, 1)[0]
    assert screen_id() == 1 and ui.u.mem_read(0x1000fe82, 1) == b'\xa7'
    swipe(ui, [(240, y) for y in range(5, 350, 9)])
    print('  top-down: screen', screen_id(), 'preset resume flag', ui.u.mem_read(0x1000fe82, 1).hex())
    # The stock Settings builder's PC-relative widget table is also used by radio/test_quick.py.
    reference = next(directory.glob('V100F_*.bin')).read_bytes()[0x5574:0x5582]
    assert image.count(reference) == 1
    at = image.index(reference) + 0xd8
    assert image[at + 1] >> 3 == 9
    handles, = struct.unpack_from('<I', image, ((at + 4) & ~3) + 4 * image[at])
    settings = []
    for offset in (0x18, 0x34, 0x50, 0x6c, 0x88, 0xa4, 0xc0):
        label = ui.rd(handles + offset)
        if label:
            y = struct.unpack('<4h', ui.u.mem_read(label + 20, 8))[1]
            settings.append((ui.caption(label), y))
    print('  top-down settings (label, y)', settings)

    # Close the top-down functions panel if present, before the stock mode-page gesture.
    if screen_id() == 1:
        swipe(ui, [(240, y) for y in range(349, 4, -9)])
        swipe(ui, [(x, 40) for x in range(10, 221, 30)])
    resumed = screen_id() == 5 and ui.labels()[4] == 'Save'
    print('  after mode gesture: screen', screen_id(), 'resumed', resumed, 'slot', ui.u.mem_read(j.STATE, 1)[0] + 1, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--mounts', default='CFSNO')
    args = parser.parse_args()
    for mount in args.mounts:
        inspect_image(args.directory, mount)
