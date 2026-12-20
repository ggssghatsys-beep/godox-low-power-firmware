"""Check rendered header and both Step controls on hotshoe and RX."""
from suite_guard import run_suite

from test_drawer import board, frame, H, paths

out = H / "output/step"
out.mkdir(exist_ok=True)

def main():
    for r in (0, 1):
        for role in (0, 2, 1):
            for mode in ((2, 0) if role == 1 else (2, 0, 1)):
                b = board(r, role, mode, path=H / "output/it" / paths[r])
                b.dir = out
                b.capture(f"{r}-{role}-{mode}")

                def header():
                    return frame(b).crop((132, 2, 181, 27)).tobytes()

                if mode == 2 and role == 0:
                    ref = header()
                assert ref == header() and max(ref) == 255
                for y, v in [(63, 0), (137, 1)]:
                    b.tap(155, 14)
                    b.settle(4)
                    assert b.read(0x1000FDA3) == 2
                    b.tap(240, y)
                    b.settle(3)
                    assert b.get(0x20000115) == v, (r, role, mode, y, b.get(0x20000115))
                    if b.read(0x1000FDA3):
                        b.tap(284, 14)
                        b.settle(4)
                    assert not b.read(0x1000FDA3) and header() == ref
                print("PASS Step", r, role, mode, flush=True)
                if role == 1:
                    b.drag(155, 14, 155, 155)
                    assert b.get(0x20000DB4) and not b.read(0x1000FDA3)


if __name__ == "__main__":
    run_suite(__file__, main)
