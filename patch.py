from argparse import ArgumentParser
from contextlib import contextmanager
from functools import partial
from hashlib import md5, sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, is_zipfile
import json

import firmware_work as stock
from build_it32_r3 import build as build_it32
from build_other_r3 import V100_VERSIONS, build_v100, build_ad

MODELS = {
    "it32": ("iT32", "iT32_V1.18.bin", build_it32),
    **{f"v100{mount.lower()}": (f"V100{mount}", f"V100{mount}_V{version}.bin", partial(build_v100, f"V100{mount}"))
       for mount, version in V100_VERSIONS.items()},
    "ad200proii": ("AD200", "AD200ProII_V1.05.bin", build_ad),
}


@contextmanager
def original_directory(directory):
    # Builders share the instruction helpers but select model-specific routines.
    fields = ("ROOT","Image","lower_table","change_stride","new_power_step","install_nikon_d_group")
    original = {field: getattr(stock,field) for field in fields}
    stock.ROOT = directory
    try:
        yield
    finally:
        for field, value in original.items():
            setattr(stock,field,value)


def read_original(path, expected):
    if not is_zipfile(path):
        data = path.read_bytes()
        if sha256(data).hexdigest() == expected:
            return data
    else:
        with ZipFile(path) as archive:
            for info in archive.infolist():
                if info.filename.lower().endswith(".bin"):
                    data = archive.read(info)
                    if sha256(data).hexdigest() == expected:
                        return data
    raise ValueError(f"{path} does not contain the expected stock image (SHA-256 {expected})")


def patch(model, input_path, output_dir):
    model_key, filename, builder = MODELS[model]
    expected = stock.SPECS[model_key][2]
    original = read_original(input_path, expected)
    with TemporaryDirectory(prefix="godox-firmware-") as directory:
        work = Path(directory)
        (work / f"{model_key}.bin").write_bytes(original)
        with original_directory(work):
            img = builder()
    binary = bytes(img.data) + b"\xff" * (-len(img.data) % 4)
    if binary[:0x260] != original[:0x260]:
        raise ValueError("The boot/vector prefix changed")
    if model.startswith("v100"):
        if len(binary) != len(original):
            raise ValueError("The V100 image size changed")
        auxiliary_end = len(original.rstrip(b"\xff"))
        if binary[0xf0000:auxiliary_end] != original[0xf0000:auxiliary_end]:
            raise ValueError("The V100 auxiliary image changed")
    if model == "it32":
        if len(binary) != len(original) or binary[0xe1010:] != original[0xe1010:]:
            raise ValueError("The iT32 firmware container changed")
        if binary[0xa0000:0xe1000] != original[0xa0000:0xe1000]:
            raise ValueError("An embedded iT32 accessory image changed")
        if binary[0xe1000:0xe1010] != md5(binary[:0xe1000]).digest():
            raise ValueError("The iT32 image checksum is invalid")
    output_dir.mkdir(parents=True, exist_ok=True)
    extension = output_dir / filename
    extension.write_bytes(binary)
    report = {"model": model, "input_sha256": expected,
              "output_sha256": sha256(binary).hexdigest(),
              "input_bytes": len(original), "output_bytes": len(binary),
              "changes": img.changes}
    (output_dir / "patch-report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(f"{extension}\nSHA-256 {report['output_sha256']}")
    return extension


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=MODELS)
    parser.add_argument("--input", required=True, type=Path, help="Official Godox ZIP or extracted BIN")
    parser.add_argument("--output", required=True, type=Path, help="Separate output directory")
    args = parser.parse_args()
    try:
        patch(args.model,args.input,args.output)
    except (OSError, ValueError) as error:
        parser.error(str(error))
