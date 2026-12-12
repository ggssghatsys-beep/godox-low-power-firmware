"""Rebuild the five V100 RC9 navigation previews from pinned input firmware."""
import argparse
import json
from pathlib import Path
from portable import HERE, compress_images, digest
import canon
import font_crop
import ports
import power
import swipe


def build(model, image, record, clang, zig):
    if digest(image) != record['parent']:
        raise ValueError(f'{model}: incorrect input firmware')
    compact, banks, report = compress_images(image, record, clang, zig)
    if model != 'N':
        compact, font_bank = font_crop.compress(compact, record)
        banks.append(font_bank)
        report['font_saving'] = font_bank[1]-font_bank[0]
        report['net_resource_saving'] += report['font_saving']
    layers = ([power.patches(compact, clang, zig), swipe.patches(compact, clang, zig)] if model=='N' else
              [ports.patches(compact, record, banks[:2], clang, zig), ports.power_patches(compact, record, model, banks[:2], clang, zig)])
    if model == 'C':
        layers.append(canon.patches(compact, clang, zig))
    result = bytearray(compact)
    occupied = []
    allocated = 0
    for layer in layers:
        for name, (at, payload) in layer.items():
            end = at + len(payload)
            if not 0x100 <= at < end <= 0xb8000 or any(a < end and at < b for a,b in occupied):
                raise ValueError(f'{model}: invalid write at {at:#x} for {name}')
            for start, limit in banks:
                if at < limit and start < end:
                    if not start <= at < end <= limit or compact[at:end] != b'\xff'*len(payload):
                        raise ValueError(f'{name}: overlap with live resource')
                    allocated += len(payload)
            result[at:end] = payload
            occupied.append((at,end))
    if digest(result) != record['verified_sha256']:
        raise ValueError(f'{model}: rebuilt firmware differs from the verified result')
    report.update(input=digest(image), sha256=digest(result), new_bank_payload=allocated,
                  net_reclaimed=report['net_resource_saving']-allocated,
                  remaining_aligned_ranges=[])
    for first, last in banks:
        cursor=first
        for a,b in sorted(occupied):
            if a < first or b > last:
                continue
            if cursor < a:
                report['remaining_aligned_ranges'].append([cursor,a])
            cursor=(b+3)&~3
        if cursor < last:
            report['remaining_aligned_ranges'].append([cursor,last])
    remaining = [b-a for a,b in report['remaining_aligned_ranges']]
    report['aligned_bytes_reclaimed'] = sum(remaining)
    report['largest_new_range'] = max(remaining, default=0)
    return bytes(result), report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-dir', type=Path, required=True)
    parser.add_argument('--out-dir', type=Path, required=True)
    parser.add_argument('--mounts', default='NCSFO')
    parser.add_argument('--zig',default='zig')
    parser.add_argument('--clang',default='clang')
    args=parser.parse_args()
    if args.base_dir.resolve()==args.out_dir.resolve():
        parser.error('Choose a separate output directory')
    records=json.loads((HERE/'mounts.json').read_text())
    args.out_dir.mkdir(parents=True,exist_ok=True)
    for m in args.mounts:
        f=records[m]['file']
        result,record=build(m,(args.base_dir/f).read_bytes(),records[m],args.clang,args.zig)
        (args.out_dir/f).write_bytes(result)
        (args.out_dir/(m+'-layout.json')).write_text(json.dumps(record,indent=2)+'\n')
        print(m, record['sha256'], record['net_reclaimed'],flush=True)


if __name__=='__main__':
    main()
