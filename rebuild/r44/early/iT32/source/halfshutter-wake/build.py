"""Build a sealed iT32 V1.18 image from the pinned role-cycle package."""
from argparse import ArgumentParser
from os import environ
from hashlib import md5, sha256
from pathlib import Path
from struct import unpack_from
from subprocess import run
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ZIG = environ.get('IT32_ZIG', 'zig')
PARENT = ROOT / 'role-cycle/candidate/iT32_V1.18.bin'
OUTPUT = HERE / 'candidate' / PARENT.name
PARENT_SHA256 = 'fe35016c8113d16d22de3031a6425e59f43092820e5c9f66aad41a3ef0583be0'
BASE, APP_SIZE, SEAL, SIZE = 0x0800c000, 0xa0000, 0xe1000, 0xe1028
CAVE_START, CAVE_LIMIT = 0x08093220, 0x08093c00
NOP = bytes.fromhex('00bf')


def branch(pc, target, link=False):
    offset = target - (pc + 4)
    if offset & 1 or not -(1 << 24) <= offset < (1 << 24):
        raise ValueError(f'Thumb branch out of range at {pc:#010x} to {target:#010x}')
    sign = (offset >> 24) & 1
    j1 = 1 ^ sign ^ ((offset >> 23) & 1)
    j2 = 1 ^ sign ^ ((offset >> 22) & 1)
    return (0xf000 | sign << 10 | ((offset >> 12) & 1023)).to_bytes(2, 'little') + (
        (0xd000 if link else 0x9000) | j1 << 13 | j2 << 11 | ((offset >> 1) & 2047)
    ).to_bytes(2, 'little')


def short_branch(pc, target):
    offset = target - (pc + 4)
    if offset & 1 or not -2048 <= offset < 2048:
        raise ValueError(f'Short Thumb branch out of range at {pc:#010x}')
    return (0xe000 | ((offset >> 1) & 2047)).to_bytes(2, 'little')


def contents(elf):
    blob = elf.read_bytes()
    offset, = unpack_from('<I', blob, 32)
    stride, count, names_index = unpack_from('<HHH', blob, 46)
    sections = [unpack_from('<10I', blob, offset + stride * i) for i in range(count)]

    def data(section):
        return blob[section[4]:section[4] + section[5]]

    def string(table, offset):
        return table[offset:table.index(b'\0', offset)].decode()

    names = data(sections[names_index])
    payloads, symbols = {}, {}
    for section in sections:
        name = string(names, section[0])
        if section[5] and section[2] & 2:
            if name != '.wake' or section[1] != 1 or section[2] & 1:
                raise ValueError(f'Unexpected loadable section {name}')
            payloads[section[3]] = data(section)
        if name == '.symtab':
            table = data(section)
            strings = data(sections[section[6]])
            for offset in range(0, len(table), section[9]):
                key, address, _, flags = unpack_from('<IIIB', table, offset)
                if key and flags & 15 == 2:
                    symbols[string(strings, key)] = address & ~1
    return payloads, symbols


def compile_overlay():
    with TemporaryDirectory(prefix='it32-halfshutter-') as directory:
        elf = Path(directory) / 'wake.elf'
        run([ZIG, 'cc', '-target', 'thumb-freestanding-eabi', '-mcpu=cortex_m4',
             '-Oz', '-g', '-ffreestanding', '-fno-builtin', '-nostdlib',
             '-Wl,--no-gc-sections', '-Wl,-e,init_after_clear', f'-Wl,-T,{HERE / "overlay.ld"}',
             HERE / 'hooks.S', HERE / 'policy.c', '-o', elf], check=True)
        payloads, symbols = contents(elf)
    if list(payloads) != [CAVE_START] or CAVE_START + len(payloads[CAVE_START]) > CAVE_LIMIT:
        raise ValueError('Overlay exceeded the verified cave')
    return payloads[CAVE_START], symbols


