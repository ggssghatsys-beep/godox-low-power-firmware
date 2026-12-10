"""Apply or roll back one same-mount Step overlay, checking every edited byte."""
import argparse
import hashlib
import json
from pathlib import Path


def apply(image, edits, reverse=False):
    out = bytearray(image)
    previous_end = 0
    for edit in edits:
        start, end = edit['start'], edit['end']
        before, after = (bytes.fromhex(edit[key]) for key in ('before', 'after'))
        if reverse:
            before, after = after, before
        if not (previous_end <= start < end <= len(image)
                and end - start == len(before) == len(after)
                and image[start:end] == before):
            raise ValueError(f"Step conflict at {start:#x} ({edit['section']})")
        out[start:end] = after
        previous_end = end
    return bytes(out)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', choices=list('FCNOS'))
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--reverse', action='store_true')
    args = parser.parse_args()
    directory = Path(__file__).resolve().parent / 'candidate'
    manifest = json.loads((directory / (args.model + '.json')).read_text())
    image = args.input.read_bytes()
    if len(image) != (directory / manifest['file']).stat().st_size:
        parser.error('input image size differs from target model')
    result = apply(image, manifest['edits'], args.reverse)
    with args.output.open('xb') as output:
        output.write(result)
    print(hashlib.sha256(result).hexdigest(), args.output)
