"""Godox V100 R5 8-slot preset firmware encoder with persistent Flash storage."""

from v100_all_shoot import ACTIVE
from v100_sender_e import SENDER_ALL_SHOOT


STATE = 0x1000FE90
# Header:
#   +0: slot (0..7)
#   +1: confirmation pending (0/1)
#   +2: reserved
#   +3: pending sync (0/1)
#   +4: occupancy bitmap
#   +5: loaded flag (0/1)
#   +6: storage unavailable flag (0/1)
# Eight 28-byte records: six modes, six powers, five FEC values, 11 packed groups.
NATIVE_FEC = {
    "C": 0x2000053E, "N": 0x200004FF, "S": 0x20000540,
    "F": 0x200004EF, "O": 0x20000539,
}
HIGH_MODE_TABLE = 0x1000FF88
HIGH_POWER_TABLE = 0x1000FF98


def install_v100_presets(img, mount, sender, fec, sync, storage):
    """Assemble and inject the compact V100 R5 8-slot preset handler."""
    mount_upper = str(mount).upper()
    is_canon = mount_upper == "C"
    native_count = 5 if is_canon else 6
    ttl_start = 0 if is_canon else 1
    enable_offset = 0x42 if mount_upper in ("C", "S") else 0x40
    storage_load = img.addr(storage)
    storage_save = img.addr(storage + 2)

    source = f"""
        push {{r4, r5, r6, r7, r8, r9, r10, lr}}
        ldr r4, ={STATE:#x}
        ldrb r1, [r4, #5]
        cmp r1, #0
        bne already_loaded
        push {{r0, r1}}
        bl {storage_load}
        cmp r0, #0
        beq load_ok_flag
        movs r1, #1
        strb r1, [r4, #6]
    load_ok_flag:
        movs r1, #1
        strb r1, [r4, #5]
        pop {{r0, r1}}
    already_loaded:
        movs r8, #0                 @ storage error flag
        ldrb r5, [r4, #0]
        and r5, r5, #7

        cmp r0, #0
        bne check_cancel
        adds r5, r5, #1
        and r5, r5, #7
        strb r5, [r4, #0]
        movs r1, #0
        strb r1, [r4, #1]
        b ret_status

    check_cancel:
        movs r1, #28
        muls r1, r5, r1
        adds r6, r4, r1
        adds r6, #8
        movs r7, #1
        lsls r7, r7, r5

        cmp r0, #4
        bne check_query
        movs r1, #0
        strb r1, [r4, #1]
        b ret_status

    check_query:
        cmp r0, #3
        beq ret_status

        cmp r0, #5
        bne check_clear
        ldrb r1, [r4, #3]
        cmp r1, #0
        beq ret_status
        b do_sync

    check_clear:
        cmp r0, #6
        bne check_apply
        movs r1, #0
        strb r1, [r4, #1]
        ldrb r2, [r4, #4]
        tst r2, r7
        beq ret_status              @ empty Del: do not write Flash
        ldrb r3, [r4, #6]
        cmp r3, #0
        bne storage_err             @ storage unavailable: disable Del
        bics r2, r2, r7
        strb r2, [r4, #4]
        mov r2, r6
        movs r3, #7
    clear_loop:
        str r1, [r2], #4
        subs r3, r3, #1
        bne clear_loop
        b commit_storage

    check_apply:
        cmp r0, #7
        bne check_load
        movs r7, #0
        adr.w r6, clear_record
        b load_or_clear
    check_load:
        cmp r0, #1
        bne check_save
    load_or_clear:
        movs r1, #0
        strb r1, [r4, #1]
        cbz r7, apply_record
        ldrb r1, [r4, #4]
        tst r1, r7
        beq ret_status

    apply_record:
        ldr r5, ={sender.group_mode:#x}
        add.w r9, r5, #{sender.group_power - sender.group_mode}
        ldr r10, ={fec:#x}
        movs r2, #0
    apply_native_loop:
        ldrb r0, [r6, r2]
        strb r0, [r5, r2]
        add r3, r6, #6
        ldrb r1, [r3, r2]
        strb r1, [r9, r2]
        cmp r2, #5
        bhs apply_skip_en_fec
        cmp r0, #2
        ite eq
        moveq r0, #0
        movne r0, #1
        add r3, r5, #{enable_offset:#x}
        strb r0, [r3, r2]
        add r3, r6, #12
        ldrb r0, [r3, r2]
        strb r0, [r10, r2]
    apply_skip_en_fec:
        adds r2, r2, #1
        cmp r2, #{native_count}
        blo apply_native_loop

        ldr r5, ={HIGH_MODE_TABLE:#x}
        add.w r9, r5, #{HIGH_POWER_TABLE - HIGH_MODE_TABLE}
        movs r2, #0
    apply_high_loop:
        add r3, r6, #17
        ldrb r0, [r3, r2]
        and r1, r0, #0x7f
        tst r0, #0x80
        ite ne
        movne r0, #1
        moveq r0, #2
        strb r0, [r5, r2]
        strb r1, [r9, r2]
        adds r2, r2, #1
        cmp r2, #11
        blo apply_high_loop

        movs r8, #0
        @ Clear updates RAM in the button event. Let the normal Sender
        @ loop send the changed groups without blocking LVGL on a full sync.
        cbz r7, defer_sync
        ldr r3, ={SENDER_ALL_SHOOT:#x}
        ldr r0, [r3, #0]
        ldr r1, ={ACTIVE:#x}
        cmp r0, r1
        bne do_sync

        ldr r3, ={sender.group_mode:#x}
        movs r2, #{ttl_start}
    ttl_check_loop:
        ldrb r0, [r3, r2]
        cmp r0, #0
        beq do_sync
        adds r2, r2, #1
        cmp r2, #5
        blo ttl_check_loop

    defer_sync:
        movs r0, #1
        strb r0, [r4, #3]
        b ret_status

    do_sync:
        movs r8, #0
        movs r0, #0
        strb r0, [r4, #3]
        bl {sync:#x}
        b ret_status

    check_save:
        cmp r0, #2
        bne ret_status
        ldrb r3, [r4, #6]
        cmp r3, #0
        bne storage_err             @ storage unavailable: disable Save
        ldrb r1, [r4, #4]
        tst r1, r7
        beq do_save
        ldrb r1, [r4, #1]
        cmp r1, #0
        bne do_save
        movs r1, #1
        strb r1, [r4, #1]
        b ret_status

    do_save:
        movs r1, #0
        strb r1, [r4, #1]
        ldr r5, ={sender.group_mode:#x}
        add.w r9, r5, #{sender.group_power - sender.group_mode}
        ldr r10, ={fec:#x}
        movs r2, #0
    save_native_loop:
        ldrb r0, [r5, r2]
        cmp r0, #2
        bls save_mode_ok
        movs r0, #2
    save_mode_ok:
        strb r0, [r6, r2]
        ldrb r0, [r9, r2]
        add r3, r6, #6
        strb r0, [r3, r2]
        cmp r2, #5
        bhs save_skip_fec
        ldrb r0, [r10, r2]
        add r3, r6, #12
        strb r0, [r3, r2]
    save_skip_fec:
        adds r2, r2, #1
        cmp r2, #{native_count}
        blo save_native_loop
        ldr r5, ={HIGH_MODE_TABLE:#x}
        add.w r9, r5, #{HIGH_POWER_TABLE - HIGH_MODE_TABLE}
        movs r2, #0
    save_high_loop:
        ldrb r0, [r5, r2]
        ldrb r1, [r9, r2]
        cmp r1, #100
        bls save_high_ok
        movs r1, #80
        movs r0, #2
    save_high_ok:
        cmp r0, #1
        it eq
        orreq r1, r1, #0x80
        add r3, r6, #17
        strb r1, [r3, r2]
        adds r2, r2, #1
        cmp r2, #11
        blo save_high_loop

        ldrb r1, [r4, #4]
        orrs r1, r1, r7
        strb r1, [r4, #4]
    commit_storage:
        bl {storage_save}
        mov r8, r0
        cmp r0, #0
        beq ret_status
        @ Reload the last committed record on a failed write.
        bl {storage_load}
    storage_err:
        movs r8, #1

    ret_status:
        ldrb r0, [r4, #0]
        and r0, r0, #7
        movs r7, #1
        lsls r7, r7, r0
        ldrb r1, [r4, #4]
        tst r1, r7
        it ne
        orrne r0, r0, #8
        ldrb r1, [r4, #1]
        cmp r1, #0
        it ne
        orrne r0, r0, #16
        cmp r8, #0
        bne ret_err_bit
        ldrb r1, [r4, #6]
        cmp r1, #0
        beq ret_done
    ret_err_bit:
        orr r0, r0, #32
    ret_done:
        pop {{r4, r5, r6, r7, r8, r9, r10, pc}}
        .balign 4
    clear_record:
        .byte 2,2,2,2,2,2,80,80,80,80,80,80,0,0,0,0,0,80,80,80,80,80,80,80,80,80,80,80
    """
    return img.inject(source, "V100 R5 8-slot presets")
