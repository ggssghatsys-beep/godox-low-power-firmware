"""Improve vertical drag start and live scroll speed on the V100 master Gr list."""
from dataclasses import dataclass


@dataclass(frozen=True)
class ScrollMount:
    screen: int
    list_root: int
    threshold_site: int
    elastic_site: int
    elastic_target: int
    timer_sites: tuple[int, int]
    lv_timer_create: int
    timer_cb: int
    throw_start: int
    raw_scroll: int
    stock_scroll: int


SCROLL_MOUNTS = {
    "C": ScrollMount(
        0x200005EB, 0x20001600, 0x08020EB0, 0x0802123C, 0x0802990C,
        (0x08014D5E, 0x080160D2), 0x08041C90, 0x080160BC,
        0x0802141C, 0x08021994, 0x0803DD44,
    ),
    "N": ScrollMount(
        0x200005AF, 0x200015C4, 0x08020610, 0x0802099C, 0x0802913C,
        (0x08015046, 0x080163D6), 0x080414BC, 0x080163C0,
        0x08020B7C, 0x080210F4, 0x0803D570,
    ),
    "S": ScrollMount(
        0x200005EF, 0x20001604, 0x080210CC, 0x08021458, 0x08029AD8,
        (0x08015852, 0x08016BE2), 0x08041DDC, 0x08016BCC,
        0x08021638, 0x08021BB0, 0x0803DE90,
    ),
    "F": ScrollMount(
        0x2000059F, 0x200015B4, 0x08020FA8, 0x08021334, 0x08029A70,
        (0x08015C66, 0x08016FF6), 0x08041D6C, 0x08016FE0,
        0x08021514, 0x08021A8C, 0x0803DE20,
    ),
    "O": ScrollMount(
        0x200005EB, 0x20001600, 0x08020534, 0x080208C0, 0x08028F74,
        (0x0801516A, 0x080164FA), 0x08041270, 0x080164E4,
        0x08020AA0, 0x08021018, 0x0803D324,
    ),
}


