.syntax unified
.cpu cortex-m4
.thumb
.section .nav_hook,"ax"
    b.w select_transition
.section .anim_hook,"ax"
    bl load_screen
.section .menu_anim,"ax"
    b.w load_screen
.section .timers_hook,"ax"
    b.w finish_navigation
.section .auto_hook,"ax"
    b.n 1f
    b.w draw_auto
    nop
    nop
    nop
1:  str r6,[sp]
    bl zoom_glyphs
    add sp,#8
    pop {r4-r6,pc}

.section .port_code,"ax"
.thumb_func
select_transition:
    mov r6,r0
    mov r10,r1
    ldr r2,=ROLE
    ldrb r2,[r2]
    cmp r2,#3
    bne 4f
    ldrb r2,[r5,#7]
    cmp r6,#1
    bne 2f
    cmp.w r10,#126
    it eq
    moveq.w r10,#127           // Foreground power exit is outside any LVGL event.
    cmp r2,#3
    blo 4f
    cmp r2,#8
    bhi 4f
    // The OEM key handler can write menu as the logical current scene while
    // Gr is still active. Never allocate a second Gr over that live tree.
    cmp r2,#5
    bne 3f
    cmp.w r10,#127
    bne skip_panel
    ldrb r3,[r5,#1]
    cbnz r3,4f
    // The foreground power request may leave a second panel over the drawer.
    // Its delete events release the page resources before building the Gr tree.
    movs r0,#0
    bl active_screen
    cbz r0,skip_panel
    ldr r7,[r5,#0x64]
    cmp r0,r7
    bne skip_panel
    ldr r4,[r5,#0x8c]
    cbz r4,skip_panel
    ldr r0,[r4,#4]
    cmp r0,r7
    bne skip_panel
remove_panel:
    mov r0,r7
    mov.w r1,#-1
    bl child
    cbz r0,skip_panel
    cmp r0,r4
    beq skip_panel
    bl delete_obj
    b remove_panel
skip_panel:
    ldrb r3,[r5,#6]
    cmp r3,#1
    bne 3f
    ldrb r3,[r5,#8]
    cmp r3,#1
    bne 3f
    ldrb r3,[r5,#1]
    cbnz r3,4f
    bl default_display
    cbz r0,3f
    ldr r1,[r0,#20]
    ldr r2,[r0,#24]
    orrs r1,r2
    bne 3f
    ldr r0,[r0,#16]
    cbz r0,3f
    ldr r1,[r5,#0x68]
    cmp r0,r1
    bne 3f
    strb r6,[r5,#7]
    pop.w {r3-r11,pc}
2:  subs r3,r6,#5
    cmp r3,#1
    bhi 4f
    cmp r2,#1
    beq 3f
    ldrb r3,[r5,#6]
    cmp r3,#1
    bne 4f
3:  cmp.w r10,#127
    it ne
    movne.w r10,#126
4:  b.w nav_continue

.thumb_func
load_screen:
    sub.w ip,r1,#126
    cmp.w ip,#1
    bhi normal_load
    movs r2,#1
    movs r1,#0
    movs r3,#0
    cmp.w ip,#1
    beq.w commit_foreground
normal_load:
    b.w load_animated

.thumb_func
finish_navigation:
    sub.w r0,r10,#126
    cmp r0,#1
    ittee ls
    movls r1,#65
    movls r2,#80
    movhi.w r1,#300
    movhi.w r2,#800
    ldr r0,[r5,#0x78]
    str r1,[r0]
    ldr r0,[r5,#0x74]
    str r2,[r0]
    pop.w {r3-r11,pc}

.thumb_func
draw_auto:
    mov r2,r1
    add.w r3,r5,#0x50000
    adds r3,#218
    movs r6,#22
    ldr r1,=auto_face
    b.w reading_draw
    .ltorg

.section .master_zoom_back,"ax"
.thumb_func
port_master_back:
    ldr r0,=UI
    ldr r0,[r0,#0x68]
    cbz r0,7f
    ldr r1,[r0,#16]
    lsrs r1,#25
    cmp r1,#45
    bne 7f
    movs r1,#0
    b.w switch_group_zoom
7:  bx lr
    .ltorg

.section .foreground_commit,"ax"
.thumb_func
commit_foreground:
    push {r4,lr}
    ldr r4,[sp,#8]          // Fifth lv_scr_load_anim argument, auto_delete.
    sub sp,#8
    str r4,[sp]
    bl load_animated
    add sp,#8
    pop.w {r4,lr}
    movs r0,#0
    b.w animation_service
