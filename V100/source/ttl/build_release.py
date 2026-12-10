"""Rebuild the V100 TTL release from its five pinned parent BINs."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tx_labels import localize
from local_ttl import PINS, apply, digest, filename, pinned, plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-dir', required=True, type=Path)
    parser.add_argument('--output-dir', required=True, type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    records = json.loads((root / 'release.json').read_text())
    out = args.output_dir.resolve()
    if out == args.input_dir.resolve():
        parser.error('choose a separate output directory')
    images = {}
    for mount, parent_pin in PINS.items():
        name = filename(mount)
        record = records[mount]
        parent = pinned(args.input_dir / name, parent_pin)
        arithmetic = apply(parent, plan(mount))
        if digest(arithmetic) != record['arithmetic_sha256']:
            raise ValueError(f'{name} arithmetic digest mismatch')
        edits = {int(edit['offset'], 0): (bytes.fromhex(edit['before']), bytes.fromhex(edit['after']))
                 for edit in record['tx_edits']}
        protocol = apply(arithmetic, edits)
        if digest(protocol) != record['protocol_sha256']:
            raise ValueError(f'{name} protocol digest mismatch')
        localized = localize(mount, protocol)
        if digest(localized) != record['localized_sha256']:
            raise ValueError(f'{name} localized digest mismatch')
        listener = record['pulldown_listener']
        final = apply(localized, {int(listener['offset'], 0): (
            bytes.fromhex(listener['before']), bytes.fromhex(listener['after']))})
        if digest(final) != record['sha256'] or len(final) != len(parent):
            raise ValueError(f'{name} final digest or size mismatch')
        images[name] = final
    out.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=out) as tmp:
        for name, image in images.items():
            file = Path(tmp) / name
            file.write_bytes(image)
            file.replace(out / name)
            print(digest(image), name)


if __name__ == '__main__':
    main()
