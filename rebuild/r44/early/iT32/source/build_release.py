"""Rebuild the iT32 V1.18 group-ring release from the original Godox image."""

from argparse import ArgumentParser
from hashlib import sha256
from rebuild.build import transform
from pathlib import Path

from build_ring import patch as patch_group_ring
from build_stable import build_release as build_ttl14, read_stock
from build_wheel_peak import patch as patch_high_speed_dial

RELEASE_SHA256 = "650bd8c987cfce6a79eb7f0088b83b3b93836acf2b50442acfac287a933421cb"


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Original Godox V1.18 ZIP or BIN")
    parser.add_argument("--output", type=Path, required=True, help="Path to a new output BIN")
    args = parser.parse_args()
    try:
        base = build_ttl14(read_stock(args.input))
        synced = transform('manual',base)
        dial, _ = patch_high_speed_dial(synced)
        image = patch_group_ring(dial)
        if sha256(image).hexdigest() != RELEASE_SHA256:
            raise ValueError("Group-ring release SHA-256 mismatch")
        with args.output.open("xb") as file:
            file.write(image)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(f"SHA-256 {RELEASE_SHA256}")


if __name__ == "__main__":
    main()
