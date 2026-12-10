"""Build a size-neutral local arithmetic overlay on hash-pinned V100 images."""
import argparse
import json
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
PORT = HERE.parent.parent
RELEASE = PORT.parent / 'releases'
COMPOSE = PORT / 'ui/rc2/compose/candidate'
BASE = 0x08008000
UPSTREAM = 'd03dd6c877479cc9797c15cca0050b88e33f01b0'
SOURCE_SHA = '34c4c4bc5b72fee03d7fbd369eb44776732933e4b64947d5c9be7c778ac0d196'
VERSIONS = dict(C='1.11', F='1.03', N='1.05', O='1.04', S='1.06')
PINS = dict(C='f43a4cf8cd5fbd6d3dafa2427e8ec1a93a536e0e0614d2f1ca97e4d68fdb213a',
            F='72414aba0964c96366c698e2c683a887b8ca9afb31e022dff2209274203c56f3',
            N='091135672f1325800ef326a3db28696fa1495c9e21044a40ede52b42eb6ab1c1',
            O='04e7c9adff418f57e72a920afbd4e8fb31c5f42ef293a341dbac1578a05d433e',
            S='9f1e030a5b291c16962e630d87aa10cb6dd54113eac657f7b29e96a277ba2273')
RC2 = dict(PINS, S='782d272647abd50eebdbd3bb58233b21fe9131df4716e20499b63ee0dbe8c9b7')
# Allow-list of upstream arithmetic sites. Never import an upstream TX entry or blob.
SITES = dict(C=(0xfee, 0x115c, 0x1164, 0x12e2, 0x117c6, 0x117e4, 0x1185e, 0x1016, 0x11be),
             F=(0x7d4, 0x836, 0x978), N=(0xaca8, 0xae1a, 0x790, 0x7e8),
             O=(0x956, 0x7b4, 0x7c8, 0x7de, 0x818, 0x82e, 0x974, 0x986, 0x99e), S=(0x8e6,))
TAIL = dict(C=0xb7ec8, N=0xb7f0c)


def digest(data):
    return sha256(data).hexdigest()


source = HERE / 'upstream/speedlite_cm4_native_ttl.py'
if digest(source.read_bytes()) != SOURCE_SHA:
    raise ValueError('upstream source hash mismatch')
sys.path.insert(0, str(source.parent))
import speedlite_cm4_native_ttl as up


def plan(m):
    device = 'v100' + m.lower()
    spec = up.SPEEDLITE_NATIVE_TTL_SPECS[device]
    patches, _ = up.plan_patches(device, BASE)
    sites = {va - BASE: (old, new) for va, old, new, _ in patches}
    edits = {off: sites[off] for off in SITES[m]}
    if m in TAIL:
        start = TAIL[m]
        asm = up._MiniAsm(BASE + start)
        if m == 'C':
            for va, dst, fec in [(spec.canon.master_fec_va, 2, 0),
                                 (spec.canon.norm_fec_va, 0, 1), (spec.canon.hss_fec_va, 0, 1)]:
                off = va - BASE
                old, _ = edits[off]
                edits[off] = old, up.t32_bw(va, asm.pc) + up.NOP_2 * ((len(old) - 4) // 2)
                up._emit_canon_sat_sub(asm, dst, fec, va + len(old))
        else:
            for va, hss in [(spec.helper0_va, False), (spec.helper1_va, True)]:
                off = va - BASE
                edits[off] = edits[off][0], up.t32_bw(va, asm.pc)
                up._emit_nikon_helper(asm, spec.nikon_cam_fec_ram, spec.nikon_iso_ram, hss)
        blob, _ = asm.finish()
        if start + len(blob) > 0xb8000:
            raise ValueError('helper exceeds audited tail')
        edits[start] = b'\xff' * len(blob), blob
    return edits


def apply(image, edits):
    out = bytearray(image)
    end = 0
    for off, (old, new) in sorted(edits.items()):
        if off < end or len(new) != len(old) or image[off:off + len(old)] != old:
            raise ValueError(f'overlap, length or preimage mismatch at {off:#x}')
        end = off + len(old)
        out[off:end] = new
    return bytes(out)


def filename(m):
    return f'V100{m}_V{VERSIONS[m]}.bin'


def release_file(m):
    if m == 'S':
        return RELEASE / 'V100S_V1.06_RC2-Sony-M256-test1.bin'
    return RELEASE / 'v100-five-mount-rc2' / filename(m)


def pinned(path, expected):
    image = path.read_bytes()
    if digest(image) != expected:
        raise ValueError(f'input SHA-256 mismatch: {path}')
    return image


def build(profile, directory=None, sums=None, *, input_dir=None, output_dir=None):
    out = output_dir or HERE / 'out' / profile
    outputs = {}
    manifest = {}
    for m in VERSIONS:
        name = filename(m)
        parent = input_dir / name if input_dir is not None else release_file(m)
        if out.resolve() == parent.parent.resolve() or (directory and out.resolve() == directory.resolve()):
            raise ValueError(f'output would overwrite input files: {out}')
        base = pinned(parent, PINS[m])
        image = base if directory is None else pinned(directory / name, sums[name])
        if len(base) != len(image):
            raise ValueError(f'{m}: image lengths differ')
        edits = plan(m)
        if directory is not None:
            apply(base, edits)  # Establish the release preimages independently of the overlay.
        outputs[name] = apply(image, edits)
        manifest[m] = dict(file=name, release_sha256=PINS[m], input_sha256=digest(image),
                           sha256=digest(outputs[name]), length=len(image),
                           edits=[dict(offset=hex(k), before=a.hex(), after=b.hex())
                                  for k, (a, b) in sorted(edits.items())])
    outputs['manifest.json'] = (json.dumps(dict(upstream=UPSTREAM, models=manifest), indent=2) + '\n').encode()
    outputs['SHA256SUMS.txt'] = ''.join(f"{v['sha256']}  {v['file']}\n" for v in manifest.values()).encode()
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as tmp:
        for name, data in outputs.items():
            file = Path(tmp) / name
            file.write_bytes(data)
            file.replace(out / name)
    print(profile, out, 'PASS')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--on', type=Path, help='apply to a five-mount protocol directory with SHA256SUMS.txt')
    parser.add_argument('--input-dir', type=Path, help='directory of the five hash-pinned release parents')
    parser.add_argument('--output-dir', type=Path, help='destination for five BINs, manifest and checksums')
    args = parser.parse_args()
    if (args.input_dir is None) != (args.output_dir is None):
        parser.error('use --input-dir and --output-dir together')
    if args.on:
        sums = {name: h for h, name in (line.split() for line in (args.on / 'SHA256SUMS.txt').read_text().splitlines())}
        build('overlay', args.on, sums, input_dir=args.input_dir, output_dir=args.output_dir)
    elif args.input_dir is not None:
        build('release', input_dir=args.input_dir, output_dir=args.output_dir)
    else:
        build('release')
        build('compose', COMPOSE, {filename(m): h for m, h in RC2.items()})
