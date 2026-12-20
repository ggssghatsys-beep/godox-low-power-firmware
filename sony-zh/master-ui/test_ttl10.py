"""Replay December 10 X3 and X3 Pro captures through both native RF FIFOs."""
from suite_guard import run_suite

from pathlib import Path
import json, sys
from unicorn import (
    Uc,
    UC_ARCH_ARM,
    UC_MODE_THUMB,
    UC_MODE_MCLASS,
    UC_HOOK_CODE,
    UC_HOOK_MEM_READ,
)
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC

H = Path(__file__).resolve().parent
vectors = json.loads((H / "ttl10.json").read_text())["captures"]


def replay(r, image, m, props, auto=True, group=10, local=0, fire=False):
    u = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    for a, n in [
        (0x8000000, 0x120000),
        (0x20000000, 0x30000),
        (0x10000000, 0x10000),
        (0x40000000, 0x30000),
        (0xE000E000, 4096),
    ]:
        u.mem_map(a, n)
    u.mem_write(0x800C000, image)

    def put(a, v, n=1):
        u.mem_write(a, v.to_bytes(n, "little"))

    def get(a, n=1):
        return int.from_bytes(u.mem_read(a, n), "little")

    stub = (
        (
            0x36BE0,
            0x3E3B0,
            0x187C4,
            0x18814,
            0x2A180,
            0x3D926,
            0x3E4EC,
            0x3E468,
            0x3E3E4,
        )
        if r
        else (
            0x36C28,
            0x3E3C4,
            0x18874,
            0x2A1D4,
            0x3D982,
            0x3E508,
            0x3E484,
            0x18824,
            0x3E3F8,
        )
    )
    for a in stub:
        u.mem_write(0x8000000 + a, b"\x70\x47")
    q = []
    port = 0x8000000 + stub[-1]
    u.hook_add(
        UC_HOOK_CODE,
        lambda cpu, *_: cpu.reg_write(UC_ARM_REG_R0, q.pop(0)),
        begin=port,
        end=port,
    )
    u.hook_add(
        UC_HOOK_MEM_READ,
        lambda *_: put(0xE000E010, 0x10005, 4),
        begin=0xE000E010,
        end=0xE000E010,
    )
    d = 2 * r
    # No DMA setup in the isolated FIFO replay. Model the peripheral as busy.
    for handle in (0x20001564, 0x200015A8):
        put(handle + 0x3C, 1)
    for a, v in [
        (0x828, 4),
        (0x82A, group),
        (0xB3B + d, group - 10),
        (0xBC, m),
        (0xB44 + d, 1),
        (0xB87 + d, m),
        (0xA4, 4),
        (0xB2C + d, local % 256),
    ]:
        put(0x20000000 + a, v)
    put(0x20000B42 + d, 495, 2)
    put(0x1000FC00 if r else 0x1000FA4C, int(not auto if r else auto))
    put(0x1000FF48 + group - 10, 77)

    def feed(data, end=0x8001000):
        q[:] = data
        u.reg_write(UC_ARM_REG_SP, 0x2001F000)
        u.reg_write(UC_ARM_REG_LR, 0x8001001)
        u.emu_start(0x8022F59 if r else 0x8022E95, end, count=65000)
        assert u.reg_read(UC_ARM_REG_PC) == end and (
            not q or (end != 0x8001000 and len(q) == 4)
        ), (hex(u.reg_read(UC_ARM_REG_PC)), q)

    for p in [(80, 192, m), (group, 177, 0), (group, 180, 1)] + props:
        feed([169, *p])
    state = (get(0x20000B87 + d), get(0x1000FF48 + group - 10), get(0x20000B35 + d))
    if fire:
        h = state[2] == 26
        feed(
            [213, 25, 0, 0],
            (0x80312B4 if r else 0x80312C4) if h else (0x80314CE if r else 0x80314D8),
        )
        return state, get((0x20000B74 if h else 0x20000B5C) + d, 2)
    return state


def properties(run):
    return [tuple(bytes.fromhex(x)) for x in run["properties"]]


def main():
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else H / "output/it"
    for r, model in enumerate(["iT32", "iT32R"]):
        image = next((folder / model).glob("*.bin")).read_bytes()
        count = 0
        for tx, runs in vectors.items():
            m = 5 if tx.endswith("f") else 4
            pre = properties(runs["preflash"])
            normal = properties(runs["normal"])
            assert replay(r, image, m, pre)[1] == (58 if "pro" in tx else 77)
            if "legacy" in runs:
                assert replay(r, image, m, properties(runs["legacy"])) == (0, 116, 10)
            for k, run in runs.items():
                if k in ("legacy", "preflash"):
                    continue
                props = properties(run)
                sync = 26 if (80, 179, 1) in props else 10
                expected = {g: v for g, c, v in props if c == 229 and g != 80}
                assert set(expected) == {10, 11, 14}
                for group, ev in expected.items():
                    state, timer = replay(r, image, m, props, group=group, fire=True)
                    assert state == (1, ev, sync) and timer > 0, (
                        model,
                        tx,
                        k,
                        group,
                        state,
                        timer,
                    )
                    # HSS curves differ by model. Compare with its native linear input.
                    reference = [
                        (80, 192, 1),
                        (80, 179, int(sync == 26)),
                        (group, 185, ev),
                        (80, 180, 2),
                    ]
                    assert (state, timer) == replay(
                        r, image, m, reference, group=group, fire=True
                    ), (model, tx, k, group)
                    count += 1
                assert replay(r, image, m, props, group=12)[1] == 77
                assert replay(r, image, m, props, auto=False)[1] == 77
                assert replay(r, image, m, pre + props) == (1, expected[10], sync)
                assert replay(r, image, m, props + [(10, 185, 48)]) == (m, 48, sync)
                print("PASS", model, tx, k, expected, sync)
            for brand in (1, 2, 3, 4, 5, 7):
                assert replay(r, image, brand, normal) == (1, normal[6][2], 10)
            rear = properties(runs["rear"])
            for broken in (
                rear[:5] + rear[6:],
                rear[:1] + [(80, 225, 61)] + rear[2:],
                rear[:3] + [(10, 185, 48)] + rear[3:],
            ):
                want = 48 if (10, 185, 48) in broken else 77
                assert replay(r, image, m, broken)[1] == want
                assert replay(r, image, m, normal + broken)[1] == (
                    48 if want == 48 else normal[6][2]
                )
            assert replay(r, image, m, normal + [(10, 229, 87)])[1] == normal[6][2]
            assert replay(r, image, m, normal + rear)[1] == rear[6][2]
            native = [
                (80, 179, 0),
                (80, 224, m * 16),
                (10, 185, 48),
                (10, 229, 137),
                (10, 230, 169),
                (80, 180, 2),
            ]
            assert replay(r, image, m, normal + native) == (m, 48, 10)
        assert count == 66
        print("PASS", model, count, "addressed group energy and timer checks")


if __name__ == "__main__":
    run_suite(__file__, main)
