# ELF/Thumb helpers adapted from iT32/source/halfshutter-wake/build.py.
from struct import unpack_from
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


def iter_sections(blob):
    offset, = unpack_from('<I', blob, 32)
    stride, count, names_index = unpack_from('<HHH', blob, 46)
    sections = [unpack_from('<10I', blob, offset + stride * i) for i in range(count)]

    def data(section):
        return blob[section[4]:section[4] + section[5]]

    def string(table, offset):
        return table[offset:table.index(b'\0', offset)].decode()

    names = data(sections[names_index])
    for section in sections:
        yield string(names, section[0]), section, data(section)


def branch_target(blob, offset, pc):
    a, b = unpack_from('<HH', blob, offset)
    sign = (a >> 10) & 1
    delta = (-sign << 24) | ((1 ^ sign ^ ((b >> 13) & 1)) << 23) | ((1 ^ sign ^ ((b >> 11) & 1)) << 22) | ((a & 1023) << 12) | ((b & 2047) << 1)
    if branch(pc, pc + 4 + delta, bool(b & 0x4000)) != blob[offset:offset+4]:
        raise ValueError('不是直接 Thumb 分支')
    return pc + 4 + delta


def contents(elf):
    blob = elf.read_bytes()
    rows = list(iter_sections(blob))
    def string(table, offset):
        return table[offset:table.index(b'\0', offset)].decode()
    payloads, symbols = {}, {}
    for name, section, payload in rows:
        if section[5] and section[2] & 2:
            if (not name.startswith('.link') and name not in {'.ui','.dict','.pixels','.guard','.mode','.sony'}) or section[1] != 1 or section[2] & 1:
                raise ValueError(f'Unexpected loadable section {name}')
            payloads[section[3]] = payload
        if name == '.symtab':
            table = payload
            strings = rows[section[6]][2]
            for offset in range(0, len(table), section[9]):
                key, address, _, flags = unpack_from('<IIIB', table, offset)
                if key and flags & 15 == 2:
                    symbols[string(strings, key)] = address & ~1
    return payloads, symbols
