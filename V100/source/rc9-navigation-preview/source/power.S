.syntax unified
.cpu cortex-m4
.thumb

#ifndef ROLE
#define ROLE 0x2000034c
#endif
#ifndef SCENE
#define SCENE 0x200005af
#endif

// IRQ50 calls the physical key sampler. Both sites represent PC5, after the
// original debounce and wake/hold logic. Main Gr shares the scene with Zoom.
.section .power_release,"ax"
    b.w short_release
.section .power_single,"ax"
    bl post_key
.section .power_double,"ax"
    bl post_key
.section .power_service,"ax"
    bl service_key
.section .power_route,"ax"
    bl route_key

.section .power,"ax"
.align 2
// PC5 has already been debounced and released. Subpages can complete a short
// release at once. OEM double-click detection remains active on plain Gr,
// non-master roles, the wake press, and all long-press paths.
.thumb_func
short_release:
    ldrh r0, [r6, #22]
    cmp r0, #12
    bhi.w native_medium_release
    ldr r1, =ROLE
    ldrb r1, [r1]
    cmp r1, #3
    bne 1f
    ldr r1, =SCENE
    ldrb r2, [r1]
    cmp r2, #1
    bne 2f
    // UI has not entered a transition. Both stable Gr and Zoom use the same
    // live master root. Only read its scalar view tag, without any UI call.
    ldrb r2, [r1, #-6]
    cbnz r2, 1f
    ldr r2, [r1, #0x61]
    cbz r2, 1f
    ldr r2, [r2, #16]
    lsrs r2, #25
    cmp r2, #45
    beq.w native_medium_release
    b 1f
2:  subs r2, #3
    cmp r2, #5
    bls.w native_medium_release
1:  cmp r0, #12                  // Restore flags consumed by original ITT LS.
    b.w native_wait_release

.thumb_func
post_key:
    ldr r0, =ROLE           // Radio role (3 = master).
    ldrb r0, [r0]
    cmp r0, #3
    bne.w native_menu_key
    ldr r0, =SCENE           // Current scene.
    ldrb r1, [r0]
    cmp r1, #1
    beq 1f
    subs r0, r1, #3
    cmp r0, #5                   // User-facing OEM and aggregate pages 3..8.
    bhi.w native_menu_key
1:  ldr r0, =0x1000fe82          // Retired Groups one-byte Preset RESUME slot.
    strb r1, [r0]                // A second short press coalesces while pending.
    bx lr

// Main UI foreground, before reconciling the requested scene with the active
// one. The zero-pending path only reads one CCM byte. Keep the source scene
// until the previous native navigation has left its critical section.
.thumb_func
service_key:
    ldr r0, =0x1000fe82
    ldrb r1, [r0]
    cbz r1, .Lreconcile
    push {r1-r4,r12,lr}
    ldr r2, =ROLE
    ldrb r2, [r2]
    cmp r2, #3
    bne .Ldrop
    ldrb r2, [r7]                // Native foreground keeps &current_scene in r7.
    cmp r2, #1
    beq .Lmaster
    subs r3, r2, #3
    cmp r3, #5
    bhi .Ldrop
    b .Lwait
.Lmaster:
    cmp r1, #1                   // Already returned while request was waiting.
    bne .Ldrop
.Lwait:
    ldrb r3, [r7, #-6]           // UI.navigation_locked; cleared by native one-shot.
    cbnz r3, .Ldone
    movs r3, #0
    strb r3, [r0]                // Consume before dispatch. May enqueue again later.
    bl native_menu_key           // Retains OEM idle, modal and screen guards.
.Lafter_dispatch:
    b .Ldone
.Ldrop:
    movs r3, #0
    strb r3, [r0]
.Ldone:
    pop {r1-r4,r12,lr}
.Lreconcile:
#ifdef C_mount
    ldrb.w r0, [r9, #29]
#else
    ldrb.w r0, [r8, #30]
#endif
    bx lr

// This hook is reached after the original menu-key guards. Native menu/back
// calls from outside the foreground dispatcher keep their old hierarchy.
.thumb_func
route_key:
    ldr r0, [sp, #4]             // LR saved by the native menu-key prologue.
    adr r1, .Lafter_dispatch
    adds r1, #1
    cmp r0, r1
    bne.w previous_back
    ldrb r0, [r4]                // Original r4 = &current_scene.
    cmp r0, #1
    beq .Laccepted_master
    cmp r0, #3
    blo.w previous_back
    cmp r0, #8
    bhi.w previous_back
    ldr r1, =0x1000fe84
    ldr r1, [r1]
    cbz r1, .Lhome
    movs r0, #0
    str r0, [r1, #108]           // Drop parked route and unfinished restore.
    str r0, [r1, #112]
    str r0, [r1, #120]
    str r0, [r1, #124]
.Lhome:
    push {r4,lr}
    ldrb r0, [r4]
#ifdef PORT_MASTER_BACK
    cmp r0, #4
    bne .Lother_source
    // The radio selector and Gr otherwise coexist on the first LCD refresh.
    // Its eight buttons occupy almost 5 KB. The OEM owns the remaining tree
    // and still receives the normal screen unload and delete events.
    movs r0, #0
    bl active_screen
    cbz r0, .Lnavigate
    ldr r1, [r4, #0x3d]          // UI.radio_screen (ui+0x44).
    cmp r0, r1
    bne .Lnavigate
    movs r1, #2
    bl child                     // The eight-option selector on this ROM.
    cbz r0, .Lnavigate
    bl delete_obj
    b .Lnavigate
.Lother_source:
#endif
    cmp r0, #3
    bne .Lnavigate
    // The Settings widget list and a full Gr cannot coexist in the CCM pool.
    // Only release the list if it is a direct child of the visible Settings.
    movs r0, #0
    bl active_screen
    ldr r1, [r4, #0x41]          // UI.settings_screen (ui+0x48)
    cmp r0, r1
    bne .Lnavigate
    ldr r0, [r4, #0xd1]          // UI.settings_list (ui+0xd8)
    cbz r0, .Lnavigate
    ldr r2, [r0, #4]
    cmp r1, r2
    bne .Lnavigate
    bl delete_obj
    movs r0, #0
    str r0, [r4, #0xd1]
.Lnavigate:
    movs r0, #1
#ifdef PORT_MASTER_BACK
    movs r1, #0x7e
#else
    // In the foreground, commit the screen load before LCD can sample the
    // outgoing scene after its large controls have already been released.
    movs r1, #0x7f
#endif
    bl navigate
    movs r0, #1
    pop {r4,pc}
.Laccepted_master:
    push {r4,lr}
#ifdef PORT_MASTER_BACK
    bl port_master_back
#else
    bl previous_back             // Leaves Zoom using the original widget tree.
#endif
    movs r0, #1                  // Plain Gr is already home; avoid building it twice.
    pop {r4,pc}
    .ltorg
