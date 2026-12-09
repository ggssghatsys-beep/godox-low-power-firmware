"""Disassemble an offset range relative to the selected processor's application."""
import argparse
import os
from pathlib import Path
import re
import struct

BASE = 0x08008000
AUX_BASE = 0x08002000
AUX_OFFSET = 0xf0000
CURRENT = Path(__file__).resolve().parents[2] / 'V100C_V1.11.bin'
STOCK = Path(os.environ.get('V100C_STOCK', 'stock-V100C_V1.11.bin'))


def dump(data, start, end, base):
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_MCLASS
    dis = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)
    dis.skipdata = True
    for insn in dis.disasm(data[start:end], base + start):
        operand = insn.op_str
        match = re.search(r'\[pc, #(0x[0-9a-f]+|\d+)\]', operand)
        if match and insn.mnemonic.startswith('ldr'):
            pos = ((insn.address - base + 4) & ~3) + int(match[1], 0)
            if pos + 4 <= len(data):
                operand += f'  ; @{pos:05x} = {struct.unpack_from("<I", data, pos)[0]:08x}'
        print(f'{insn.address-base:05x} {insn.mnemonic:8} {operand}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('start', type=lambda value: int(value, 16))
    parser.add_argument('end', type=lambda value: int(value, 16))
    parser.add_argument('--aux', action='store_true')
    parser.add_argument('--image', choices=['repo', 'stock', 'test'], default='repo')
    args = parser.parse_args()
    path = {'repo': CURRENT, 'stock': STOCK, 'test': Path(__file__).with_name(CURRENT.name)}[args.image]
    data = path.read_bytes()[AUX_OFFSET:] if args.aux else path.read_bytes()
    if not 0 <= args.start < args.end <= len(data):
        parser.error('offsets must be in the selected application image')
    dump(data, args.start, args.end, AUX_BASE if args.aux else BASE)
