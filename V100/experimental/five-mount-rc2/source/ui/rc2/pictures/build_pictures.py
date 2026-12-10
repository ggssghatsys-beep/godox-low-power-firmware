"""Build the scanline layer from pinned ordinary-rc1, or apply it after disjoint edits."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
PORT = HERE.parents[2]
RC1 = PORT / 'integration/ordinary-rc1'
MOUNTS = 'FCNOS'
BASE = 0x08008000


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load(path):
    return json.loads(path.read_text())


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def assemble(constants):
    # The standalone section is position independent. Extract its ELF32 symbols
    # rather than depending on a fixed offset for the second callback.
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        obj = Path(tmp) / 'scanline.o'
        subprocess.run(['clang', '--target=armv7em-none-eabi', '-c', HERE.parent/'scanline.S',
                        *(f'-D{k}={v}' for k, v in constants.items()), '-o', obj], check=True)
        elf = obj.read_bytes()
    off, = struct.unpack_from('<I', elf, 32)
    stride, count, names = struct.unpack_from('<3H', elf, 46)
    headers = [struct.unpack_from('<10I', elf, off + i * stride) for i in range(count)]
    def section(i):
        _, _, _, _, start, size, *_ = headers[i]
        return elf[start:start+size]
    def name(table, at):
        return table[at:table.index(0, at)].decode()
    by_name = {name(section(names), h[0]): i for i,h in enumerate(headers)}
    code_index = by_name['.text.scanline']
    require(not any(h[1] in (4,9) and h[7] == code_index for h in headers), 'unresolved relocation')
    symbols = by_name['.symtab']
    strings = section(headers[symbols][6])
    funcs = {name(strings, key): value for key,value,_,info,_,idx in struct.iter_unpack('<IIIBBH',section(symbols))
             if idx == code_index and info & 15 == 2}
    return section(code_index), funcs


def reference(model):
    record = load(RC1/'manifest.json')[model]
    path = RC1/Path(record['source']).name
    data = path.read_bytes()
    require(digest(data) == record['sha256'], f'{model}: RC1 digest')
    return path, data


def layer(model, data, bank_offset=None):
    """Return (new bytes, manifest). All offsets are exclusive-end file offsets."""
    filename, base = reference(model)
    profile = load(PORT/'space/resource-banks.json')[model]
    extra = load(PORT/'space/extra-banks.json')[model]
    reservations = load(PORT/'space/reservations.json')['reservations'][model]
    hook = profile['hook']
    slot = hook['slot']
    prev, read = struct.unpack_from('<II', base, slot)
    require(prev == BASE + hook['stub'] + 1 and read & 1, 'decoder slots')
    offsets = [r['descriptor'] for r in profile['resources']] + [extra['descriptor']]
    code, symbols = assemble(dict(PREV_OPEN=prev, OEM_READ_LINE=read,
                                  **{f'H{i}':BASE + off for i,off in enumerate(offsets)}))
    at = (next(r['end'] for r in reservations if r['owner'] == 'gr-oem-entry')
          if bank_offset is None else extra['start'] + bank_offset)
    require(at % 4 == 0 and extra['start'] <= at < at+len(code) <= extra['groups_ui_start'], 'bank 6')
    require(all(at >= r['end'] or at+len(code) <= r['start'] for r in reservations), 'reservation overlap')
    require(base[at:at+len(code)] == b'\xff'*len(code), 'occupied code window')
    require(len(data) == len(base), 'image length')
    # Composition may use other reserved banks, including former raw-pixel space.
    # Check only the live decoder inputs and existing callback code, not those banks.
    guards = [(hook['stub'], hook['stub']+hook['size']), (extra['slot'],extra['slot']+4),
              (extra['offset'],extra['start'])]
    for r in profile['resources']:
        guards.append((r['offset'],r['offset']+768+r['width']*r['height']))
    for desc in offsets:
        guards.append((desc,desc+12))
    for lo,hi in guards:
        require(data[lo:hi] == base[lo:hi], f'{model}: decoder dependency {lo:#x}')
    entrypoints = [BASE+at+symbols[key] for key in ('scanline_open','scanline_read_line')]
    edits = [(slot,struct.pack('<II',*entrypoints)), (at,code)]
    out = bytearray(data)
    report = []
    for start, replacement in edits:
        end = start+len(replacement)
        require(data[start:end] == base[start:end], f'{model}: layer collision at {start:#x}')
        out[start:end] = replacement
        report.append(dict(start=start,end=end,before=base[start:end].hex(),after=replacement.hex()))
    return bytes(out), dict(model=model,file=filename.name,rc1_sha256=digest(base),input_sha256=digest(data),
                            output_sha256=digest(out),edits=report)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model', choices=MOUNTS)
    p.add_argument('--input-dir', type=Path, default=RC1)
    p.add_argument('--bank-offset', type=lambda v:int(v,0), help='code offset from bank 6 free start (default 0x300)')
    args = p.parse_args()
    out_dir = HERE/('candidate' if args.input_dir.resolve()==RC1 and args.bank_offset is None else 'composed')
    out_dir.mkdir(exist_ok=True)
    for model in args.model or MOUNTS:
        path, _ = reference(model)
        out, report = layer(model, (args.input_dir/path.name).read_bytes(), args.bank_offset)
        (out_dir/path.name).write_bytes(out)
        (out_dir/f'{model}.json').write_text(json.dumps(report,indent=2)+'\n')
        print(model, report['output_sha256'], flush=True)
