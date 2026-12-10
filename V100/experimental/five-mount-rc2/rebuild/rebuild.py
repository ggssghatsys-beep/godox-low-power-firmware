"""Rebuild a distributed V100 image from its verified repository baseline and delta."""
import argparse
import hashlib
import json
import lzma
from pathlib import Path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def rebuild(base, delta, record):
    if len(base) != record['length'] or digest(base) != record['base_sha256']:
        raise ValueError('baseline length or SHA-256 mismatch')
    if digest(delta) != record['delta_sha256']:
        raise ValueError('delta SHA-256 mismatch')
    mask = lzma.decompress(delta)
    if len(mask) != len(base):
        raise ValueError('delta length mismatch')
    output = bytes(a ^ b for a, b in zip(base, mask))
    if digest(output) != record['sha256']:
        raise ValueError('output SHA-256 mismatch')
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mount', choices=list('CFSNO'))
    parser.add_argument('baseline', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    records = json.loads((root/'rebuild.json').read_text())
    delta = (root/f'{args.mount}.xor.xz').read_bytes()
    image = rebuild(args.baseline.read_bytes(), delta, records[args.mount])
    with args.output.open('xb') as stream:
        stream.write(image)
    print(digest(image), args.output)
