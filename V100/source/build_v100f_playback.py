"""Build the Fuji-only V100F playback power-hold test firmware."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path

from build_v100f_hotshoe import (
    BASE, BASELINE_SHA256, CONTINUE, ORIGINAL_STORES, PATCH_END, STUB_OFFSET,
    WRITEBACK, assemble, check_branch,
)

# In R5 test10, the LVGL pool ends at CCM+0xFE90. Presets end at CCM+0xFF78;
# the added-group state and E-group cache end at CCM+0xFFB4, and the menu
# starts at CCM+0xFFD0. Use two aligned words in the gap.
STATE = 0x1000FFB8
PHASE = STATE + 4
CLOCK_MS = 0x20000A94
HOLD_MS = 1200
DEFAULT_POWER = 80
BODY_ROLE = 0x2000033C
BODY_MODE = 0x200004C3
BOOT = 0x0800C050
ROLE_RESET = 0x0801FF38
B7_RESET = 0x08019AAC
CONTROL_VALID = 0x080105C2
VALID_B0 = 0x08010712
ARM_PAUSE_ADDRESS = BASE + STUB_OFFSET

ARM_PAUSE = f"""
    ldr r1, ={BODY_ROLE:#x}
    ldrb r0, [r1]
    cmp r0, #3
    bne unarm
    ldrb.w r0, [r1, #{BODY_MODE - BODY_ROLE:#x}]
    and r0, r0, #3
    cmp r0, #1
    beq store_phase
unarm:
    movs r0, #0
store_phase:
    ldr r1, ={PHASE:#x}
    strb r0, [r1]
    bx lr
"""

HOOKS = (
    # An accepted B0 default or a same-value echo below 1/256 starts the bounded window.
    # Keep r0 intact for normal writeback when the window expires.
    (WRITEBACK, ORIGINAL_STORES, f"""
        push {{r1, r2, r5, r6, r7}}
        mrs r7, apsr
        ldrb r1, [r3]
        ldr r2, ={STATE:#x}
        ldrb r6, [r2, #4]
        cbz r6, extended_m
        cmp r0, #{DEFAULT_POWER}
        beq check_lamp
        blo clear_hold
        cmp r0, r1
        bne clear_hold
    check_lamp:
        cmp r1, #{DEFAULT_POWER}
        beq clear_hold
        cmp r1, #100
        bhi clear_hold
        cmp r6, #1
        ldr r6, ={CLOCK_MS:#x}
        ldr r6, [r6]
        bne elapsed
        str r6, [r2]
        movs r5, #2
        strb r5, [r2, #4]
    elapsed:
        ldr r5, [r2]
        subs r6, r6, r5
        cmp.w r6, #{HOLD_MS}
        blo keep_lamp_power
    clear_hold:
        movs r6, #0
        strb r6, [r2, #4]
    extended_m:
        cmp r1, #90
        bls write_power
        cmp r1, #100
        bhi write_power
    keep_lamp_power:
        mov r0, r1
    write_power:
        msr apsr_nzcvq, r7
        pop {{r1, r2, r5, r6, r7}}
        strb r0, [r3]
        strb r0, [r4, #1]
        b.w {CONTINUE:#x}
    """),
    # B7 is a candidate pause marker. Restrict arming to on-camera M.
    (B7_RESET, bytes.fromhex("747786f82440"), f"""
        strb r4, [r6, #0x1d]
        strb.w r4, [r6, #0x24]
        bl {ARM_PAUSE_ADDRESS:#x}
        b.w {B7_RESET + 6:#x}
    """),
    # A falling control-valid edge can also indicate a pause. Repeated
    # invalid frames never arm a new window or extend an existing one.
    (CONTROL_VALID, bytes.fromhex("6a73002a00f02581"), f"""
        ldrb r0, [r5, #0xd]
        strb r2, [r5, #0xd]
        cbnz r2, active
        cbz r0, inactive
        bl {ARM_PAUSE_ADDRESS:#x}
    inactive:
        b.w 0x08010814
    active:
        b.w {CONTROL_VALID + 8:#x}
    """),
    # A valid B0 that leaves single M cancels an armed or running guard.
    (VALID_B0, bytes.fromhex("10f00c0f"), f"""
        push {{r1, r2}}
        tst.w r0, #0xc
        bne leave_m
        ldrb r1, [r5, #7]
        cmp r1, #1
        beq mode_done
    leave_m:
        ldr r1, ={PHASE:#x}
        movs r2, #0
        strb r2, [r1]
    mode_done:
        pop {{r1, r2}}
        tst.w r0, #0xc
        b.w {VALID_B0 + 4:#x}
    """),
    (BOOT, bytes.fromhex("2de9f00f"), f"""
        push.w {{r4, r5, r6, r7, r8, sb, sl, fp}}
        ldr r0, ={PHASE:#x}
        mov.w r5, #0
        strb r5, [r0]
        b.w {BOOT + 4:#x}
    """),
    (ROLE_RESET, bytes.fromhex("ff200870"), f"""
        ldr r2, ={PHASE:#x}
        movs r0, #0
        strb r0, [r2]
        movs r0, #0xff
        strb r0, [r1]
        b.w {ROLE_RESET + 4:#x}
    """),
)


def patch_plan(baseline):
    if sha256(baseline).hexdigest() != BASELINE_SHA256:
        raise ValueError("Expected the exact Fuji V100F V1.03 R5 test10 BIN")

    arm_pause = assemble(ARM_PAUSE, ARM_PAUSE_ADDRESS)
    offset = STUB_OFFSET + len(arm_pause)
    if offset > PATCH_END or baseline[STUB_OFFSET:offset] != b"\xff" * len(arm_pause):
        raise ValueError("Insufficient verified application patch space")
    yield STUB_OFFSET, arm_pause
    for address, original, source in HOOKS:
        entry = address - BASE
        if baseline[entry:entry + len(original)] != original:
            raise ValueError(f"Unexpected instructions at {address:#x}")

        # Keystone can put aligned literal words at the end of each stub.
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
        yield entry, branch + b"\x00\xbf" * ((len(original) - len(branch)) // 2)
        yield offset, stub
        offset = end


def build(baseline):
    patched = bytearray(baseline)
    for offset, data in patch_plan(baseline):
        patched[offset:offset + len(data)] = data
    return bytes(patched)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path, help="Original V100F V1.03 R5 test10 BIN")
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
