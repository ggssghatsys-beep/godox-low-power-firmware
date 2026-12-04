"""Persist the twelve expanded iT32 sender groups alongside stock settings.

The stock journal uses 25 consecutive 80-byte snapshots at 0x0800b800.
The sidecar lives immediately before it in the same erased settings sector.
The stock writer, sector erase policy, and 80-byte records remain compatible.
"""

BASE = 0x0800C000
NATIVE_JOURNAL = 0x0800B800
COMP_JOURNAL = 0x0800B600
RAM_PAIRS = 0x1000FFA0
NATIVE_IDX_ADDR = 0x2000081E
NATIVE_SHADOW = 0x200011A8

HOOK_CMP = 0x0801FF26
HOOK_CMP_SAME = 0x0801FF48
HOOK_CMP_DIFF = 0x0801FF2A

HOOK_WRITE = 0x0802A268
HOOK_WRITE_RET = 0x0802A26C
FN_FLASH_LOCK = 0x08019DA8
FN_FLASH_PROG = 0x08019DBC

HOOK_RESTORE = 0x08023A18
HOOK_RESTORE_RET = 0x08023A1C
FN_STOCK_RESTORE = 0x080407BC

HOOK_RESET = 0x08015144
HOOK_RESET_CONT = 0x08015148
HOOK_RESTORE_D = 0x08023F92
HOOK_RESTORE_D_CONT = 0x08023F96

FNV_SEED = 0x811C9DC5 ^ 0x49543332


