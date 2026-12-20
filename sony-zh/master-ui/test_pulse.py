"""Receiver: actual Multi +/- events, slider, Gr caps and first paint."""
from suite_guard import run_suite

from testit import board, H, paths


def main():
    for r in (0, 1):
        b = board(r, 0, 2, path=H / "output/it" / paths[r])
        b.dir = (H / "output/it" / paths[r]).parent / "screens"
        b.dir.mkdir(exist_ok=True)
        cell = 0x1000FF35
        for a, v in [
            (0x20000828, 4),
            (0x2000082A, 10),
            (0x20000B3B, 1),
            (cell, 100),
            (0x1000FDA2, 100),
        ]:
            b.set(a, v)
        b.scene(2)
        b.touch(0, 0, 2)
        b.settle(2)
        b.capture("Multi-RX-1024")
        assert b.get(0x20000E40, 2) == 1024, b.get(0x20000E40, 2)
        for thirds, d in [(1, 3), (0, 1)]:
            b.set(0x20000115, thirds)
            for cap in (100, 90, 80, 70):
                b.set(0x1000FDA2, cap)
                b.set(cell, cap)
                for x, v in [(285, cap - d), (36, cap), (36, cap)]:
                    b.tap(x, 122)
                    assert b.get(cell) == v, (r, cap, d, x, v, b.get(cell))
        for grid in (1, 0):
            b.set(0x20000115, grid)
            b.set(0x1000FDA2, 100)
            b.set(cell, 20)
            b.call(0x8059290)
            b.settle(2)
            b.drag(295, 151, 22, 151)
            assert b.get(cell) == 100
            b.drag(22, 151, 295, 151)
            assert b.get(cell) == 20
        print("PASS RX", r)


if __name__ == "__main__":
    run_suite(__file__, main)
