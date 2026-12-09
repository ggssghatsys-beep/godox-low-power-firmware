"""Build the Fuji isolation diagnostic from the exact published playback test 4."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path

TEST4 = '687c0d11487b2a2a8a667554a82892465f0a42c84b69bb25489ab5fc22058c58'
OFFSET = 0x080BFF6C - 0x08008000


def build(image):
    if sha256(image).hexdigest() != TEST4 or image[OFFSET:OFFSET+4] != bytes.fromhex('5a2902d9'):
        raise ValueError('Expected published V100F playback test 4')
    # cmp r1,#90 -> cmp r1,#80. Retain the upper bound check for invalid codes.
    return image[:OFFSET] + bytes([80]) + image[OFFSET+1:]


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('test4', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    image = build(args.test4.read_bytes())
    with args.output.open('xb') as output:
        output.write(image)
    print(sha256(image).hexdigest())
