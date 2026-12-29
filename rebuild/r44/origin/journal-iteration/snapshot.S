.syntax unified
.thumb
.cpu cortex-m4
.text
.global snapshot_program
.thumb_func
snapshot_program:
    /* journal_program(record, 11, addr_out); the record stays in the caller's frame. */
    push {r4-r6, lr}
    mov r4, r0
    mov r5, r2
    bl journal_program
    cmp r0, #2
    bne done

    /* Commit the already-persisted step using the regular full-sector path.
       It guards both live ownership and on-flash pending recovery, verifies
       all 20 native words and rewrites the cached V1/V2 presets. */
    ldr r6, =0x1000fd3c
    ldrb.w r0, [r6, #0x88]
    cmp r0, #128
    blo compact
    /* High cursor codes remain "full" to all native callers. After a
       hardware failure allow at least one full 4096-ms bucket before retry. */
    bl lv_tick_get
    lsrs r0, r0, #12
    ldrb.w r1, [r6, #0x88]
    subs r0, r0, r1
    and r0, r0, #127
    cmp r0, #2
    blo refused
compact:
    ldr r0, [r6]
    ubfx r0, r0, #21, #3
    adds r0, #8
    movs r1, #0
    movs r2, #0
    bl storage_commit
    cbnz r0, incomplete

    mov r0, r4
    movs r1, #11
    mov r2, r5
    pop.w {r4-r6, lr}
    b.w journal_program

incomplete:
    /* A partial rewrite can already have reset the cursor to <31. Keep
       cache authoritative and force the guarded compactor on the next try. */
    bl sr_journal_has_pending
    cbnz r0, refused
    bl lv_tick_get
    ubfx r0, r0, #12, #7
    orr r0, r0, #128
    strb.w r0, [r6, #0x88]
refused:
    movs r0, #1
done:
    pop {r4-r6, pc}