def patch_list(payload, symbols):
    patches = []

    def redirect(pc, expected, target, link=False):
        before = bytes.fromhex(expected)
        target = symbols[target] if isinstance(target, str) else target
        after = short_branch(pc, target) if len(before) == 2 else branch(pc, target, link)
        patches.append((pc, before, after + NOP * ((len(before) - len(after)) // 2)))

    def replace(pc, expected, replacement):
        patches.append((pc, bytes.fromhex(expected), bytes.fromhex(replacement)))

    # B0[8] bit 2 is an OEM camera preference. Keep the local standby selector
    # independent of periodic camera traffic, including valid active B0s.
    replace(0x0801ce2c, '01f80ac0', '00bf00bf')
    redirect(0x0801d070, '85f04cb9', 'canon_group')
    redirect(0x0801d3be, '0bf80020', 'canon_group_commit')
    redirect(0x0801fd9e, '1af0100f', 'camera_post_apply')
    redirect(0x0801d0d6, '85f035b9', 'canon_single')
    redirect(0x0801cf50, '5a2888bf5a20', 'fuji_single')
    redirect(0x0801cf9a, '5a2888bf5a20', 'sony_single')
    redirect(0x0801cfe0, '0cf80140', 'sony_group_mode')
    redirect(0x0801cfe6, '5a2888bf5a20', 'sony_group')
    redirect(0x0808e1a0, 'fcf792bf', 'init_after_clear')

    redirect(0x08028df6, '6af003ff', 'activity_registers', True)
    redirect(0x08028dfc, '6cf09dbb', 'frame_dispatch')
    redirect(0x08028e94, 'b7771722', 'parsed_b0')
    replace(0x08028f1c, '40f06a87', '00bf00bf')
    redirect(0x08095dca, '0d4c2478', 'finish_shutter')
    redirect(0x08095420, '00f0f0f8', 'tick_camera', True)
    redirect(0x08095a02, '00f081f8', 'account_stop_camera', True)
    # The dark-restore branch permits validation of later SPI2 frames. The old
    # data-edge grant, by contrast, could relight before a frame was accepted.
    replace(0x08095948, '00f053f9', '002000bf')
    redirect(0x08095d18, 'fff7fefd', 'stop_wake', True)
    redirect(0x0808f9d2, '06f047ba', 'restore_clock')
    redirect(0x08095478, '00f04efa', 'stop_wake', True)
    redirect(0x080959c4, 'fff775ff', 'stop_touch', True)

    replace(0x08014460, '80f0f2ff', '00bf00bf')
    redirect(0x0808fbde, '06f0c9b8', 0x080144c0)
    replace(0x0801cb24, '41f020010170', '00bf00bf00bf')
    replace(0x0801cc08, '41f020010170', '00bf00bf00bf')
    replace(0x0801cb42, '12f051f9', '00bf00bf')
    replace(0x0801cc2a, '12f0ddf8', '00bf00bf')
    replace(0x08023042, '0bf0d1fe', '00bf00bf')
    redirect(0x08095558, 'bc29', 0x08095590)
    redirect(0x08095598, 'dff858c0', 0x080955b0)
    redirect(0x080955b4, 'dff83cc0', 0x080955cc)
    redirect(0x080955d0, '8829', 0x080955ea)
    replace(0x080182d8, '16f086bd', '704700bf')
    replace(0x08030f98, 'fdf726bf', '704700bf')

    redirect(0x0809545a, '00f013fa', 'touch_sample', True)
    redirect(0x0808fba8, 'a0f778fe', 'touch_read', True)
    redirect(0x0808fc06, '1e480078', 'touch_irq_finish')
    replace(0x0808fc34, '9ff7d8f8', '00bf00bf')
    redirect(0x0808fd54, '2a480078', 'key_chord')
    replace(0x0808fd62, '9ff741f8', '00bf00bf')
    # A dock can change the live role without a user input. Keep the ages
    # through the owner update and pause standby accounting when ineligible.
    replace(0x08095624, 'e9602980', '00bf00bf')
    replace(0x080956c2, '2880', '00bf')
    patches.append((CAVE_START, b'\xff' * len(payload), payload))
    return sorted(patches)


def build(base=PARENT, output=OUTPUT):
    original = base.read_bytes()
    if len(original) != SIZE or sha256(original).hexdigest() != PARENT_SHA256:
        raise ValueError('Parent package does not match the pinned role-cycle image')
    if md5(original[:SEAL]).digest() != original[SEAL:SEAL + 16]:
        raise ValueError('Parent package has an invalid MD5 seal')

    if original[CAVE_START - BASE:CAVE_LIMIT - BASE] != b'\xff' * (CAVE_LIMIT - CAVE_START):
        raise ValueError('Reserved flash cave is not entirely erased')
    payload, symbols = compile_overlay()
    patches = patch_list(payload, symbols)
    end = BASE
    for address, before, after in patches:
        offset = address - BASE
        if (address < end or len(before) != len(after) or offset + len(before) > APP_SIZE
                or original[offset:offset + len(before)] != before):
            raise ValueError(f'Patch preimage, width or bounds mismatch at {address:#010x}')
        end = address + len(before)
    image = bytearray(original)
    for address, before, after in patches:
        offset = address - BASE
        image[offset:offset + len(before)] = after
        if address != CAVE_START:
            print(f'{address:#010x}..{address + len(before) - 1:#010x} {before.hex()} -> {after.hex()}')
    if image[APP_SIZE:] != original[APP_SIZE:]:
        raise ValueError('Unexpected change outside the main application')
    image[SEAL:SEAL + 16] = md5(image[:SEAL]).digest()
    digest = sha256(image).hexdigest()
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='.sealed-', dir=output.parent) as directory:
        staged = Path(directory) / output.name
        manifest = staged.with_name('SHA256SUMS.txt')
        staged.write_bytes(image)
        manifest.write_text(f'{digest}  {output.name}\n')
        staged.replace(output)
        manifest.replace(output.with_name(manifest.name))
    print(f'Cave [{CAVE_START:#010x}, {CAVE_START + len(payload):#010x}) ({len(payload)} bytes)')
    print(f'MD5 [{SEAL:#x}, {SEAL + 16:#x}) {image[SEAL:SEAL + 16].hex()}')
    print(f'SHA-256 {digest}  {output.name}')
    return bytes(image)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=PARENT, help='input firmware image')
    parser.add_argument('--output', type=Path, default=OUTPUT, help='output firmware image')
    args = parser.parse_args()
    build(args.base, args.output)
