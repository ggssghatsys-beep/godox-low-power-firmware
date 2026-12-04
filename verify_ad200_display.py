"""Exercise the AD200Pro II V1.05 M screen and capture its native LCD pixels."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import json
import struct
import zlib

from unicorn import Uc, UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_MCLASS, UC_MODE_THUMB
from unicorn.arm_const import (
    UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3,
    UC_ARM_REG_SP, UC_CPU_ARM_CORTEX_M4,
)

from ad200_duration_display import APPROXIMATION, FIRST_ESTIMATED_CODE
from firmware_work import SPECS
from patch import read_original


WIDTH = HEIGHT = 240
STOP = 0x09000000
MODE = 0x20000004
MANUAL = 0x20000010
MULTI = 0x20000011
HEAD = 0x20000093
HEAD_STATUS = 0x20000095
POWER_DISPLAY = 0x200009ba
LABELS = {
    "numerator": 0x2000038c, "slash": 0x20000390, "denominator": 0x20000384,
    "fine_step": 0x20000388, "duration": 0x200003a0,
}


class AD200Display:
    def __init__(self, data, wireless=True):
        self.cpu = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        self.cpu.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_M4)
        for start, size in ((0x08000000, 0x100000), (0x20000000, 0x40000),
                            (0x10000000, 0x10000), (STOP, 0x1000)):
            self.cpu.mem_map(start, size)
        self.cpu.mem_write(SPECS["AD200"][0], data)
        self.cpu.reg_write(UC_ARM_REG_SP, 0x1000f000)
        self.cpu.emu_start(0x0800c191, 0x0800c248, count=3_000_000)
        assert self.cpu.reg_read(UC_ARM_REG_PC) == 0x0800c248

        self.byte(MODE, 1)
        self.byte(MODE + 4, int(wireless))
        self.byte(HEAD, 1)
        self.call(0x0802dda8)  # lv_init
        display = self.call(0x0803373c)
        self.call(0x0803377c)
        self.call(0x0803b0e8)  # Create the normal screen and its labels.
        self.call(0x08029084, self.word(0x2000033c))  # Load the screen.
        self.timer = self.word(display + 4)
        self.refresh = self.word(self.timer + 8) & ~1
        self.driver = self.word(display)
        self.flush = self.word(self.driver + 0x14) & ~1
        buffer = self.word(self.driver + 0x0c)
        self.cpu.mem_write(buffer + 4, bytes(4))  # Use a single LCD buffer.
        self.cpu.mem_write(buffer + 8, struct.pack("<I", self.word(buffer)))
        self.pixels = bytearray(WIDTH * HEIGHT * 2)

    def word(self, address):
        return struct.unpack("<I", self.cpu.mem_read(address, 4))[0]

    def byte(self, address, value):
        self.cpu.mem_write(address, bytes([value]))

    def call(self, address, *args):
        for register, value in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), args):
            self.cpu.reg_write(register, value)
        self.cpu.reg_write(UC_ARM_REG_SP, 0x1000f000)
        self.cpu.reg_write(UC_ARM_REG_LR, STOP | 1)
        self.cpu.emu_start(address | 1, STOP, count=15_000_000)
        assert self.cpu.reg_read(UC_ARM_REG_PC) == STOP, hex(address)
        return self.cpu.reg_read(UC_ARM_REG_R0)

    def text(self, slot):
        label = self.word(slot)
        if self.word(label + 0x1c) & 1:  # LV_OBJ_FLAG_HIDDEN
            return ""
        string = self.word(label + 0x24)
        return bytes(self.cpu.mem_read(string, 32)).split(b"\0", 1)[0].decode()

    def update(self, head, code, decimal=False, mode=1, hss=False, head_status=0):
        self.byte(MODE, mode | (0x10 if hss else 0))
        self.byte(MANUAL, code)
        self.byte(MULTI, code)
        self.byte(HEAD, head)
        self.byte(HEAD_STATUS, head_status)
        self.byte(POWER_DISPLAY, int(decimal))
        self.call(0x080373dc)  # Dispatch the native M, Multi, or TTL refresh.
        return {name: self.text(slot) for name, slot in LABELS.items()}

    def render(self):
        def flush(cpu, address, size, user_data):
            area = cpu.reg_read(UC_ARM_REG_R1)
            pixels = cpu.reg_read(UC_ARM_REG_R2)
            x0, y0, x1, y1 = struct.unpack("<4h", cpu.mem_read(area, 8))
            assert 0 <= x0 <= x1 < WIDTH and 0 <= y0 <= y1 < HEIGHT
            row_bytes = 2 * (x1 - x0 + 1)
            for row in range(y0, y1 + 1):
                start = 2 * (row * WIDTH + x0)
                self.pixels[start:start + row_bytes] = cpu.mem_read(pixels, row_bytes)
                pixels += row_bytes
            cpu.reg_write(UC_ARM_REG_PC, 0x08028f75)  # Native lv_disp_flush_ready.

        hook = self.cpu.hook_add(UC_HOOK_CODE, flush, begin=self.flush, end=self.flush)
        try:
            self.call(self.refresh, self.timer)
        finally:
            self.cpu.hook_del(hook)
        return bytes(self.pixels)

    def bounds(self, name):
        label = self.word(LABELS[name])
        return struct.unpack("<4h", self.cpu.mem_read(label + 0x14, 8))

    def check_lcd_orientation(self):
        assert self.word(self.driver) == WIDTH | (HEIGHT << 16)
        assert self.word(self.driver + 0x10) & 0x30 == 0  # LVGL rotation field
        commands = []

        def record(cpu, address, size, user_data):
            if address == 0x08013488:
                commands.append((cpu.reg_read(UC_ARM_REG_R0), []))
            elif address == 0x080134e0:
                commands[-1][1].append(cpu.reg_read(UC_ARM_REG_R0))
            cpu.reg_write(UC_ARM_REG_PC, cpu.reg_read(UC_ARM_REG_LR))

        # Intercept LCD bus writes, panel reset, delays and the initial fill.
        hooks = [self.cpu.hook_add(UC_HOOK_CODE, record, begin=address, end=address)
                 for address in (0x08013488, 0x080134e0, 0x080132a4, 0x0801d94a, 0x08013234)]
        try:
            self.call(0x080132dc)
        finally:
            for hook in hooks:
                self.cpu.hook_del(hook)
        assert [data for command, data in commands if command == 0x36] == [[0]]

    def check_approximation_glyph(self):
        label = self.word(LABELS["duration"])
        font = self.call(0x080315ca, label, 0)
        descriptor = 0x20030000
        assert self.call(0x0802c252, font, descriptor, ord(APPROXIMATION), ord("1")) == 1
        fallback = self.word(descriptor)
        assert fallback == self.word(font + 20) and fallback != font
        assert struct.unpack("<5h", self.cpu.mem_read(descriptor + 4, 10)) == (14, 12, 9, 0, 3)
        bitmap = self.call(0x0802c24a, fallback, ord(APPROXIMATION))
        assert bitmap and any(self.cpu.mem_read(bitmap, 54))


def power_text(code, decimal):
    if decimal:
        return {"numerator": "", "slash": "", "denominator": "10" if code == 0 else
                f"{(100 - code) // 10}.{(100 - code) % 10}", "fine_step": ""}
    return {"numerator": "1", "slash": "/", "denominator": str(1 << ((code + 9) // 10)),
            "fine_step": f"0.{(100 - code) % 10}" if code % 10 else ""}


def write_png(path, pixels):
    rgb = bytearray()
    for (value,) in struct.iter_unpack("<H", pixels):
        rgb.extend((((value >> 11) & 31) * 255 // 31, ((value >> 5) & 63) * 255 // 63,
                    (value & 31) * 255 // 31))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    stride = WIDTH * 3
    scanlines = b"".join(b"\0" + rgb[start:start + stride] for start in range(0, len(rgb), stride))
    header = struct.pack(">2I5B", WIDTH, HEIGHT, 8, 2, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
                     + chunk(b"IDAT", zlib.compress(scanlines)) + chunk(b"IEND", b""))


def verify_display(original, candidate, previous=None, output=None):
    stock, patched = AD200Display(original), AD200Display(candidate)
    assert patched.cpu.mem_read(0x0800c000, 0x260) == original[:0x260]
    stock.check_lcd_orientation()
    patched.check_lcd_orientation()
    patched.check_approximation_glyph()
    samples = []
    for head, head_status in ((0, 0), (1, 0), (2, 0), (3, 0), (4, 0), (4, 0x44)):
        stock_limit = 90 if head in (1, 2, 3) else 80
        for decimal in (False, True):
            last_duration = 0
            for code in range(101):
                current = patched.update(head, code, decimal, head_status=head_status)
                expected = power_text(code, decimal)
                assert all(current[key] == value for key, value in expected.items()), current
                prefix = f"t0.1 {APPROXIMATION}1/" if code >= FIRST_ESTIMATED_CODE else "t0.1 1/"
                assert current["duration"].startswith(prefix), (head, head_status, code, current)
                duration = int(current["duration"].removeprefix(prefix))
                assert duration > 0
                prior = None
                if code <= stock_limit:
                    prior = stock.update(head, code, decimal, head_status=head_status)
                    assert prior == current, (head, head_status, decimal, code, prior, current)
                else:
                    assert duration >= last_duration, (head, head_status, code, last_duration, duration)
                if code in (0, 1, 69, 70, 71, 79, 80, 81, 89, 90, 91, 95, 99, 100):
                    samples.append(dict(head=head, head_status=head_status, decimal=decimal,
                                        power_code=code, stock=prior, candidate=current))
                last_duration = duration

    legacy = AD200Display(previous) if previous else None
    lcd = {}
    for code in (0, 70, 80, 87, 90, *range(91, 101), 87):
        for decimal in (False, True):
            key = f"{code:03d}-{'decimal' if decimal else 'fraction'}"
            current = patched.update(1, code, decimal)
            pixels = patched.render()
            if code <= 90:
                stock.update(1, code, decimal)
                stock_pixels = stock.render()
                assert pixels == stock_pixels, (code, decimal)
                if output:
                    write_png(output / f"stock-{key}.png", stock_pixels)
            elif legacy:
                unmarked = dict(current, duration=current["duration"].replace(APPROXIMATION, "", 1))
                assert legacy.update(1, code, decimal) == unmarked
                before_pixels = legacy.render()
                assert pixels[:200 * WIDTH * 2] == before_pixels[:200 * WIDTH * 2]
                if output:
                    write_png(output / f"previous-{key}.png", before_pixels)
            bounds = {key: patched.bounds(key) for key, value in current.items() if value}
            assert all(0 <= x0 <= x1 < WIDTH and 0 <= y0 <= y1 < HEIGHT
                       for x0, y0, x1, y1 in bounds.values()), (code, decimal, bounds)
            if code > 90 and "fine_step" in bounds:
                assert bounds["denominator"][3] < bounds["fine_step"][1]
                assert bounds["fine_step"][3] < bounds["duration"][1]
            if code >= FIRST_ESTIMATED_CODE:
                # At the stock label origin the two waves occupy separate rows.
                x, y, _, _ = bounds["duration"]
                start = (y + 6) * WIDTH * 2 + (x + 41) * 2
                rows = [pixels[start + row * WIDTH * 2:start + row * WIDTH * 2 + 24]
                        for row in range(9)]
                assert rows[4] == bytes(24)
                assert rows[:4] == rows[5:] and all(any(row) for row in rows[:4])
            lcd[key] = bounds
            if output:
                write_png(output / f"candidate-{key}.png", pixels)

    for head in range(5):
        for decimal in (False, True):
            assert APPROXIMATION in patched.update(head, 100, decimal)["duration"]
            assert patched.update(head, 100, decimal, hss=True) == stock.update(head, 100, decimal, hss=True)
            assert patched.text(LABELS["duration"]) == ""
            assert APPROXIMATION in patched.update(head, 100, decimal)["duration"]
            assert patched.update(head, 255, decimal)["duration"] == ""
            assert patched.update(head, 255, decimal) == stock.update(head, 255, decimal)
            assert patched.update(head, 255, decimal)["denominator"] == "OFF"
            assert patched.update(head, 80, decimal) == stock.update(head, 80, decimal)
            assert patched.update(head, 255, decimal) == stock.update(head, 255, decimal)

    # Multi uses the same labels with its own pre-existing geometry and whole-step formatter.
    for decimal in (False, True):
        assert APPROXIMATION in patched.update(1, 100, decimal)["duration"]
        multi = patched.update(1, 100, decimal, mode=2)
        assert multi["denominator"] == ("0.0" if decimal else "1024")
        assert multi["fine_step"] == multi["duration"] == ""
        patched.render()
        if not decimal:
            assert patched.bounds("numerator")[0] >= 0
            assert patched.bounds("denominator")[2] < WIDTH
        assert APPROXIMATION in patched.update(1, 100, decimal)["duration"]
        assert patched.update(1, 100, decimal, mode=0)["duration"] == ""

    local = AD200Display(candidate, wireless=False)
    for code in (90, 91, 95, 100):
        for decimal in (False, True):
            assert local.update(1, code, decimal) == patched.update(1, code, decimal)
            local_pixels, receiver_pixels = local.render(), patched.render()
            assert local_pixels[75 * WIDTH * 2:] == receiver_pixels[75 * WIDTH * 2:]
            if output:
                key = f"{code:03d}-{'decimal' if decimal else 'fraction'}"
                write_png(output / f"wireless-off-{key}.png", local_pixels)

    if output:
        report = dict(stock_sha256=sha256(original).hexdigest(),
                      previous_sha256=sha256(previous).hexdigest() if previous else None,
                      candidate_sha256=sha256(candidate).hexdigest(), samples=samples, lcd_bounds=lcd)
        (output / "display-evidence.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.output:
        args.output.mkdir(parents=True, exist_ok=True)
    verify_display(read_original(args.original, SPECS["AD200"][2]), args.candidate.read_bytes(),
                   args.previous.read_bytes() if args.previous else None, args.output)
    print("Verified AD200Pro II native display, LCD bounds, HSS, and Multi")
