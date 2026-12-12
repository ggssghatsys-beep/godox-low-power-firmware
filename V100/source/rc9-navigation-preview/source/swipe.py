"""Fast master menu transitions and duplicate Gr construction guard for V100N."""
from hashlib import sha256
from portable import link

SPANS = {
    '.swipe_home_hook': (0x142B8, 0x142BC),
    '.swipe_unlock_hook': (0x14582, 0x14586),
    '.swipe_drawer': (0x7BBB8, 0x7BBF8),
    '.swipe_load_hook': (0x7BD5E, 0x7BD62),
    '.swipe_entry_hook': (0x7A744, 0x7A748),
    '.swipe_code': (0x96C88, 0x96D08),
}

SYMBOLS = {
    'default_display': 0x08030DA5,
    'pre_teardown': 0x0808334D,
    'navigate': 0x0801C295,
    'continue_drawer_gesture': 0x0807EAE9,
    'load_animated': 0x0803EE65,
}


def patches(original, clang, zig):
    # This overlay follows compression of the menu icons. The free range
    # lives after the last run in icon four's losslessly encoded 28x28 index.
    checks = {
        '.swipe_home_hook': '24b363e2d63e027be0149076d89d7dfe056551395ace443f1b0ed7208fc2903c',
        '.swipe_unlock_hook': 'e663d53b09ef591e031cf458cc233de75ea5544b41a678f0721b433411f86b60',
        '.swipe_drawer': '1b5592307d4429fd6cf44a28fb7542dd97172d66887fb31d1535f2f733d22e80',
        '.swipe_load_hook': '39996b45e8194ed35edf7db041cc630c594cb57431228511f4bcfbade464f7a8',
        '.swipe_entry_hook': 'a75d18e306d723211d29d9955598774633b565dfd1e308b3dec936dd9918234c',
        '.swipe_code': 'e9175db65a9789096ca9cb5524d3abc2107df03e3c9ba3af1aca628f9c5d3bd2',
    }
    for name, expected in checks.items():
        start, end = SPANS[name]
        if sha256(original[start:end]).hexdigest() != expected:
            raise ValueError(f'Unexpected input bytes at {start:#x} for {name}')
    return link('swipe.S', SPANS, SYMBOLS, {}, clang, zig)