ASM_SOURCE = f"""
    .cpu cortex-m4
    b.w hook_cmp
    b.w hook_write
    b.w hook_restore
    b.w hook_reset
    b.w restore_added_d

/* Helper: pack 12 RAM pairs (0x{RAM_PAIRS:08x}) into 12 bytes at r0.
 * Returns r0 = 1 if all 12 bytes == 0x46 (default OFF/70), else 0.
 * Clobbers r1-r3, r12.
 */
pack_ram:
    push {{r4, lr}}
    mov r4, r0
    ldr r1, =0x{RAM_PAIRS:08x}
    movs r2, #12
    movs r3, #1
pack_loop:
    ldrb r12, [r1], #1
    ldrb r0, [r1], #1
    cmp r12, #1
    beq pack_chk_pwr
    cmp r12, #2
    beq pack_chk_pwr
    movs r0, #70
    b pack_store
pack_chk_pwr:
    cmp r0, #100
    bls pack_apply_mode
    movs r0, #70
pack_apply_mode:
    cmp r12, #1
    bne pack_store
    orr r0, r0, #0x80
pack_store:
    cmp r0, #0x46
    beq pack_is_def
    movs r3, #0
pack_is_def:
    strb r0, [r4], #1
    subs r2, r2, #1
    bne pack_loop
    mov r0, r3
    pop {{r4, pc}}

/* Helper: FNV-1a over 80 bytes at r0 + 12 bytes at r1.
 * Returns tag in r0 (remapping 0xffffffff -> 0xfffffffe).
 * Clobbers r1-r3, r12.
 */
calc_tag:
    push {{r4, r5, lr}}
    ldr r2, =0x{FNV_SEED:08x}
    ldr r3, =0x01000193
    movs r4, #80
fnv_native:
    ldrb r5, [r0], #1
    eor r2, r2, r5
    mul r2, r2, r3
    subs r4, r4, #1
    bne fnv_native
    movs r4, #12
fnv_comp:
    ldrb r5, [r1], #1
    eor r2, r2, r5
    mul r2, r2, r3
    subs r4, r4, #1
    bne fnv_comp
    mvn r4, #0
    cmp r2, r4
    bne fnv_done
    sub r2, r2, #1
fnv_done:
    mov r0, r2
    pop {{r4, r5, pc}}

/* Helper: set all 12 RAM pairs at 0x{RAM_PAIRS:08x} to OFF/70 (0x4602).
 * Clobbers r0-r2.
 */
default_ram_pairs:
    ldr r0, =0x{RAM_PAIRS:08x}
    ldr r1, =0x46024602
    movs r2, #6
def_loop:
    str r1, [r0], #4
    subs r2, r2, #1
    bne def_loop
    bx lr

/* 1. Periodic comparison hook at 0x{HOOK_CMP:08x} */
hook_cmp:
    cmp r3, #1
    bne cmp_check_sidecar
    b.w 0x{HOOK_CMP_DIFF:08x}

cmp_check_sidecar:
    push {{r4-r7, lr}}
    sub sp, sp, #20
    mov r0, sp
    bl pack_ram
    mov r5, r0

    ldrb r6, [r4, #2]
    cmp r6, #25
    bhs cmp_missing

    movs r0, #16
    mul r0, r6, r0
    ldr r7, =0x{COMP_JOURNAL:08x}
    add r7, r7, r0

    ldr r0, [r7, #12]
    mvn r1, #0
    cmp r0, r1
    beq cmp_missing

    movs r0, #80
    mul r0, r6, r0
    ldr r1, =0x{NATIVE_JOURNAL:08x}
    add r0, r1, r0
    mov r1, r7
    bl calc_tag
    ldr r1, [r7, #12]
    cmp r0, r1
    bne cmp_missing

    mov r0, sp
    mov r1, r7
    movs r2, #3
cmp_words:
    ldr r3, [r0], #4
    ldr r4, [r1], #4
    cmp r3, r4
    bne cmp_trigger_write
    subs r2, r2, #1
    bne cmp_words

cmp_no_write:
    add sp, sp, #20
    pop {{r4-r7, lr}}
    b.w 0x{HOOK_CMP_SAME:08x}

cmp_missing:
    cmp r5, #1
    beq cmp_no_write

cmp_trigger_write:
    add sp, sp, #20
    pop {{r4-r7, lr}}
    b.w 0x{HOOK_CMP_DIFF:08x}

/* 2. Flash writer hook at 0x{HOOK_WRITE:08x} */
hook_write:
    push {{r0-r4, r9, r10, lr}}
    sub sp, sp, #16

    ldr r0, [r5, #8]
    sub r0, r0, #80
    ldr r1, =0x{NATIVE_JOURNAL:08x}
    cmp r0, r1
    blo write_skip
    sub r2, r0, r1
    movs r3, #80
    udiv r4, r2, r3
    mul r3, r4, r3
    cmp r2, r3
    bne write_skip
    cmp r4, #25
    bhs write_skip

    mov r9, r0
    mov r10, r4

    mov r1, r7
    movs r2, #20
write_chk_native:
    ldr r3, [r0], #4
    ldr r4, [r1], #4
    cmp r3, r4
    bne write_skip
    subs r2, r2, #1
    bne write_chk_native

    movs r0, #16
    mul r0, r10, r0
    ldr r1, =0x{COMP_JOURNAL:08x}
    add r10, r1, r0

    mov r0, r10
    mvn r1, #0
    movs r2, #4
write_chk_erased:
    ldr r3, [r0], #4
    cmp r3, r1
    bne write_skip
    subs r2, r2, #1
    bne write_chk_erased

    mov r0, sp
    bl pack_ram

    mov r0, r9
    mov r1, sp
    bl calc_tag
    str r0, [sp, #12]

    movs r4, #0
write_prog_loop:
    str r8, [r6]
    movs r0, #2
    add r1, r10, r4
    ldr r2, [sp, r4]
    movs r3, #0
    bl 0x{FN_FLASH_PROG:08x}
    cbnz r0, write_skip
    adds r4, r4, #4
    cmp r4, #16
    bne write_prog_loop

write_skip:
    bl 0x{FN_FLASH_LOCK:08x}
    add sp, sp, #16
    pop {{r0-r4, r9, r10, lr}}
    b.w 0x{HOOK_WRITE_RET:08x}

/* 3. Stock restore hook at 0x{HOOK_RESTORE:08x} */
hook_restore:
    push {{r4-r8, lr}}
    bl 0x{FN_STOCK_RESTORE:08x}
    bl default_ram_pairs

    ldr r0, =0x{NATIVE_IDX_ADDR:08x}
    ldrb r4, [r0]
    cmp r4, #25
    bhs restore_done

    movs r0, #16
    mul r0, r4, r0
    ldr r5, =0x{COMP_JOURNAL:08x}
    add r5, r5, r0

    ldr r0, [r5, #12]
    mvn r1, #0
    cmp r0, r1
    beq restore_done

    mov r0, r5
    movs r1, #12
restore_chk_struct:
    ldrb r2, [r0], #1
    and r2, r2, #0x7f
    cmp r2, #100
    bhi restore_done
    subs r1, r1, #1
    bne restore_chk_struct

    ldr r0, =0x{NATIVE_SHADOW:08x}
    mov r1, r5
    bl calc_tag
    ldr r1, [r5, #12]
    cmp r0, r1
    bne restore_done

    ldr r0, =0x{RAM_PAIRS:08x}
    mov r1, r5
    movs r2, #12
restore_apply:
    ldrb r3, [r1], #1
    tst r3, #0x80
    beq restore_off
    movs r4, #1
    b restore_store
restore_off:
    movs r4, #2
restore_store:
    and r3, r3, #0x7f
    strb r4, [r0], #1
    strb r3, [r0], #1
    subs r2, r2, #1
    bne restore_apply

restore_done:
    pop.w {{r4-r8, lr}}
    b.w 0x{HOOK_RESTORE_RET:08x}

/* 4. Factory reset hook at 0x{HOOK_RESET:08x} */
hook_reset:
    push {{r3, lr}}
    bl default_ram_pairs
    pop.w {{r3, lr}}
    push.w {{r4-r11, lr}}
    b.w 0x{HOOK_RESET_CONT:08x}

/* The native startup code can turn its active wireless group off. On
 * non-Canon mounts only, restore the added D's M/OFF from the stock record. */
restore_added_d:
    push {{r1, r2}}
    ldr r0, =0x200000bc
    ldrb r0, [r0]
    cmp r0, #2
    blo finish_restore_d
    cmp r0, #7
    bhi finish_restore_d
    cmp r0, #6
    beq finish_restore_d
    ldr r0, =0x{NATIVE_SHADOW:08x}
    ldrb r1, [r0]
    cmp r1, #0x5a
    bne finish_restore_d
    ldrb r1, [r0,#0x23]
    cmp r1, #1
    it ne
    movne r1, #2
    ldr r2, =0x20000afe
    strb r1, [r2]
finish_restore_d:
    ldr r0, =0x2000010a
    strb r5, [r0]
    pop {{r1, r2}}
    b.w 0x{HOOK_RESTORE_D_CONT:08x}
"""


