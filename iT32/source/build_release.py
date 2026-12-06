"""Rebuild the iT32 V1.18 group-ring release from the original Godox image."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

from build_ring import patch as patch_group_ring
from build_stable import build_release as build_ttl14, read_stock
from build_wheel_peak import patch as patch_high_speed_dial

RELEASE_SHA256 = "650bd8c987cfce6a79eb7f0088b83b3b93836acf2b50442acfac287a933421cb"


def apply_manual_sync_delta(image):
    delta_path = Path(__file__).with_name("x3pro_manual_sync_delta.json")
    delta = json.loads(delta_path.read_text(encoding="utf-8"))
    if sha256(image).hexdigest() != delta["input_sha256"]:
        raise ValueError("X3Pro manual-sync delta input SHA-256 mismatch")
    patched = bytearray(image)
    for address, payload in delta["writes"]:
        offset = int(address, 16)
        patch = bytes.fromhex(payload)
        patched[offset:offset + len(patch)] = patch
    if sha256(patched).hexdigest() != delta["output_sha256"]:
        raise ValueError("X3Pro manual-sync delta output SHA-256 mismatch")
    return bytes(patched)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Original Godox V1.18 ZIP or BIN")
    parser.add_argument("--output", type=Path, required=True, help="Path to a new output BIN")
    args = parser.parse_args()
    try:
        base = build_ttl14(read_stock(args.input))
        synced = apply_manual_sync_delta(base)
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
