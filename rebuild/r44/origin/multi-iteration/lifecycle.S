.syntax unified
.thumb
.cpu cortex-m4
.text
.global build_rows, loaded_rows, show_multi, show_gr
.thumb_func
build_rows:
    ldr r0, mode
    ldrb r0, [r0]
    and r0, r0, #3
    cmp r0, #2
    beq.w stock_row_finish
    b.w extended_row_finish

.thumb_func
loaded_rows:
    ldr r0, mode
    ldrb r0, [r0]
    and r0, r0, #3
    cmp r0, #2
    bne.w append_rows
    bx lr

.thumb_func
show_multi:
    push {r4-r6,lr}
    bl add_hidden
    // Reuse teardown starting at the root lookup, including its matching pop.
    b.w delete_private_rows

.thumb_func
show_gr:
    push {r0,r1,r4,lr}
    // Deferred scene entry owns its own construction after screen load.
    ldr r2, pending
    ldr r2, [r2]
    cbnz r2, done
    bl child_count
    cmp r0, #4
    bne done
    ldr r2, mount
    ldrb r2, [r2]
    subs r3, r2, #1
    cmp r3, #6
    bhi done
    cmp r2, #6
    beq done
    cmp r2, #1
    ite eq
    moveq r3, #0
    movne r3, #1
    ldr r2, slot_base
    ldrb r2, [r2]
    cmp r2, r3
    bne done
    bl append_rows
done:
    pop.w {r0,r1,r4,lr}
    b.w inherited_show
.align 2
mode: .word 0x20000af9
pending: .word 0x1000ffbc
mount: .word 0x200000bc
slot_base: .word 0x200000c9
