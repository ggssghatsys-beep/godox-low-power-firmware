"""Move the nonmaster Step control into the drawer on the released duplex image."""
from hashlib import md5, sha256
from pathlib import Path

BASE = 0x0800C000
BODY = 0xE1000


def build(parent, output):
    image = bytearray(parent.read_bytes())
    assert sha256(image).hexdigest() == '456f575da4cce237d9fcc31ff252b1f55c1ab1673a050c1ae4b1391f512737f5'
    # The release contains the role-checked card handlers and localized label.
    # Reconnect card setup, short click, encoder focus and SET release to them.
    patches = (
        (0x080A3EC8, '20462621', 'e9f79abe'),
        (0x080AB0FC, 'fdf729ff', 'e2f7b0fd'),
        (0x080A7E0C, 'fff739ff', 'e5f716ff'),
        (0x080A7EDC, 'fbf7f5fd', 'e5f7c0fe'),
        # step_bounds: both drawing and touch use these bounds. Return false on
        # the nonmaster leg. The branch to the master drawer at 0x080a547a stays.
        (0x080A547C, '40f62801', '002070bd'),
    )
    for address, original, replacement in patches:
        offset = address - BASE
        assert image[offset:offset + 4] == bytes.fromhex(original), hex(address)
        image[offset:offset + 4] = bytes.fromhex(replacement)
    image[BODY:BODY + 16] = md5(image[:BODY]).digest()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(image)
    digest = sha256(image).hexdigest()
    output.with_name('SHA256SUMS.txt').write_text(f'{digest}  {output.name}\n')
    print(digest, output)


if __name__ == '__main__':
    from argparse import ArgumentParser
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path, help="BIN from it32-v1.18-ttl-duplex")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    build(args.parent, args.output)
