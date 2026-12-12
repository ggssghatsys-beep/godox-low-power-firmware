"""Recover all Canon lamp-pane bytes overwritten by the earlier Zoom-button preview."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from portable import BASE, HERE, digest, sections

# Released V100C RC9 30c748364ca4012317cdec40d8f76d1d62ec927ae004653b4521166eb888d530.
# This is the complete 144-byte lamp-pane range replaced by the Zoom-button layer.
LAMP = 0x7B3D0
LAMP_PREFIX = bytes.fromhex("""
2de9f843 04460d46 61760021 84f83310 a1622068 b3f778fc 34340026 06273a20
05b13c20 804654f8 26900121 45b10a2e 01d2012d 02e0112e 01d2022d 00d00021
48460091 fff7f5fc 00990029 47d05db1 701e48bf 1120fff7 0bfd0028 04dc4846
8021b6f7 1efe03e0 48468021 b7f7b0fa 48460021 b7f7f0ff 00904249 15b9112e
18bf1831 0022bbf7 93f90098 09210022
""")
PREVIEW_BODY = '33352e6c7351eacc5564944bd209973972b6e6ab32217c25aff7e243d0dcdd29'
HOOK = 0x2DEE8
BANK = (0x57834, 0x579A0)


def patches(original, clang, zig):
    extent = len(LAMP_PREFIX)
    if digest(original[LAMP:LAMP + extent]) != PREVIEW_BODY:
        raise ValueError('Expected the Canon RC9 Zoom-button overlap')
    if BANK[0] + extent > BANK[1] or original[BANK[0]:BANK[0] + extent] != b'\xff' * extent:
        raise ValueError('Canon Zoom wrapper needs the recovered font bank')
    # The distribution includes the same zoom_button.c used by the parent preview.
    src = HERE / 'zoom_button.c'
    if not src.is_file():
        src = HERE.parent / 'zoom-button' / src.name
    # These parameters and flags are identical to zoom-button/build.py for C.
    defines = {'ui': 0x200005E4, 'role': 0x2000038C, 'zoom_tile': 0x200017A4,
               'gr_list': 0x20001600, 'gr_paint': 0x0807F57D}
    with TemporaryDirectory() as temp:
        work = Path(temp)
        subprocess.run([clang, '-target', 'thumbv7em-none-eabi', '-mcpu=cortex-m4', '-Oz',
                        '-ffreestanding', '-fno-builtin', '-ffunction-sections', '-fomit-frame-pointer',
                        '-Wall', '-Werror', *(f'-DRC9_{k.upper()}={v:#x}' for k, v in defines.items()),
                        '-c', src, '-o', 'zoom.o'], cwd=work, check=True)

        def linked(start):
            script = f"""
previous_dispatch = 0x08084565;
switch_group_zoom = 0x0807f3f5;
SECTIONS {{
 .hook {BASE + HOOK:#x} : {{ *(.zoom_button_hook) }}
 .zoom {BASE + start:#x} : {{ *(.text.zoom_button_dispatch) }}
 /DISCARD/ : {{ *(.ARM.exidx* .ARM.attributes* .comment* .text) }}
}}
"""
            (work / 'zoom.ld').write_text(script)
            subprocess.run([zig, 'ld.lld', '-T', 'zoom.ld', '-e', 'zoom_button_dispatch',
                            'zoom.o', '-o', 'zoom.elf'], cwd=work, check=True)
            result = {name: (offset, code) for name, offset, code in sections((work / 'zoom.elf').read_bytes())}
            if set(result) != {'.zoom', '.hook'} or result['.hook'][0] != HOOK or len(result['.hook'][1]) != 4:
                raise ValueError('Unexpected Canon Zoom hook layout')
            if result['.zoom'][0] != start or len(result['.zoom'][1]) != extent:
                raise ValueError('Unexpected Canon Zoom wrapper size')
            return result

        # Rebuild at the old address first. Check both the executable bytes and
        # the dispatch hook before moving the unchanged function and its literals.
        for at, blob in linked(LAMP).values():
            if original[at:at + len(blob)] != blob:
                raise ValueError(f'Canon Zoom-wrapper source mismatch at {at:#x}')
        relocated = linked(BANK[0])
    return {'.canon_lamp': (LAMP, LAMP_PREFIX), '.canon_zoom_hook': relocated['.hook'],
            '.canon_zoom_body': relocated['.zoom']}
