"""Verify horizontal power-bar sliding, 1/3 vs 1/10 step snapping, end-stop clamping,
and RF/state updates across iT32, iT32R, and all five V100 mounts."""
from suite_guard import run_suite
from testit import W, launch, toggle_power
from test_harness import load_v100
from testv import S

THIRDS_IT = 0x20000115
THIRD_V100 = 0x2000005A


def run_it(model):
    tag = "iT32R" if model else "iT32"
    b = launch(model, 2)
    b.u.mem_write(W + 52, b'\x01')
    b.settle(2)
    toggle_power(b)
    sel = b.read(W + 52)
    assert sel == 1, (tag, sel)
    p_addr = W + 3 * sel

    # 1/10-stop horizontal drag right (higher power => lower attenuation value 20..100)
    b.u.mem_write(THIRDS_IT, b'\x00')
    b.u.mem_write(p_addr, bytes([60]))
    b.drag(120, 100, 230, 100)
    p_right = b.read(p_addr) & 127
    assert 20 <= p_right < 60, (tag, "1/10 right", p_right)
    assert b.read(W + 64, 2) & (1 << (sel - 1)), (tag, "dirty bit not set after slide")
    print("PASS", tag, "power slide 1/10 right", f"60->{p_right}")

    # 1/10-stop horizontal drag left (lower power => higher attenuation value)
    b.drag(230, 100, 100, 100)
    p_left = b.read(p_addr) & 127
    assert p_right < p_left <= 100, (tag, "1/10 left", p_right, p_left)
    b.frames.clear()
    b.call(b.sym["multi_rf"], 1, raw=True)
    sent = [v for _, _, k, v in b.frames if k == 0xBD and v != 255]
    assert p_left in sent, (tag, "RF did not emit slid power", p_left, sent)
    print("PASS", tag, "power slide 1/10 left + RF", f"{p_right}->{p_left}")

    # End-stop clamping on strong right / left slides
    b.u.mem_write(p_addr, bytes([25]))
    b.drag(80, 100, 310, 100)
    assert (b.read(p_addr) & 127) == 20, (tag, "max power clamp", b.read(p_addr))
    b.u.mem_write(p_addr, bytes([95]))
    b.drag(260, 100, 60, 100)
    assert (b.read(p_addr) & 127) == 100, (tag, "min power clamp", b.read(p_addr))
    print("PASS", tag, "power slide end-stop clamp 20..100")

    # 1/3-stop horizontal slide
    b.u.mem_write(THIRDS_IT, b'\x01')
    b.u.mem_write(p_addr, bytes([60]))
    b.drag(120, 100, 230, 100)
    p_third = b.read(p_addr) & 127
    assert 20 <= p_third < 60, (tag, "1/3 right", p_third)
    print("PASS", tag, "power slide 1/3 right", f"60->{p_third}")

    # Vertical wheel slide switches active group
    b.drag(140, 125, 140, 45)
    sel_after = b.read(W + 52)
    assert sel_after != sel, (tag, "vertical wheel slide", sel, sel_after)
    print("PASS", tag, "vertical wheel slide", f"group {sel}->{sel_after}")


def v100_slide(b, c, y, xs, dt=16):
    for x in xs:
        b.call(c["tick"], dt)
        b.feed("touch", 1, x, y)
    b.call(c["tick"], dt)
    b.feed("touch", 0, xs[-1], y)


def run_v100(m):
    b, c, _ = load_v100(m)
    u = b.u
    b.take(None, None)
    # Ensure row 0 (group A) is enabled at p=60 (1/16) and visible at top
    row0 = S
    u.mem_write(row0, bytes([60, 5, 5, 0]))
    u.mem_write(S + 66, b"\xff\xff")
    u.mem_write(S + 68, b"\x00\x00")
    u.mem_write(S + 72, bytes([0, c["shift"], 0]))
    u.mem_write(THIRD_V100, b"\x00")

    # Row 0 sits at y = 42 + 86*0 + 40 = 82 (when top == shift, row 0 is at slot 0)
    y = 42 + 40

    # 1/10-stop proportional horizontal slide right (dt=40ms => gain=1)
    v100_slide(b, c, y, [120, 132, 144, 156, 168, 180], dt=40)
    p_right = u.mem_read(row0, 1)[0]
    assert 20 < p_right < 60, (m, "V100 1/10 right", p_right)
    print("PASS", f"V100{m}", "power slide 1/10 right", f"60->{p_right}")

    # 1/10-stop proportional horizontal slide left
    v100_slide(b, c, y, [180, 168, 156, 144, 132, 120], dt=40)
    p_left = u.mem_read(row0, 1)[0]
    assert p_right < p_left <= 100, (m, "V100 1/10 left", p_right, p_left)
    print("PASS", f"V100{m}", "power slide 1/10 left", f"{p_right}->{p_left}")

    # Fast fling right / left edge clamp to [20, 100]
    u.mem_write(row0, bytes([50]))
    v100_slide(b, c, y, [160, 220, 280, 350], dt=10)
    assert u.mem_read(row0, 1)[0] == 20, (m, "V100 max clamp", u.mem_read(row0, 1)[0])
    v100_slide(b, c, y, [240, 180, 120, 60], dt=10)
    assert u.mem_read(row0, 1)[0] == 100, (m, "V100 min clamp", u.mem_read(row0, 1)[0])
    print("PASS", f"V100{m}", "power fling end-stop clamp 20..100")

    # 1/3-stop horizontal slide
    u.mem_write(THIRD_V100, b"\x01")
    u.mem_write(row0, bytes([60]))
    v100_slide(b, c, y, [120, 155, 190, 225, 260], dt=20)
    p_third = u.mem_read(row0, 1)[0]
    assert 20 <= p_third < 60, (m, "V100 1/3 right", p_third)
    print("PASS", f"V100{m}", "power slide 1/3 right", f"60->{p_third}")


def main():
    for model in (0, 1):
        run_it(model)
    for m in "CFNOS":
        run_v100(m)


if __name__ == "__main__":
    run_suite(__file__, main)
