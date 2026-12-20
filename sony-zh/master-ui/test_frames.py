"""Replay timer-driven refreshes without forcing a redraw between touches."""
from suite_guard import run_suite

import hashlib
import json
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R2
from testv import Board, cfg, S, H


def run(m, c):
    b = Board(m, (H / "output/v100" / c["name"]).read_bytes())
    n = 0
    path = H / "output/v100" / c["name"]
    paint = json.loads(path.with_suffix(".json").read_text())["symbols"]["display"]
    # Full RGB565 frames captured before B2, after B1/B3/B4. Include all
    # headers, clipped rows, badges, outlines and native footer pixels.
    golden = dict(
        C='fadfe538176283ac7b4504b1f642823ca78fd44be9ddb8a9321f35346b66c5aa',
        F='da92f99ff3c29d1179c2165b2fb872330245348903d94986fca0dc42c762c189',
        N='ebea45a920e0d9cb1d9be9fe7962947932d8ad49994e9b5cf5cefc8b3068cb8a',
        O='756effb7bf97cdec4cc5d21fb48ee19d11ef747cf9601ef7ef40238709438244',
        S='ebea45a920e0d9cb1d9be9fe7962947932d8ad49994e9b5cf5cefc8b3068cb8a',
    )
    sequence = hashlib.sha256()
    raw = []

    def before_flush(cpu, *_):
        pixels = cpu.reg_read(UC_ARM_REG_R2)
        raw.append(bytes(cpu.mem_read(pixels, 480 * 360 * 2)))

    b.u.hook_add(UC_HOOK_CODE, before_flush, begin=paint, end=paint)
    b.u.ctl_remove_cache(paint, paint+4)

    def feed(x, y, down=1):
        nonlocal n
        b.call(c["tick"], 16)
        b.feed("touch", down, x, y)
        b.call(c["anim"], 0)
        raw.clear()
        b.frames.clear()
        b.call(b.refresh, b.timer)
        assert len(raw) == len(b.frames)
        for native, frame in zip(raw, b.frames):
            assert native == frame, (m, n, 'late composition')
            sequence.update(hashlib.sha256(frame).digest())
            n += 1
            px = memoryview(frame).cast("H")
            if b.u.mem_read(S + 75, 1)[0] == 1:
                for line in range(130, 212):
                    for l, r in [(2, 238), (242, 478)]:
                        assert 0 not in px[line * 480 + l : line * 480 + r], (
                            m,
                            n,
                            line,
                        )
            else:
                offset = b.u.mem_read(S + 80, 1)[0]
                for line in range(42, 296):
                    if 2 <= (line - 42 + offset) % 86 < 80:
                        # The 108 px Count/Hz tile ends before the two-pixel
                        # outer border, just like the native Gr row.
                        for l, r in [(46, 368), (370, 478)]:
                            assert 0 not in px[line * 480 + l : line * 480 + r], (
                                m,
                                n,
                                line,
                                offset,
                            )

    def tap(x, y):
        feed(x, y)
        feed(x, y, 0)

    feed(0, 0, 0)
    tap(24, 82 + 86 * c["shift"])
    if not b.rd(S + 64) & 0x10000:
        tap(24, 82 + 86 * c["shift"])
    for _ in range(2):
        tap(427, 82 + 86 * c["shift"])
        assert b.u.mem_read(S + 75, 1)[0] == 1
        for x in (360, 120):
            for y in (240, 235, 218, 204, 172, 143, 130, 155, 179, 198, 228, 240):
                feed(x, y)
            feed(x, 240, 0)
        # Fast wheel flick and immediate reversal, followed by a stationary hold.
        for y in (282, 162, 52, 210, 288):
            feed(353, y)
        feed(353, 288, 0)
        for _ in range(3):
            feed(353, 288, 0)
            assert not b.frames, (m, "idle Hz redraw")
        tap(240, 330)
        assert not b.u.mem_read(S + 75, 1)[0]
    for y in (253, 233, 216, 190, 179, 162, 145, 126, 113, 86, 120, 161, 195, 232):
        feed(233, y)
    feed(233, 232, 0)
    for points in ((284, 171, 53), (52, 178, 284), (285, 61), (60, 290)):
        for y in points:
            feed(222, y)
        for _ in range(10):
            feed(222, y, 0)
    assert n == 122 and sequence.hexdigest() == golden[m], (m, n, sequence.hexdigest())
    print("PASS", m, n, "frames", flush=True)


def main():
    for m, c in cfg.items():
        run(m, c)


if __name__ == "__main__":
    run_suite(__file__, main)
