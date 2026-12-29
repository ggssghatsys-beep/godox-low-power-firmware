"""Render the bilingual TTL page and rerun the half-shutter verification."""
from argparse import ArgumentParser
from hashlib import md5, sha256
from importlib.util import module_from_spec, spec_from_file_location
from os import environ
from pathlib import Path
from struct import iter_unpack, unpack
from subprocess import run
import sys
from unittest.mock import patch

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = Path(environ.get('IT32_FIXTURE_ROOT', HERE.parent)).resolve()
WAKE = HERE.parent / 'halfshutter-wake'


def load(name, path):
    spec = spec_from_file_location(name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


build = load('godox_build', HERE / 'build.py')
IMAGE = build.IMAGE
CARD, PAGE, MODE = 0x1000FA40, 0x1000FA44, 0x1000FA4C
TOP = (166, 67, 307, 106)
BOTTOM = (166, 118, 307, 157)
CAPTIONS = (
    ('TTL协议', '接收', '仅原厂', '自动跟随', '发射', 'Godox协议', '精准线性协议'),
    ('TTL Protocol', 'Receive', 'Stock only', 'Auto', 'Transmit', 'Godox', 'Direct EV'),
)
TARGETS = ((('Godox协议', TOP), ('精准线性协议', BOTTOM)), (('Godox', TOP),))
REGRESSIONS = ('role-cycle', 'home-step', 'home-step-standby', 'master-relight')
LEGACY = 'home-step-legacy'


def check_package():
    parent, image = build.PARENT.read_bytes(), IMAGE.read_bytes()
    assert image == build.overlay(parent)
    seal = image[build.SEAL:build.SEAL + 16]
    assert seal == md5(image[:build.SEAL]).digest()
    digest = sha256(image).hexdigest()
    assert IMAGE.with_name('SHA256SUMS.txt').read_text() == f'{digest}  {IMAGE.name}\n'
    print(f'PASS candidate SHA-256 {digest}, MD5 {seal.hex()}')
    for start, end in build.changed_ranges(parent, image):
        address = '' if start >= build.APP_SIZE else f' flash [{start + build.BASE:#010x}, {end + build.BASE:#010x})'
        print(f'DIFF file [{start:#07x}, {end:#07x}){address}')
    return digest


def replay_modules():
    sys.path[:0] = [str(ROOT / 'it32-remember'), str(ROOT / 'it32-ui-work/drawer-icons')]
    import storage_fixture as storage
    import replay
    # The active carousel can repaint several times during one UI transition.
    # Reuse the role-cycle fixture's per-tick emulation budget.
    replay.fg.advance = load('role_cycle_fixture', ROOT / 'it32-role-cycle/test_cycle.py').advance
    return storage, replay


def boot_page(storage, replay, language, sector):
    def board(image, mount):
        return storage.Device(image, sector, mount, pool_end=0x1000FA38)

    with patch.object(replay.fg, 'Board', board):
        drawer = replay.Drawer(IMAGE)
    b = drawer.b
    for i in range(13):
        b.put(0x200000D0 + i, i)
    b.put(0x2000152C + b.get(0x200000D8), language)
    b.put(0x20000A23, 1)
    b.call(0x080478E0, b.get(0x20001888, 4), 4, b.get(0x2000104C, 4))
    replay.fg.advance(b, 25)
    assert b.get(0x20000BE3) == 3
    card = b.get(CARD, 4)
    assert card

    def bounds():
        return unpack('<4h', b.u.mem_read(card + 20, 8))

    b.call(0x0804F808, b.get(0x20000CD4, 4), bounds()[0] - 128, 0)
    replay.fg.advance(b, 8)
    x, y, right, bottom = bounds()
    assert 0 <= x < right < 320 and 0 <= y < bottom < 172, bounds()
    tap(replay, drawer, (x + right) // 2, (y + bottom) // 2)
    assert b.get(PAGE, 4)
    return drawer


def tap(replay, drawer, x, y):
    for down in (True, True, True, False, False):
        drawer.sample(x, y, down)
        replay.fg.advance(drawer.b, 1)
    replay.fg.advance(drawer.b, 8)


class GlyphReplay:
    # Native LVGL label entry and the per-codepoint draw callback inside it.
    LABEL, DRAW_GLYPH, NEXT = 0x0804359C, 0x08043934, 0x08043936
    RESOLVE, SCRATCH = 0x080479D8, 0x20022000
    INVALIDATE = 0x0804E398

    def __init__(self, drawer, replay, language):
        from unicorn import UC_HOOK_CODE
        from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_R1, UC_ARM_REG_R3

        self.drawer, self.replay = drawer, replay
        self.b = b = drawer.b
        self.targets = dict(TARGETS[language])
        self.caption_addresses = {}
        image = IMAGE.read_bytes()
        for caption in CAPTIONS[language]:
            data = caption.encode() + b'\0'
            offset = image.index(data, 0x8AB6A, 0x8AC2C)
            self.caption_addresses[build.BASE + offset] = caption

        def label(u, pc, size, data):
            self.caption = self.caption_addresses.get(u.reg_read(UC_ARM_REG_R3))
            if self.caption:
                self.faces[self.caption] = b.get(u.reg_read(UC_ARM_REG_R1), 4)
                self.positions[self.caption] = 0

        def glyph(u, pc, size, data):
            caption = self.caption
            if caption not in self.targets:
                return
            index = self.positions[caption]
            character = chr(u.reg_read(UC_ARM_REG_R3))
            assert index < len(caption) and character == caption[index], (caption, index, character)
            self.positions[caption] += 1
            self.seen.add((caption, index))
            if (caption, index) == self.omit:
                u.reg_write(UC_ARM_REG_PC, self.NEXT | 1)

        self.hooks = [
            b.u.hook_add(UC_HOOK_CODE, fn, begin=address, end=address)
            for address, fn in ((self.LABEL, label), (self.DRAW_GLYPH, glyph))
        ]

    def frame(self, omit=None):
        self.caption, self.omit = None, omit
        self.faces, self.positions, self.seen = {}, {}, set()
        flushes = self.drawer.flushes
        self.b.call(self.INVALIDATE, self.b.get(PAGE, 4))
        self.replay.fg.advance(self.b, 4)
        assert self.drawer.flushes > flushes
        assert self.seen == {(caption, i) for caption in self.targets for i in range(len(caption))}
        return tuple(value for value, in iter_unpack('<H', self.drawer.fb))

    def close(self):
        for hook in self.hooks:
            self.b.u.hook_del(hook)

    def resolve(self, face, caption, index):
        next_char = ord(caption[index + 1]) if index + 1 < len(caption) else 0
        assert self.b.call(self.RESOLVE, face, self.SCRATCH, ord(caption[index]), next_char) == 1
        result = self.b.u.mem_read(self.SCRATCH, 15)
        source, advance, w, h, _, _, flags = unpack('<IHHHhhB', result)
        assert advance > 0 and w > 0 and h > 0 and not flags & 0x10
        return source, w, h


def bbox(points):
    return (min(x for x, y in points), min(y for x, y in points),
            max(x for x, y in points), max(y for x, y in points))


def inspect_glyphs(draw, full, caption, box, face_for):
    previous_right = box[0] - 1
    glyphs, bounds = [], []
    for index, character in enumerate(caption):
        source, width, height = draw.resolve(draw.faces[caption], caption, index)
        assert source == face_for(character), (caption, character, hex(source))
        blank = draw.frame((caption, index))
        points = {(p % 320, p // 320): value for p, value in enumerate(full) if value != blank[p]}
        assert points, (caption, index, 'empty glyph')
        left, top, right, bottom = bbox(points)
        assert box[0] <= left <= right <= box[2] and box[1] <= top <= bottom <= box[3]
        assert previous_right < left and right - left < width and bottom - top < height
        previous_right = right
        bounds.append((left, top, right, bottom))
        glyphs.append({(x - left, y - top): value for (x, y), value in points.items()})
        print(f'PASS {caption} [{index}] {character} U+{ord(character):04X}, '
              f'{len(points)} pixels, bounds {(left, top, right, bottom)}, face {source:#010x}')
    assert len({rect[3] for rect in bounds}) == 1, (caption, bounds)
    assert abs(bounds[0][0] + bounds[-1][2] - box[0] - box[2]) <= 4, (caption, bounds)
    return glyphs


def page_checks(digest):
    storage, replay = replay_modules()
    replay.fg.PINS[IMAGE] = digest
    sector = storage.ERASED
    godox = []
    for language, suffix in enumerate(('zh', 'en')):
        drawer = boot_page(storage, replay, language, sector)
        b = drawer.b
        assert (b.get(MODE), b.get(MODE + 10)) == (1, 0) and not b.ops
        draw = GlyphReplay(drawer, replay, language)
        full = draw.frame()
        assert set(draw.faces) == set(CAPTIONS[language]), draw.faces
        path = IMAGE.parent / f'protocol-{suffix}.png'
        replay.png(path, drawer.fb)
        print(f'PASS native {suffix.upper()} page capture and all captions {path}')
        for caption, box in TARGETS[language]:
            expected = build.NATIVE_FACE if language else build.TTL_FONT
            assert draw.faces[caption] == expected
            glyphs = inspect_glyphs(
                draw, full, caption, box,
                lambda ch: build.NATIVE_FACE if ch.isascii() else build.TTL_FONT,
            )
            if caption.startswith('Godox'):
                godox.append(glyphs[:5])
        assert draw.frame() == full
        draw.close()

        tap(replay, drawer, 236, 137)
        assert (b.get(MODE), b.get(MODE + 10)) == (1, 1) and b.ops
        ops = b.ops[:]
        tap(replay, drawer, 236, 137)
        assert b.ops == ops
        tap(replay, drawer, 29, 20)
        assert not b.get(PAGE, 4) and b.get(0x20000BE3) == 3
        restored = boot_page(storage, replay, language, b.sector()).b
        assert (restored.get(MODE), restored.get(MODE + 10)) == (1, 1) and not restored.ops
        print(f'PASS {suffix.upper()} TX selection, repeated tap, Back and cold-boot persistence')
    assert godox[0] == godox[1]
    print('PASS the five Godox glyphs have identical RGB565 pixels in Chinese and English')


def wake_checks():
    path = WAKE / 'verify.py'
    source = path.read_text()
    # Keep all inherited checks. Extend its reconstruction after sealing the
    # wake layer so the package assertion also covers this deterministic overlay.
    replacements = {
        "IMAGE = HERE / 'candidate/iT32_V1.18.bin'": f'IMAGE = Path({str(IMAGE)!r})',
        '    assert image == patched': '    assert image == godox_overlay(bytes(patched))',
    }
    for old, new in replacements.items():
        assert source.count(old) == 1, old
        source = source.replace(old, new)
    sys.argv[:] = [str(path)]
    exec(compile(source, str(path), 'exec'), {
        '__name__': '__main__', '__file__': str(path), 'godox_overlay': build.overlay,
    })


def regression(name, image):
    module = load('wake_regressions', WAKE / 'regressions.py')
    module.IMAGE = image
    module.run(name)


def compare_legacy_fixture():
    args = [sys.executable, '-Bu', __file__, LEGACY]
    parent = run([*args, '--parent'], cwd=HERE, capture_output=True, text=True)
    candidate = run(args, cwd=HERE, capture_output=True, text=True)
    assert parent.returncode == candidate.returncode == 1, (parent, candidate)
    line = 'tap();wait(301);tap(); assert b.byte(mode)==1;wait(400)'
    assert line in parent.stderr and parent.stderr == candidate.stderr, (parent.stderr, candidate.stderr)
    print('PASS legacy Home Step parity: both images hit the same historical 301 ms timing assertion')


def main():
    if not __debug__:
        raise SystemExit('Run with Python assertions enabled')
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('section', nargs='?', choices=('page', 'wake', *REGRESSIONS, LEGACY))
    parser.add_argument('--parent', action='store_true', help='use the pinned parent for the legacy comparison')
    args = parser.parse_args()
    section = args.section
    if args.parent and section != LEGACY:
        parser.error('--parent requires the legacy regression')
    if section == 'wake':
        wake_checks()
    elif section in (*REGRESSIONS, LEGACY):
        regression(section, build.PARENT if args.parent else IMAGE)
    else:
        page_checks(check_package())
        if section is None:
            for test in ('wake', *REGRESSIONS):
                print(f'\nRunning {test} on {IMAGE}', flush=True)
                run([sys.executable, '-Bu', __file__, test], cwd=HERE, check=True)
                print(f'PASS {test}', flush=True)
            compare_legacy_fixture()


if __name__ == '__main__':
    main()
