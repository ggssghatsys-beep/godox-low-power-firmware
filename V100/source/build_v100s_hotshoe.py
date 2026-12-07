"""Build the Sony V100S hotshoe power-compatibility test firmware."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path

from build_v100f_hotshoe import BASE, PATCH_END, STUB_OFFSET, assemble, check_branch

BASELINE_SHA256 = "e822e4108ecf8ce99341c16334aeb591b54b37f2dcf2f2bd76e9dc957231da67"
REPORT = 0x0801919E
WRITEBACK = 0x08010702
POWER = 0x20000520
SHOE_LIMIT = 90

HOOKS = (
    # The native dispatcher has already selected on-camera, single M.
    # Only change the serialized value. Native checksum generation follows.
    (REPORT, bytes.fromhex("012804bf"), f"""
        cmp r0, #1
        beq report_m
        b.w 0x080191b6
    report_m:
        ldr r0, ={POWER:#x}
        ldrb r0, [r0]
        cmp r0, #100
        bhi serialize_m
        cmp r0, #{SHOE_LIMIT}
        it hi
        movhi r0, #{SHOE_LIMIT}
    serialize_m:
        b.w 0x080191b2
    """),
    # The capped value is ambiguous on the wire. While operating below
    # 1/512, keep the exact lamp setting on this one on-camera writeback.
    (WRITEBACK, bytes.fromhex("187083e0"), f"""
        push {{r1, r2}}
        mrs r2, apsr
        cmp r0, #{SHOE_LIMIT}
        bne write_power
        ldr r1, =0x2000038c
        ldrb r1, [r1]
        cbnz r1, write_power
        ldrb r1, [r3]
        cmp r1, #{SHOE_LIMIT}
        bls write_power
        cmp r1, #100
        bls finish_write
    write_power:
        strb r0, [r3]
    finish_write:
        msr apsr_nzcvq, r2
        pop {{r1, r2}}
        b.w 0x0801080e
    """),
)


def patch_plan(baseline):
    if sha256(baseline).hexdigest() != BASELINE_SHA256:
        raise ValueError("Expected the exact Sony V100S V1.06 R5 test10 BIN")
    offset = STUB_OFFSET
    for address, original, source in HOOKS:
        entry = address - BASE
        if baseline[entry:entry + 4] != original:
            raise ValueError(f"Unexpected instructions at {address:#x}")
        offset = (offset + 3) & ~3
        target = BASE + offset
        stub = assemble(source, target)
        end = offset + len(stub)
        if end > PATCH_END or baseline[offset:end] != b"\xff" * len(stub):
            raise ValueError("Insufficient verified application patch space")
        branch = assemble(f"b.w {target:#x}", address)
        if len(branch) != 4:
            raise ValueError(f"Unexpected branch size at {address:#x}")
        check_branch(branch, address, target)
        yield entry, branch
        yield offset, stub
        offset = end


def build(baseline):
    patched = bytearray(baseline)
    for offset, data in patch_plan(baseline):
        patched[offset:offset + len(data)] = data
    return bytes(patched)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path, help="Original V100S V1.06 R5 test10 BIN")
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
