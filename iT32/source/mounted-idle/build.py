"""Rebuild the iT32 mounted-idle release from the preceding public charge-standby BIN."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE / 'it32-mounted-idle'))
import build_mounted as mounted

shallow = mounted.previous
perf = shallow.perf
DIGEST = '97927a1d7dcffc2397424aa8a5855473ff88023262bd9841a874459215e1d2bb'


def write_package(path, data, digest):
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as directory:
        binary = Path(directory) / path.name
        sums = binary.with_name('SHA256SUMS.txt')
        binary.write_bytes(data)
        sums.write_text(f'{digest}  {path.name}\n')
        binary.replace(path)
        sums.replace(path.with_name(sums.name))


def main():
    if not __debug__:
        raise SystemExit('Build with assertions enabled')
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--stages', type=Path, help='Keep the three intermediate/test packages here')
    args = parser.parse_args()
    if args.base.resolve() == args.output.resolve():
        parser.error('Choose a different path for the output package')
    with TemporaryDirectory() as directory:
        stages = args.stages or Path(directory)
        parent = args.base
        for layer, pin in ((perf, shallow.PIN), (shallow, mounted.PIN), (mounted, DIGEST)):
            layer.PARENT = parent
            image, _ = layer.candidate()
            digest = sha256(image).hexdigest()
            if digest != pin:
                raise ValueError(f'{layer.HERE.name} produced an unexpected image: {digest}')
            parent = stages / layer.HERE.name / 'candidate' / 'iT32_V1.18.bin'
            write_package(parent, image, digest)
            print(digest, layer.HERE.name)
        write_package(args.output, image, digest)


if __name__ == '__main__':
    main()
