.syntax unified
.cpu cortex-m4
.thumb

// Called only by drawer_back, after it has identified the plain Drawer panel.
.section .swipe_drawer,"ax",%progbits
.global drawer_return
.thumb_func
drawer_return:
    cmp r0, #1
    it eq
    moveq r1, #126
    b.w navigate

// A native foreground request can momentarily change only ui[7] to Drawer
// although the master root is still visible. Constructing Gr a second time
// in that state consumes the style heap. Reconcile the two scene bytes only
// when the display has neither a retiring screen nor a scheduled replacement.
.thumb_func
existing_home:
    cmp r6, #1
    bne original_navigation
    ldrh r0, [r5,#6]
    movw r1, #0x0501             // Master parent (1), requested Drawer (5).
    cmp r0, r1
    bne original_navigation
    ldrb r0, [r5,#8]
    cmp r0, #1
    bne original_navigation
    bl default_display
    cbz r0, original_navigation
    ldr r1, [r0,#20]
    ldr r2, [r0,#24]
    orrs r1,r2
    bne original_navigation
    ldr r1, [r0,#16]
    cbz r1, original_navigation
    ldr r0, [r5,#0x68]
    cmp r0,r1
    bne original_navigation
    strb r6,[r5,#7]
    pop.w {r3-r11,pc}
original_navigation:
    b.w pre_teardown

.section .swipe_home_hook,"ax",%progbits
    b.w existing_home
// Only a fresh opening from the Gr gesture reaches this call with no parked
// route. Modal restoration keeps its immediate original load.
.section .swipe_entry_hook,"ax",%progbits
    b.w entry_mode

.section .swipe_load_hook,"ax",%progbits
    b.w menu_load
.section .swipe_unlock_hook,"ax",%progbits
    b.w nav_unlock

.section .swipe_code,"ax",%progbits
.global menu_load, nav_unlock
.thumb_func
entry_mode:
    cmp r7, #0
    it eq
    moveq r1, #125
    b.w continue_drawer_gesture

.thumb_func
menu_load:
    // r5 = UI, r6 = destination, r9 points to role, r10 = LVGL mode.
    subs r1, r6, #5
    cmp r1, #1
    bhi normal_load
    ldrb r1, [r5,#6]
    cmp r1, #1
    itt eq
    ldrbeq.w r1, [r9]
    cmpeq r1, #3
    bne normal_load
    // This gesture can commit while the finger is still moving. Prevent the
    // remainder of that contact from pressing the new menu's tiles.
    push {r4,lr}
    cmp.w r10,#125
    ite eq
    moveq r3,#1
    movne r3,#0
    // A one-tick delay only on new Drawer entry lets the scheduler delete the
    // previous root before the first complete menu redraw. Keep deletion out
    // of the gesture handler and leave both native invalidations in place.
    mov.w r10, #126
    movs r1,#0
    movs r2,#1
    bl load_animated
    ldr r0, =0x200009ec
    ldr r0, [r0]
    cbz r0, load_done
    ldrb r1, [r0,#4]
    cbz r1, load_done
    ldrb r1, [r0,#5]
    orr r1, r1, #8
    strb r1, [r0,#5]
load_done:
    pop {r4,pc}
normal_load:
    mov r1,r10
    b.w load_animated

// Both native one-shots exist here. A second navigation can reset a running
// timer; restore the original periods when leaving these master-only routes.
.thumb_func
nav_unlock:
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
    .ltorg
