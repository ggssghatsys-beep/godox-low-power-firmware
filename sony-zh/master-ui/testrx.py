"""Drive OEM Multi on-camera + receiver, from touch/SPI to the native timing lookup."""
from suite_guard import run_suite

from testv import H, cfg, Board
from vsim import BASE
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R0, UC_ARM_REG_PC, UC_ARM_REG_LR
import sys, struct, json, hashlib, traceback

RX = {
    "C": (0x8210, 0x20000553, 0x2000133C, 0x801417C, 0x802CE1C, 0x801DEF8, 0x8019BC4),
    "N": (0x7EF0, 0x20000513, 0x20001300, 0x80143B8, 0x802C64C, 0x801D608, 0x8019068),
    "S": (0x8CE4, 0x20000555, 0x20001340, 0x8014CD8, 0x802CFE8, 0x801E14C, 0x8019E68),
    "F": (0x8CEC, 0x20000503, 0x200012F0, 0x8014F60, 0x802CF80, 0x801DFBC, 0x8019D5C),
    "O": (0x8098, 0x2000054D, 0x2000133C, 0x80144BC, 0x802C484, 0x801D530, 0x8019208),
}


def run(m, mode, remote=0):
    c = cfg[m]
    out = H / "output/v100"
    path = out / c["name"]
    image = path.read_bytes()
    b = Board(m, image, start_multi=False)
    u = b.u
    assert (
        hashlib.sha256(image).hexdigest()
        == json.loads(path.with_suffix(".json").read_text())["output"]
    )
    _, slot, settings, spi, read, f1, f2 = RX[m]
    q = []

    def device(cpu, pc, *_):
        if pc == read:
            cpu.reg_write(UC_ARM_REG_R0, q.pop(0))
        cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

    for pc in (read, f1, f2):
        u.hook_add(UC_HOOK_CODE, device, begin=pc, end=pc)
    u.ctl_remove_cache(BASE, BASE + 0x100000)

    def receive(group, op, value):
        q.extend([169, group, op, value])
        b.call(spi - BASE)
        assert not q

    def wr(a, v):
        u.mem_write(a, bytes([v]))

    def rd(a):
        return u.mem_read(a, 1)[0]

    tag = "body" if not mode else "rx" + "ABCDEF0123456789"[remote]
    folder = out / "screens" / m
    folder.mkdir(parents=True, exist_ok=True)
    idx = c["shift"] + min(5, remote) if mode else 0
    g = (10 + remote) % 16 if mode else 0
    p = c["power"] + idx
    b.nav(5)
    u.mem_write(c["role"], bytes([4 if mode else 0, 1, g, 7]))
    wr(slot, idx)
    wr(settings + 23, g)
    wr(c["count"], 3)
    wr(c["hz"], 5)
    wr(c["ctrl"], 2)
    wr(p, 20)
    wr(0x20000034, 2)
    wr(c["ctrl"] + 7, 3)
    wr(0x20000000 + dict(S=0x3E8, C=0x3EB, F=0x398, O=0x3E8, N=0x3A8)[m], mode)
    b.nav(mode)
    update = dict(S=0x3A72C, C=0x3A5E0, F=0x3A6BC, N=0x39E0C, O=0x39BC0)[m]
    timing = dict(S=0x7840, C=0x6FEC, N=0x6DB4, F=0x7998, O=0x6F2C)[m]
    state = dict(S=0x2000081A, C=0x20000816, N=0x200007DA, F=0x200007CA, O=0x20000816)[
        m
    ]
    table = struct.unpack_from("<I", image, timing + 40)[0]
    assert BASE < table < BASE + 0xB8000, hex(table)

    def poll():
        b.call(c["tick"], 24)
        b.call(update)

    def check(label, expect=None, capture=False):
        poll()
        v = rd(p)
        den = b.rd(state + 12) & 65535
        if capture:
            b.take(tag + "-" + label, folder)
        assert rd(b.ui + 7) == mode and not rd(b.ui + 2) and rd(c["ctrl"]) & 3 == 2
        if expect is not None:
            assert v == expect, (m, tag, label, "wanted", expect, "actual", v)
        if v == 255:
            return v
        assert 20 <= v <= 100 and den == 1 << ((v + 9) // 10), (m, tag, label, v, den)
        t = b.call(timing)
        k = rd(c["power"] + 8)
        print(m, tag, label, "raw", v, "denom", den, "index", k, "timer", t)
        assert k == 100 - v and t == (b.rd(table + 2 * k) & 65535) and 0 < t < 65535
        return v

    def feed(x, down=1, dt=25):
        b.call(c["tick"], dt)
        b.feed("touch", down, x, 83)

    def tap(x):
        feed(x)
        feed(x, 0)

    def slide(xs):
        for j, x in enumerate(xs):
            feed(x, dt=95 if j < 3 else 20)
            poll()
        feed(x, 0)

    def body_frame(value=3, flash_mode=2):
        # Native B0 parser with active shoe and a Multi-mode request.
        parser, camera, rx, conn = dict(
            S=(0x8538, 0x41C, 0x128D, 0x4FE),
            C=(0x7A2C, 0x420, 0x1289, 0x4FD),
            F=(0x8574, 0x3CC, 0x123D, 0x4AE),
            O=(0x7AD4, 0x41C, 0x1289, 0x4F8),
            N=(0x7924, 0x3DC, 0x124D, 0x4BE),
        )[m]
        data = bytearray(23)
        data[0:3] = bytes([1, flash_mode, 1])
        data[4] = 0x83
        data[7] = 64
        data[9:12] = bytes([70, value, 10])
        data[13:23] = bytes([1, 60]) * 5
        pending = 0x20000000 + camera + 30 - int(m == "C")
        u.mem_write(0x20000000 + rx, bytes(data))
        wr(pending, 1)
        b.call(parser)
        assert not rd(pending) and rd(0x20000000 + conn) == 1

    if not mode:
        body_frame()
    check("start", 20, True)
    minus = 112 if mode else 50
    tap(minus)
    check("minus", 21, True)
    tap(minus)
    check("fraction", 22, True)
    tap(430)
    check("plus", 21)
    slide([365, 350, 330, 316, 246, 184, 121, 74])
    lo = check("left", capture=True)
    assert lo == 100
    slide([139, 154, 168, 188, 250, 312, 360, 409])
    hi = check("right", capture=True)
    assert hi == 20
    wr(p, 99)
    poll()
    tap(minus)
    check("minimum", 100, True)
    tap(minus)
    check("clamp", 100)
    tap(430)
    check("up", 99, True)
    wr(p, 90)
    poll()
    if not mode:
        body_frame()
        check("onCamera", 90)
        if m in "CF":
            body_frame(255)
            check("aboveRange", 90)
            body_frame(40)
            check("validCamera", 40, True)
            body_frame(0)
            check("belowRange", 40)
            body_frame(90)
            check("validMaximum", 90)
            wr(p, 99)
            poll()
            tap(minus)
            body_frame(3)
            check("keep1024", 100)
            body_frame(20)
            check("validMinimum", 20)
            body_frame(90)
            check("backTo512", 90)
    if mode:
        receive(80, 177, 2)
        receive(g, 189, 97)
        receive(g, 190, 3)
        receive(g, 191, 5)
        check("remote", 97, True)
        receive((g + 1) % 16, 189, 70)
        check("neighbor", 97)
        assert [rd(c["count"]), rd(c["hz"])] == [3, 5]
        receive(g, 189, 255)
        check("off", 255, True)
        receive(g, 189, 50)
        check("wake", 50, True)
    b.nav(5)
    b.nav(mode)
    check("reopen", 50 if mode else 90)
    if not mode and m in "CF":
        body_frame(3, 1)
        assert rd(c["ctrl"]) & 3 == 1 and rd(p) == 20, (m, "native M handling", rd(p))
    print("PASS", m, tag, "Multi touch, native LCD state, timing lookup, re-entry")


def main():
    failed = []
    for m in sys.argv[1:] or cfg:
        for mode, remote in [(0, 0), (2, 0), (2, 5), (2, 15)]:
            try:
                run(m, mode, remote)
            except Exception:
                failed.append((m, mode, remote))
                traceback.print_exc()
    if failed:
        raise SystemExit(f"Failed cases {failed}")


if __name__ == "__main__":
    run_suite(__file__, main)
