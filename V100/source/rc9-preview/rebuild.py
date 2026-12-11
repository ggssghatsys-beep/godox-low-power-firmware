"""Rebuild the five published images from the pinned public V100 bases."""

import argparse
import binascii
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def digest(data):
    return sha256(data).hexdigest()


def apply(base, record):
    if len(base) != record["size"] or digest(base) != record["parent_sha256"]:
        raise ValueError(f"{record['file']}: wrong base image")
    image = bytearray(base)
    previous_end = 0
    for entry in record["edits"]:
        start = entry["offset"]
        replacement = binascii.unhexlify(entry["after"])
        end = start + len(replacement)
        if not previous_end <= start < end <= len(image):
            raise ValueError(f"{record['file']}: invalid edit range {start:#x}–{end:#x}")
        if digest(base[start:end]) != entry["before_sha256"]:
            raise ValueError(f"{record['file']}: original bytes differ at {start:#x}")
        image[start:end] = replacement
        previous_end = end
    if digest(image) != record["sha256"]:
        raise ValueError(f"{record['file']}: rebuilt SHA-256 differs")
    return bytes(image)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-dir", type=Path, required=True, help="V100 directory from the pinned base commit")
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.base_dir.resolve() == args.out_dir.resolve():
        parser.error("choose an output directory separate from the original firmware")
    manifest = json.loads((HERE / "release.json").read_text())
    images = {}
    for mount in manifest["mounts"]:
        record = json.loads((HERE / "patches" / f"{mount}.json").read_text())
        name = record["file"]
        if Path(name).name != name or record["sha256"] != manifest["mounts"][mount]["sha256"]:
            raise ValueError(f"{mount}: release manifest and patch disagree")
        images[name] = (apply((args.base_dir / name).read_bytes(), record), record["sha256"])
    args.out_dir.mkdir(parents=True, exist_ok=True)
    checksums = []
    for name, (data, expected) in sorted(images.items()):
        (args.out_dir / name).write_bytes(data)
        line = f"{expected}  {name}"
        print(line)
        checksums.append(line)
    (args.out_dir / "SHA256SUMS.txt").write_text("\n".join(checksums) + "\n")


if __name__ == "__main__":
    main()
