from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, is_zipfile

import firmware_work
from build_other_r3 import build_v100


RELEASE_SHA256 = {
    "C": "af5ab67130d8d7362c0798ed673647faf7a15f3a031e2bfaa26926b52f460046",
    "F": "a5f301681d7814742c4ef0b3d621c5d93f28b932782d83072633de1729118b4e",
    "N": "c3e6a481f108f6676f88e5ea5ffb7e7a65d11350014d355b723ec435137e74bf",
    "O": "bba6c4ad5b88ec52c5e57b6d1a671fcdd1d55059959982ab92ef3c2fb120fe63",
    "S": "e822e4108ecf8ce99341c16334aeb591b54b37f2dcf2f2bd76e9dc957231da67",
}


def read_original(path, expected):
    if is_zipfile(path):
        with ZipFile(path) as archive:
            for name in archive.namelist():
                if name.lower().endswith(".bin"):
                    image = archive.read(name)
                    if sha256(image).hexdigest() == expected:
                        return image
    else:
        image = path.read_bytes()
        if sha256(image).hexdigest() == expected:
            return image
    raise ValueError(f"Expected the matching original V100 firmware (SHA-256 {expected}).")


def build_release(mount, original):
    model = "V100" + mount
    old_root = firmware_work.ROOT
    with TemporaryDirectory(prefix="godox-v100-") as directory:
        try:
            firmware_work.ROOT = Path(directory)
            (firmware_work.ROOT / f"{model}.bin").write_bytes(original)
            result = bytes(build_v100(model, all_shoot=True, presets=True).data)
        finally:
            firmware_work.ROOT = old_root
    if len(result) != len(original) or result[:0x260] != original[:0x260]:
        raise ValueError("The original firmware length or boot/vector prefix changed.")
    if result[firmware_work.V100_PATCH_END:] != original[firmware_work.V100_PATCH_END:]:
        raise ValueError("Data beyond the V100 application patch area changed.")
    if sha256(result).hexdigest() != RELEASE_SHA256[mount]:
        raise ValueError("The build does not match the published V100 test 10 image.")
    return result


def main():
    parser = ArgumentParser(description="Rebuild a published V100 R5 test 10 image.")
    parser.add_argument("--mount", choices=sorted(RELEASE_SHA256), required=True)
    parser.add_argument("--input", type=Path, required=True, help="Original Godox ZIP or BIN.")
    parser.add_argument("--output", type=Path, required=True, help="Path to a new output BIN.")
    args = parser.parse_args()
    try:
        original = read_original(args.input, firmware_work.SPECS["V100" + args.mount][2])
        image = build_release(args.mount, original)
        with args.output.open("xb") as output:
            output.write(image)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"SHA-256 {RELEASE_SHA256[args.mount]}")


if __name__ == "__main__":
    main()
