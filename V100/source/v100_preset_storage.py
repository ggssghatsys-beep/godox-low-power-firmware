"""Persistent 2-page recyclable Flash journal for V100 R5 8-slot presets.

Uses two independent 4 KiB GD32F4xx Flash pages at 0x081FD000 and 0x081FE000
(above all G3 payloads < 0x08100000 and separate from native settings at
0x081FF000). Requires 2048 KiB density at 0x1FFF7A20[31:16] and refuses
erase/write if either page contains foreign (non-blank, non-V1P1) data.
"""

FLASH_DENSITY_ADDR = 0x1FFF7A20
FLASH_DENSITY_KIB = 2048

PAGE_A = 0x081FD000
PAGE_B = 0x081FE000
RECORD_SIZE = 0x100
SLOTS_PER_PAGE = 16

MAGIC = 0x56315031   # "V1P1"
COMMIT = 0x434F4D54  # "COMT"

# Native Flash lock addresses per mount; related routines sit at fixed offsets.
NATIVE_FLASH_LOCK = {
    "C": 0x0802AECC,
    "N": 0x0802A6FC,
    "S": 0x0802B098,
    "F": 0x0802B030,
    "O": 0x0802A534,
}


def install_v100_preset_storage(img, mount, state_addr):
    """Inject compact 2-page recyclable Flash storage for V100 presets.

    Returns the file offset of a 2-entry jump table:
      +0: load() -> r0 = 0 on success/empty, non-zero on density/foreign error
      +2: save() -> r0 = 0 on success, non-zero on error
    """
    lock = NATIVE_FLASH_LOCK[str(mount).upper()]
    clear_sr = lock - 0x0C
    page_erase = lock + 0x10
    unlock = lock + 0xD0
    program_word = lock + 0xF8

    return img.inject(
        f"""
        .syntax unified
        .thumb

    storage_entry:
        b.n storage_load
        b.n storage_save

    check_density:
        ldr r0, ={FLASH_DENSITY_ADDR:#x}
        ldr r0, [r0]
        lsrs r0, r0, #16
        ldr r1, ={FLASH_DENSITY_KIB}
        cmp r0, r1
        ite eq
        moveq r0, #0
        movne r0, #1
        bx lr

    @ r0 = ptr, r1 = byte_count -> r0 = fnv1a_32
    fnv1a:
        ldr r2, =0x811c9dc5
        ldr r3, =0x01000193
    fnv_loop:
        cbz r1, fnv_done
        ldrb ip, [r0], #1
        eors r2, r2, ip
        muls r2, r3, r2
        subs r1, r1, #1
        b fnv_loop
    fnv_done:
        mov r0, r2
        bx lr

    @ r0 = slot_addr -> r0 = 1 if all 64 words are 0xFFFFFFFF, else 0
    is_slot_blank:
        movs r1, #64
        mvn r2, #0
    blank_loop:
        ldr r3, [r0], #4
        cmp r3, r2
        bne blank_no
        subs r1, r1, #1
        bne blank_loop
        movs r0, #1
        bx lr
    blank_no:
        movs r0, #0
        bx lr

    @ r0 = page_addr -> r0 = 1 if all 16 slots are blank, else 0
    is_page_blank:
        push {{r4-r5, lr}}
        mov r4, r0
        movs r5, #{SLOTS_PER_PAGE}
    ipb_loop:
        mov r0, r4
        bl is_slot_blank
        cbz r0, ipb_no
        add r4, r4, #{RECORD_SIZE}
        subs r5, r5, #1
        bne ipb_loop
        movs r0, #1
        pop {{r4-r5, pc}}
    ipb_no:
        movs r0, #0
        pop {{r4-r5, pc}}

    @ Scan both pages. Returns:
    @   r0 = 0 if both pages are owned/blank, 1 if foreign data found
    @   r1 = best_gen (0 if none)
    @   r2 = best_slot_addr (0 if none)
    scan_pages:
        push {{r4-r9, lr}}
        movs r4, #0                 @ best_gen
        movs r5, #0                 @ best_slot
        ldr r6, ={PAGE_A:#x}        @ cur_slot
        movs r7, #32                @ 32 slots total
        ldr r8, ={MAGIC:#x}
        ldr r9, ={COMMIT:#x}
    scan_loop:
        ldr r0, [r6, #0]
        mvn r1, #0
        cmp r0, r1
        bne scan_check_magic
        mov r0, r6
        bl is_slot_blank
        cmp r0, #0
        beq scan_foreign
        b scan_next
    scan_check_magic:
        cmp r0, r8
        bne scan_foreign
        ldr r0, [r6, #0xfc]
        cmp r0, r9
        bne scan_next               @ incomplete record, ignore
        mov r0, r6
        movs r1, #0xf8
        bl fnv1a
        ldr r1, [r6, #0xf8]
        cmp r0, r1
        bne scan_next               @ bad crc, ignore
        ldr r0, [r6, #4]            @ gen
        cmp r0, r4
        bls scan_next
        mov r4, r0
        mov r5, r6
    scan_next:
        add r6, r6, #{RECORD_SIZE}
        subs r7, r7, #1
        bne scan_loop
        movs r0, #0
        mov r1, r4
        mov r2, r5
        pop {{r4-r9, pc}}
    scan_foreign:
        movs r0, #1
        movs r1, #0
        movs r2, #0
        pop {{r4-r9, pc}}

    storage_load:
        push {{r4-r6, lr}}
        bl check_density
        cbnz r0, load_err
        bl scan_pages
        cbnz r0, load_err
        ldr r4, ={state_addr:#x}
        cbz r2, load_empty          @ no valid record yet
        ldrb r0, [r2, #12]          @ occupancy at +0x08 + 4
        strb r0, [r4, #4]
        adds r4, r4, #8             @ dst = state + 8
        adds r5, r2, #16            @ src = slot + 0x08 + 8
        movs r6, #56                @ 224 bytes = 56 words
    load_copy:
        ldr r0, [r5], #4
        str r0, [r4], #4
        subs r6, r6, #1
        bne load_copy
        b load_ok
    load_empty:
        movs r0, #0
        strb r0, [r4, #4]           @ zero occupancy, preserve UI [0..3]
        adds r4, r4, #8
        movs r6, #56
    load_zero:
        str r0, [r4], #4
        subs r6, r6, #1
        bne load_zero
    load_ok:
        movs r0, #0
        pop {{r4-r6, pc}}
    load_err:
        movs r0, #1
        pop {{r4-r6, pc}}

    @ r0 = page_addr -> r0 = first blank slot_addr, or 0 if full
    find_blank_on_page:
        push {{r4-r5, lr}}
        mov r4, r0
        movs r5, #{SLOTS_PER_PAGE}
    fb_loop:
        mov r0, r4
        bl is_slot_blank
        cbnz r0, fb_found
        add r4, r4, #{RECORD_SIZE}
        subs r5, r5, #1
        bne fb_loop
        movs r0, #0
        pop {{r4-r5, pc}}
    fb_found:
        mov r0, r4
        pop {{r4-r5, pc}}

    @ r0 = addr, r1 = word -> r0 = 0 on success
    prog_and_verify:
        push {{r4-r6, lr}}
        mov r4, r0
        mov r5, r1
        bl {program_word:#x}
        cbnz r0, pv_fail
        ldr r0, [r4]
        cmp r0, r5
        bne pv_fail
        movs r0, #0
        pop {{r4-r6, pc}}
    pv_fail:
        movs r0, #1
        pop {{r4-r6, pc}}

    storage_save:
        push {{r4-r10, lr}}
        bl check_density
        cmp r0, #0
        bne save_fail
        bl scan_pages
        cmp r0, #0
        bne save_fail
        mov r4, r1                  @ r4 = best_gen
        mov r5, r2                  @ r5 = best_slot
        ldr r6, ={PAGE_A:#x}        @ active_page = PAGE_A
        cbz r5, have_active
        ldr r0, ={PAGE_B:#x}
        cmp r5, r0
        blo have_active
        mov r6, r0                  @ active_page = PAGE_B
    have_active:
        mov r0, r6
        bl find_blank_on_page
        mov r7, r0                  @ r7 = target_slot
        cbnz r7, do_program

        @ Active page full: switch to inactive page and erase only if not blank
        ldr r0, ={PAGE_A:#x}
        cmp r6, r0
        it eq
        ldreq r0, ={PAGE_B:#x}
        mov r7, r0                  @ target_slot = slot 0 of inactive page
        bl is_page_blank
        cbnz r0, do_program
        bl {unlock:#x}
        movs r0, #0xd3
        bl {clear_sr:#x}
        mov r0, r7
        bl {page_erase:#x}
        mov r8, r0
        bl {lock:#x}
        cmp r8, #0
        bne save_fail

    do_program:
        bl {unlock:#x}
        movs r0, #0xd3
        bl {clear_sr:#x}

        @ Program magic (+0x00) and gen (+0x04)
        mov r0, r7
        ldr r1, ={MAGIC:#x}
        bl prog_and_verify
        cbnz r0, prog_fail_lock

        adds r0, r7, #4
        adds r1, r4, #1
        bl prog_and_verify
        cbnz r0, prog_fail_lock

        @ Program 232-byte STATE (+0x08 .. +0xF0, 58 words)
        ldr r8, ={state_addr:#x}
        adds r9, r7, #8
        movs r10, #58
    prog_state_loop:
        mov r0, r9
        ldr r1, [r8], #4
        bl prog_and_verify
        cbnz r0, prog_fail_lock
        adds r9, r9, #4
        subs r10, r10, #1
        bne prog_state_loop

        @ Compute FNV-1a over 248 bytes [r7 .. r7+0xF8) and program at +0xF8
        mov r0, r7
        movs r1, #0xf8
        bl fnv1a
        mov r1, r0
        adds r0, r7, #0xf8
        bl prog_and_verify
        cbnz r0, prog_fail_lock

        @ Program COMMIT last (+0xFC)
        adds r0, r7, #0xfc
        ldr r1, ={COMMIT:#x}
        bl prog_and_verify
        cbnz r0, prog_fail_lock

        bl {lock:#x}
        movs r0, #0
        pop {{r4-r10, pc}}

    prog_fail_lock:
        bl {lock:#x}
    save_fail:
        movs r0, #1
        pop {{r4-r10, pc}}
    .ltorg
    """,
        "V100 R5 2-page recyclable Flash preset storage",
    )