def install(img, mount):
    """Install faster vertical scroll start and +20.3% live drag on master Gr."""
    spec = SCROLL_MOUNTS[mount]
    thresh_off = spec.threshold_site - img.base
    elastic_off = spec.elastic_site - img.base

    first = img.instruction(thresh_off)
    second = img.instruction(thresh_off + 2)
    assert first.mnemonic == "ldrb" and first.op_str == "r0, [r0, #0x18]"
    assert second.mnemonic == "str" and second.op_str == "r0, [sp, #0x14]"

    elastic_call = img.instruction(elastic_off)
    assert elastic_call.mnemonic == "bl"
    assert int(elastic_call.op_str.lstrip("#"), 16) == spec.elastic_target

    timer_offs = [site - img.base for site in spec.timer_sites]
    for off in timer_offs:
        prev = img.instruction(off - 4)
        assert prev.mnemonic == "movs" and prev.op_str == "r1, #0xfa"
        call = img.instruction(off)
        assert call.mnemonic == "bl"
        assert int(call.op_str.lstrip("#"), 16) == spec.lv_timer_create

    cb_off = spec.timer_cb + 0x0A - img.base
    cb0 = img.instruction(cb_off)
    cb1 = img.instruction(cb_off + 2)
    assert cb0.mnemonic == "ldr" and cb0.op_str == "r0, [r0]"
    assert cb1.mnemonic == "ldrb" and cb1.op_str == "r0, [r0, #4]"

    throw_off = spec.throw_start + 0x112 - img.base
    throw_call = img.instruction(throw_off)
    assert throw_call.mnemonic == "bl"
    assert int(throw_call.op_str.lstrip("#"), 16) == spec.stock_scroll

    source = f"""
        .cpu cortex-m4
        b.n threshold_hook
        b.n elastic_hook
        b.n timer_600_hook
        b.n cb_hook
        b.n throw_hook

    threshold_hook:
        ldrb r0, [r0, #0x18]
        cmp r0, #6
        bls threshold_done
        push {{r1-r3}}
        ldr r1, ={spec.screen:#x}
        ldrb r1, [r1]
        cmp r1, #1
        bne threshold_pop
        ldrsh r1, [r4, #0x18]
        ldrsh r2, [r4, #0x14]
        add r1, r1, r2
        cmp r1, #0
        it lt
        neglt r1, r1
        ldrsh r2, [r4, #0x1a]
        ldrsh r3, [r4, #0x16]
        add r2, r2, r3
        cmp r2, #0
        it lt
        neglt r2, r2
        adds r1, #2
        cmp r2, r1
        blt threshold_pop
        ldr r1, ={spec.list_root:#x}
        ldr r1, [r1]
        cbz r1, threshold_pop
        ldr r2, [r4, #0x24]
    parent_loop:
        cbz r2, threshold_pop
        cmp r2, r1
        beq use_small_thresh
        ldr r2, [r2, #4]
        b parent_loop
    use_small_thresh:
        movs r0, #6
    threshold_pop:
        pop {{r1-r3}}
    threshold_done:
        str r0, [sp, #0x14]
        bx lr

    elastic_hook:
        push {{r0, r2, r3, r5, r6}}
        ldr r5, ={spec.screen:#x}
        ldrb r5, [r5]
        cmp r5, #1
        bne elastic_tail
        ldr r5, ={spec.list_root:#x}
        ldr r5, [r5]
        cmp r0, r5
        bne elastic_tail
        ldrsh r5, [r4, #6]
        sub r6, r5, r1
        movs r0, #77
        mul r5, r5, r0
        mul r6, r6, r0
        asr r5, r5, #6
        asr r6, r6, #6
        sub r1, r5, r6
    elastic_tail:
        pop {{r0, r2, r3, r5, r6}}
        b.w {spec.elastic_target:#x}

    timer_600_hook:
        movw r1, #600
        b.w {spec.lv_timer_create:#x}

    cb_hook:
        ldr r0, [r0]
        push {{r1}}
        ldrb r1, [r0, #4]
        cbnz r1, cb_return
        push {{r2}}
        ldr r0, [r0, #0x30]
        cbz r0, cb_pop
        ldr r2, ={spec.screen:#x}
        ldrb r2, [r2]
        cmp r2, #1
        bne cb_pop
        ldr r2, ={spec.list_root:#x}
        ldr r2, [r2]
        cmp r2, r0
        it eq
        moveq r1, #1
    cb_pop:
        pop {{r2}}
    cb_return:
        mov r0, r1
        pop {{r1}}
        bx lr

    throw_hook:
        push {{r1, r2}}
        ldr r1, ={spec.screen:#x}
        ldrb r1, [r1]
        cmp r1, #1
        bne throw_stock
        ldr r2, ={spec.list_root:#x}
        ldr r2, [r2]
        cbz r2, throw_stock
        cmp r0, r2
        bne throw_stock
        pop {{r1, r2}}
        b.w {spec.raw_scroll:#x}
    throw_stock:
        pop {{r1, r2}}
        b.w {spec.stock_scroll:#x}
    """

    base = img.inject(source, "V100 master Gr touch and momentum")
    assert all(img.instruction(base + i).size == 2 for i in range(0, 10, 2))
    for off, target, desc in (
        (thresh_off, base, "Lower master Gr vertical scroll threshold to 6px"),
        (elastic_off, base + 2, "Scale master Gr live vertical drag by +20.3%"),
        *((off, base + 4, "Delay Gr row alignment timer from 250ms to 600ms")
          for off in timer_offs),
        (cb_off, base + 6, "Defer alignment during master Gr momentum"),
        (throw_off, base + 8, "Use raw scroll helper on master Gr momentum update"),
    ):
        call = img.assemble(off, f"bl {img.addr(target)}")
        assert len(call) == 4
        img.change(off, call, desc)
        inst = img.instruction(off)
        assert inst.mnemonic == "bl" and int(inst.op_str[1:], 16) == img.base + target
