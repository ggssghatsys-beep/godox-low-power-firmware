"""Route input for the five native preset buttons in the Gr shortcut menu."""

def install_v100_preset_tile(img, backend, get_child, set_text, state):
    return img.inject(f"""
        b.w on_button
        b.w update_open_label

    on_button:
        push {{r4-r6,lr}}
        ldr r4, [r0,#4]
        ldrh r2, [r4,#0x20]
        lsls r2, #24
        bmi button_done
        ldr r0, [r0,#0xc]
        b perform

    update_open_label:
        push {{r4-r6,lr}}
        mov r4, r0
        movs r0, #4
    perform:
        bl {img.addr(backend)}
        mov r5, r0
        ldr r4, [r4,#4]
        mov r0, r4
        movs r1, #6
        bl first_label
        cbz r0, button_done
        and r1, r5, #7
        adds r1, #0x31
        lsls r1, r1, #8
        adds r1, #0x50
        lsls r2, r5, #28
        it mi
        orrmi r1, r1, #0x2b0000
        push {{r1,r2}}
        mov r1, sp
        bl {set_text:#x}
        add sp, #8
        mov r0, r4
        movs r1, #8
        bl first_label
        cbz r0, button_done
        adr.w r1, save_text
        lsls r2, r5, #26
        bmi show_error
        lsls r2, r5, #27
        bpl update_save
        adr.w r1, confirm_text
        b update_save
    show_error:
        adr.w r1, error_text
    update_save:
        bl {set_text:#x}
    button_done:
        pop {{r4-r6,pc}}

    first_label:
        push {{r4,lr}}
        bl {get_child:#x}
        cbz r0, missing_label
        movs r1, #0
        pop.w {{r4,lr}}
        b.w {get_child:#x}
    missing_label:
        pop {{r4,pc}}
    .balign 4
    save_text: .asciz "Save"
    confirm_text: .asciz "OK"
    error_text: .asciz "ERR"
    ""","V100 five preset controls")
