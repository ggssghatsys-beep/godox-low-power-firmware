"""Build the V100F R5 test10 Fuji hotshoe manual-power test firmware."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path

from capstone import CS_ARCH_ARM, CS_MODE_THUMB, Cs
from keystone import KS_ARCH_ARM, KS_MODE_THUMB, Ks

BASE = 0x08008000
BASELINE_SHA256 = "a5f301681d7814742c4ef0b3d621c5d93f28b932782d83072633de1729118b4e"
WRITEBACK = 0x0801074C
CONTINUE = 0x08010750
STUB_OFFSET = 0xB7F0C
PATCH_END = 0xB8000
ORIGINAL_STORES = bytes.fromhex("18706070")

# B0 single-flash M input has already been capped to 90 by the parser.
# Keep the lamp's extended low-power setting (91 through 100), including
# the fractional steps, until the operator leaves that band on the lamp.
STUB = f"""
    push {{r1, r2}}
    mrs r2, apsr
    ldrb r1, [r3]
    cmp r1, #90
    bls write_power
    cmp r1, #100
    bhi write_power
    mov r0, r1
write_power:
    msr apsr_nzcvq, r2
    pop {{r1, r2}}
    strb r0, [r3]
    strb r0, [r4, #1]
    b.w {CONTINUE:#x}
"""


def assemble(source, address):
    encoding, _ = Ks(KS_ARCH_ARM, KS_MODE_THUMB).asm(source, address)
    return bytes(encoding)


def check_branch(code, address, destination):
    decoded = next(Cs(CS_ARCH_ARM, CS_MODE_THUMB).disasm(code, address))
    if decoded.mnemonic != "b.w" or int(decoded.op_str[1:], 0) != destination:
        raise ValueError(f"Branch at {address:#x} does not target {destination:#x}")


def build(baseline):
    if sha256(baseline).hexdigest() != BASELINE_SHA256:
        raise ValueError("Expected the exact V100F V1.03 R5 test10 BIN")
    offset = WRITEBACK - BASE
    stub_address = BASE + STUB_OFFSET
    stub = assemble(STUB, stub_address)
    branch = assemble(f"b.w {stub_address:#x}", WRITEBACK)
    if len(branch) != 4 or baseline[offset:offset + 4] != ORIGINAL_STORES:
        raise ValueError("Unexpected B0 writeback instructions")
    stub_end = STUB_OFFSET + len(stub)
    if stub_end > PATCH_END or baseline[STUB_OFFSET:stub_end] != b"\xff" * len(stub):
        raise ValueError("No room in the verified V100F application patch area")
    check_branch(branch, WRITEBACK, stub_address)
    check_branch(stub[-4:], stub_address + len(stub) - 4, CONTINUE)

    patched = bytearray(baseline)
    patched[offset:offset + 4] = branch
    patched[STUB_OFFSET:stub_end] = stub
    return bytes(patched)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path, help="Published V100F V1.03 R5 test10 BIN")
    parser.add_argument("output", type=Path, help="Path to a new test BIN")
    args = parser.parse_args()
    try:
        image = build(args.baseline.read_bytes())
        with args.output.open("xb") as file:
            file.write(image)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(sha256(image).hexdigest())


if __name__ == "__main__":
    main()
