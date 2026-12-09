"""Build the Fuji V1.03 single-M full-power writeback test from published test 5."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from struct import unpack
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'source'))
from build_v100f_playback import (
    ARM_PAUSE, ARM_PAUSE_ADDRESS, BASE, BODY_ROLE, CLOCK_MS, CONTINUE,
    DEFAULT_POWER, HOLD_MS, HOOKS, PATCH_END, STATE, STUB_OFFSET, WRITEBACK,
    assemble, check_branch,
)

TEST5 = 'bc91ae6e60ec9851c8aa68d0f0d0fdf8a2cdc0dd5cdc4a4c611da71b51249795'

# Preserve test 5's pause state transitions. Apply the zero-write rule after
# that state machine so a zero command still cancels a stale playback window.
WRITEBACK_SOURCE = f'''
    push {{r1, r2, r5, r6, r7}}
    mrs r7, apsr
    ldrb r1, [r3]
    ldr r2, ={STATE:#x}
    ldrb r6, [r2, #4]
    cbz r6, filter_power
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
filter_power:
    cmp r1, #100
    bhi write_power
    cmp r1, #{DEFAULT_POWER}
    bhi keep_lamp_power
    cbnz r0, write_power
    ldr r6, ={BODY_ROLE:#x}
    ldrb r6, [r6]
    cmp r6, #3
    bne write_power
keep_lamp_power:
    mov r0, r1
write_power:
    msr apsr_nzcvq, r7
    pop {{r1, r2, r5, r6, r7}}
    strb r0, [r3]
    strb r0, [r4, #1]
    b.w {CONTINUE:#x}
'''


def build(image):
    if sha256(image).hexdigest() != TEST5:
        raise ValueError('Expected the published Fuji V100F V1.03 test 5 BIN')
    # Assemble the existing hooks together so they can share the literal pool.
    # The temporary trailer supplies resolved hook addresses. It is not flashed.
    parts = [ARM_PAUSE]
    for address, _, source in HOOKS:
        parts += [f'hook_{address:x}:', WRITEBACK_SOURCE if address == WRITEBACK else source]
    source = '\n'.join(parts)
    literals = sorted(set(re.findall(r'=(0x[0-9a-f]+)', source)))
    for value in literals:
        source = source.replace('=' + value, 'literal_' + value)
    trailer = ['.align 2'] + [f'literal_{value}: .word {value}' for value in literals]
    trailer += [f'.word hook_{address:x}' for address, _, _ in HOOKS]
    blob = assemble('\n'.join([source, *trailer]), ARM_PAUSE_ADDRESS)
    code = blob[:-4 * len(HOOKS)]
    targets = unpack('<' + 'I' * len(HOOKS), blob[len(code):])
    if len(code) > PATCH_END - STUB_OFFSET:
        raise ValueError(f'Fuji application patch area exceeded: {len(code)} bytes')
    result = bytearray(image)
    result[STUB_OFFSET:PATCH_END] = code.ljust(PATCH_END - STUB_OFFSET, b'\xff')
    for (address, _, _), target in zip(HOOKS, targets):
        if not ARM_PAUSE_ADDRESS <= target < ARM_PAUSE_ADDRESS + len(code) or target & 1:
            raise ValueError(f'Invalid hook target {target:#x}')
        branch = assemble(f'b.w {target:#x}', address)
        check_branch(branch, address, target)
        result[address-BASE:address-BASE+4] = branch
    return bytes(result)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('test5', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    result = build(args.test5.read_bytes())
    with args.output.open('xb') as output:
        output.write(result)
    print(sha256(result).hexdigest())
