"""Compile the supplied effective C and assembly sources and verify linked sections."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent / "compile"


def effective_elf(path):
    data = path.read_bytes()
    if data[:6] != b"\x7fELF\x01\x01":
        raise ValueError(f"{path}: expected little-endian ELF32")
    table, = struct.unpack_from("<I", data, 32)
    stride, count, _ = struct.unpack_from("<3H", data, 46)
    digest = hashlib.sha256()
    for i in range(count):
        _, kind, flags, addr, offset, size, *_ = struct.unpack_from("<10I", data, table + i * stride)
        if size and flags & 2 and kind == 1:
            digest.update(struct.pack("<II", addr, size))
            digest.update(data[offset:offset + size])
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clang", default="clang")
    parser.add_argument("--zig", default="zig")
    parser.add_argument("--stage", choices=("zoom", "lamp", "sync", "nikon"))
    args = parser.parse_args()
    programs = {"clang": args.clang, "zig": args.zig}
    for tool, command in programs.items():
        installed = shutil.which(command)
        if not installed:
            parser.error(f"{tool} executable not found")
        programs[tool] = str(Path(installed).resolve())
    jobs = json.loads((ROOT / "recipes.json").read_text())
    with TemporaryDirectory() as temp:
        for index, job in enumerate(jobs):
            name = job["directory"]
            if args.stage and not name.startswith(args.stage + "-"):
                continue
            work = Path(temp) / f"{index:02d}-{name}"
            shutil.copytree(ROOT / name, work)
            for tool, *flags in job["commands"]:
                subprocess.run([programs[tool], *flags], cwd=work, check=True)
            actual = effective_elf(work / job["output"])
            if actual != job["alloc_sha256"]:
                raise ValueError(f"{name}: allocated ELF sections differ ({actual})")
            print(f"{name}  {actual}")


if __name__ == "__main__":
    main()
