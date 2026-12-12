"""Link the Nikon foreground power-key dispatcher. All addresses are BIN offsets."""
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory

BASE = 0x08008000
HERE = Path(__file__).resolve().parent
BANK = (0x963AC, 0x9656C)
HOOKS = {
    ".power_release": (0x822C, bytes.fromhex("f08a0c28")),
    ".power_single": (0x8270, bytes.fromhex("01f05cfd")),
    ".power_double": (0x83CE, bytes.fromhex("01f0adfc")),
    ".power_service": (0x39FA4, bytes.fromhex("98f81e00")),
    ".power_route": (0x7BB2C, bytes.fromhex("00f064f8")),
}


def patches(original, clang, zig):
    for name, (at, expected) in HOOKS.items():
        if original[at:at+len(expected)] != expected:
            raise ValueError(f"Unexpected opcode at {at:#x} ({name})")
    with TemporaryDirectory() as temp:
        work = Path(temp)
        script = [
            "native_menu_key = 0x08011d2d;",
            "previous_back = 0x08083bf9;",
            "navigate = 0x0801c295;",
            "native_wait_release = 0x08010231;",
            "native_medium_release = 0x0801023b;",
            "active_screen = 0x08030e35;",
            "delete_obj = 0x0803a28d;",
            "SECTIONS {",
            *(f"{name} {BASE + at:#x} : {{ *({name}) }}" for name, (at, _) in HOOKS.items()),
            f".power {BASE + BANK[0]:#x} : {{ *(.power) }}",
            "/DISCARD/ : { *(.ARM.exidx* .ARM.attributes* .comment* .text) }",
            "}",
        ]
        (work / "power.ld").write_text("\n".join(script))
        subprocess.run([clang, "-target", "thumbv7em-none-eabi", "-mcpu=cortex-m4",
                        "-c", str(HERE / "power.S"), "-o", "power.o"], cwd=work, check=True)
        subprocess.run([zig, "ld.lld", "-T", "power.ld", "-e", "0", "power.o",
                        "-o", "power.elf"], cwd=work, check=True)
        elf = (work / "power.elf").read_bytes()
    table = struct.unpack_from("<I", elf, 32)[0]
    stride, count, strings = struct.unpack_from("<HHH", elf, 46)
    entries = [struct.unpack_from("<10I", elf, table + stride * idx) for idx in range(count)]
    start, size = entries[strings][4:6]
    names = elf[start:start+size]
    result = {}
    for key, kind, flags, address, at, size, *_ in entries:
        if kind != 1 or not flags & 2 or not size:
            continue
        name = names[key:names.index(b"\0", key)].decode()
        offset = address - BASE
        if name == ".power":
            valid = offset == BANK[0] and offset + size <= BANK[1]
        else:
            valid = name in HOOKS and (offset, size) == (HOOKS[name][0], 4)
        if not valid:
            raise ValueError(f"Unexpected ELF section {name} at {offset:#x}, {size} bytes")
        result[name] = offset, elf[at:at+size]
    if set(result) != set(HOOKS) | {".power"}:
        raise ValueError("Missing power sections")
    return result