def patch_sender_memory(img):
    hooks = (
        (HOOK_CMP, "cmp", "r3, #1", "Compare the saved settings and expanded sender groups"),
        (HOOK_WRITE, "bl", f"#{FN_FLASH_LOCK:#x}", "Save the expanded sender groups before locking flash"),
        (HOOK_RESTORE, "bl", f"#{FN_STOCK_RESTORE:#x}", "Restore the saved expanded sender groups on boot"),
        (HOOK_RESET, "push.w", "{r4, r5, r6, r7, r8, sb, sl, fp, lr}", "Reset the expanded sender groups with factory settings"),
        (HOOK_RESTORE_D, "ldr", "r0, [pc, #0x84]", "Restore the added D after native group initialization"),
    )
    assert img.base == BASE
    branch = img.instruction(HOOK_CMP + 2 - BASE)
    assert (branch.mnemonic, branch.op_str) == ("bne", f"#{HOOK_CMP_SAME:#x}")
    reset_d_tail = img.instruction(HOOK_RESTORE_D + 2 - BASE)
    assert (reset_d_tail.mnemonic, reset_d_tail.op_str) == ("strb", "r5, [r0]")
    for address, mnemonic, operands, _ in hooks:
        ins = img.instruction(address - BASE)
        assert (ins.mnemonic, ins.op_str) == (mnemonic, operands), ins

    start = img.inject(ASM_SOURCE, "iT32 sender settings journal extension")
    for index, (address, _, _, description) in enumerate(hooks):
        img.jump(address - BASE, start + index * 4, description)
