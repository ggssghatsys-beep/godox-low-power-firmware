"""Build the C/F/S/O navigation, drawer input and centered focal label."""
from pathlib import Path
import json
import struct
from portable import BASE, HERE, link


def auto_font(image, at, callbacks):
    # N screen uses a fixed 22-pixel pitch and these exact four ROM glyphs.
    donor = json.loads((HERE / 'auto.json').read_text())
    cmap = at + 48
    unicode_at = cmap + 20
    metrics = unicode_at + 8
    pixels = metrics + 40
    header = struct.pack('<IIhhBbBBII', *callbacks, 33, 7, 0, -2, 1, 0, BASE+at+24, 0)
    descriptor = struct.pack('<IIIIHHI', BASE, BASE+metrics, BASE+cmap, 0, 0, 513, 0)
    mapping = struct.pack('<IHHIIHBB', 65, 21, 1, BASE+unicode_at, 0, 4, 3, 0)
    table = bytearray(8)
    glyphs = bytearray()
    for letter, record in sorted(donor.items()):
        advance, width, height, x, y, payload = record
        mask = bytes.fromhex(payload)
        existing = image.find(mask) if letter == 'A' else -1
        if existing < 0:
            existing = pixels + len(glyphs)
            glyphs.extend(mask)
        table.extend(struct.pack('<IBBbb', (advance << 20) | existing, width, height, x, y))
    return header + descriptor + mapping + struct.pack('<4H', 0, 14, 19, 20) + table + glyphs


def patches(image, record, banks, clang, zig):
    primary, secondary = banks
    face_start = secondary[0]
    face = auto_font(image, face_start, record['font_callbacks'])
    nav_start = (face_start + len(face) + 3) & ~3
    tail = record['auto_tail']
    spans = {'.nav_hook': (record['navmark'], record['navmark']+4),
             '.anim_hook': (record['gr_load'], record['gr_load']+4),
             '.menu_anim': (record['menu_load'], record['menu_load']+4),
             '.timers_hook': (record['fastpop'], record['fastpop']+4),
             '.port_code': (nav_start, secondary[1]),
             '.master_zoom_back': (primary[1]-32, primary[1]),
             '.foreground_commit': (primary[1]-64,primary[1]-32), '.auto_hook': (tail, tail+22)}
    symbols = dict(animation_service=BASE+record['animation_service']+1, nav_continue=BASE+record['navmark']+5, load_animated=BASE+record['animated']+1,
                   child=BASE+record['child']+1, delete_obj=BASE+record['delete_obj']+1,
                   active_screen=BASE+record['active']+1, default_display=BASE+record['display']+1, zoom_glyphs=BASE+record['zoom_glyphs']+1,
                   switch_group_zoom=record['switch'], auto_face=BASE+face_start, reading_draw=BASE+tail+13)
    result = link('ports.S', spans, symbols, dict(ROLE=record['role'], UI=record['ui']), clang, zig)
    result['.auto_face'] = face_start, face
    return result

def power_patches(image, record, model, banks, clang, zig):
    single, double = record['references']
    release = single - 0x44
    if image[release:release+4] != bytes.fromhex('f08a0c28'):
        raise ValueError('Unexpected PC5 debounce')
    at = {'.power_single': single, '.power_double': double, '.power_service': record['service'],
          '.power_route': record['key_impl'], '.power_release': release}
    spans = {key: (v, v+4) for key, v in at.items()}
    spans['.power'] = banks[0][0], banks[0][1]-64
    symbols = dict(previous_back=record['previous'], navigate=record['nav'], native_menu_key=record['menu_key'],
                   native_wait_release=release+4, native_medium_release=release+14,
                   active_screen=record['active'], delete_obj=record['delete_obj'], child=record['child'],
                   port_master_back=banks[0][1]-32)
    symbols = {k: BASE+v+1 for k,v in symbols.items()}
    defines = dict(ROLE=record['role'], SCENE=record['ui']+7, PORT_MASTER_BACK=1)
    if model=='C':
        defines['C_mount']=1
    return link('power.S', spans, symbols, defines, clang, zig)
