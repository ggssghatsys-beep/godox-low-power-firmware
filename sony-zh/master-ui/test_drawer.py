"""Check the ARM encoder, actual visible white borders and unforced LCD updates."""
from suite_guard import run_suite

import json
import struct
from testit import launch, drawer, press, W, H
from PIL import Image
from uiscan import board
from build import paths

out = H / "output/drawer"
out.mkdir(exist_ok=True, parents=True)


def frame(b):
    return Image.frombytes("RGB", (320, 172), bytes(b.frame), "raw", "BGR;16")


def check(b, k, name):
    grid = b.get(0x20000C88, 4)
    first = b.call(0x804CBC0, grid, 0)
    y0 = struct.unpack("<h", b.u.mem_read(first + 22, 2))[0]
    img = frame(b)
    found = []
    for i in range(11 if b.get(0x20000BE3) == 1 else 10):
        x, y = 10 + 155 * (i % 2), y0 + 81 * (i // 2)
        if i == 10:
            y = y0 + 388
        h = 54 if i >= 8 else 71
        if y < 0 or y + h > 172:
            continue
        if all(
            img.getpixel((x + j, y + dy)) == (255, 255, 255)
            for j in (22, 70, 120)
            for dy in (0, h - 1)
        ):
            found.append(i)
    img.save(out / (name + ".png"))
    assert found == [k], (name, found, k, y0)
    # The actual LCD frame above must already match a complete redraw inside
    # the card grid. The auto-hiding scrollbar is outside the comparison.
    b.capture(name + "-redraw")
    assert (
        img.crop((10, 0, 310, 172)).tobytes()
        == frame(b).crop((10, 0, 310, 172)).tobytes()
    ), name


def walk(r, m, brand, role):
    b = board(r, role, m, path=H / "output/it" / paths[r], mount=brand)
    b.dir = out
    drawer(b, 0)
    order = list(range(11))
    if m == 2 or brand == 6 or role != 1:
        order.remove(8)
    if role != 1:
        order = [0, 1, 2, 3, 4, 7, 9]
    if r and brand == 6 and role == 1:
        assert not b.call(0x804CBC0, b.get(0x20000C88, 4), 8)
    pos = order.index(4)
    moves = [1] * len(order) + [-1] * (pos + 1)
    log = []
    for j, d in enumerate(moves):
        pos = (pos + d) % len(order)
        k = order[pos]
        b.poll(d)
        b.settle(3)
        check(b, k, f"{r}-{m}-{brand}-s{role}-{j:02d}-item{k}")
        log.append(k)
    assert log[-1] == (10 if role == 1 else 9)
    press(b)
    b.settle(3)
    assert b.read(0x1000FDA3) == 2
    b.tap(284, 14)
    b.settle(3)
    assert not b.read(0x1000FDA3)
    b.poll(-1)
    b.settle(3)
    check(b, order[-2], f"{r}-{m}-{brand}-s{role}-return")
    print("PASS", r, m, brand, role, log, "SET Step and return", flush=True)
    return log


def enter(r, m, k):
    b = launch(r, m)
    b.dir = out
    drawer(b, 0)
    for i in range(4, k):
        b.poll(1)
    b.settle(3)
    name = f"{r}-{m}-enter{k}"
    check(b, k, name)
    shoot = b.read(0x1000FF84)
    press(b)
    b.settle(4)
    if k == 5:
        assert b.read(W + 73) == 1 if m == 2 else b.read(0x1000FDA3) == 3
    if k == 6:
        assert b.read(0x1000FCDA) == 5 if r else b.read(0x1000FA78, 4)
    if k == 8:
        assert (b.read(0x1000FF84) == 165) != (shoot == 165)
    frame(b).save(out / (name + "-opened.png"))
    print("PASS SET", r, m, k, flush=True)


def main():
    results = {}
    for r in (0, 1):
        for m, brand, role in (
            (0, 3, 1),
            (2, 3, 1),
            (0, 6, 1),
            (2, 3, 0),
            (2, 3, 2),
            (0, 3, 0),
            (0, 3, 2),
        ):
            results[f"{r}-{m}-{brand}-{role}"] = walk(r, m, brand, role)
        for m, k in ((0, 8), (2, 5), (2, 6), (0, 5), (0, 6)):
            enter(r, m, k)
    (out / "orders.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    run_suite(__file__, main)
