"""Unicorn verification of the sealed V1.18 image and workspace regressions."""
from argparse import ArgumentParser
from hashlib import md5, sha256
from importlib.util import module_from_spec, spec_from_file_location
from os import environ
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = Path(environ.get('IT32_FIXTURE_ROOT', HERE.parent)).resolve()
IMAGE = HERE / 'candidate/iT32_V1.18.bin'
PARENT = HERE.parent / 'role-cycle/candidate/iT32_V1.18.bin'
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT.parent / '2026-12-08/gen/work/toolchain'))


def load(name, path):
    spec = spec_from_file_location(name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


wake = load('halfshutter_fixture', ROOT / 'it32-master-relight/verify.py')
build = load('halfshutter_build', HERE / 'build.py')
audit = load('halfshutter_audit', HERE / 'audit.py')
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
from unicorn.arm_const import (
    UC_ARM_REG_C1_C0_2, UC_ARM_REG_FPEXC, UC_ARM_REG_LR, UC_ARM_REG_PC,
    UC_ARM_REG_R0,
)

F, lock, rtc, shoe = wake.F, wake.lock, wake.r, wake.shoe
AGE, IDLE, OWNER, SETTING = wake.AGE, wake.IDLE, wake.OWNER, wake.SETTING
CAMERA = 0x1000fa38
POWER = 0x1000ff20
MIRROR = 0x1000ffc1
HISTORY = CAMERA
ACTIVE_TICKS = CAMERA + 6
GRANT = 0x1000fa64
TICK = shoe.TICK
RESET = 0x0802ede8
SLOTS = audit.SLOTS


class Memory:
    """Normalize the two board models' memory APIs."""
    def __init__(self, board):
        self.board = board
        self.uc = board.uc if isinstance(board, shoe.Bench) else board.u

    def get(self, address, size=1):
        return int.from_bytes(self.uc.mem_read(address, size), 'little')

    def put(self, address, value, size=1):
        self.uc.mem_write(address, int(value).to_bytes(size, 'little'))


COUNTERS = ((AGE, 2, 437), (IDLE, 4, 34567), (0x20000ab1, 1, 4),
            (0x20000abe, 2, 1170), (0x20000b6e, 2, 3345), (0x20000120, 4, 678))


def ages(board):
    return tuple(Memory(board).get(a, n) for a, n, _ in COUNTERS)


def seed_ages(board, role):
    m = Memory(board)
    for address, size, value in COUNTERS:
        m.put(address, value, size)
    for address, value in ((OWNER, role + 1), (SETTING, 1), (0x200000d5, 7), (0x20001533, 1)):
        m.put(address, value)
    return ages(board)


def reset_ages(board):
    assert ages(board) == (0,) * len(COUNTERS), ages(board)


def b0(power=80, *, active=True, brand=1, group=False, slot=0, variant=0):
    packet = bytearray(24)
    packet[0] = 0xb0
    packet[1] = (4 if group else 0) | (16 if brand == 3 else 0)
    packet[2:4] = bytes((1, 1))
    packet[7:10] = bytes((1, 64 if active else 0, 1))
    for i in range(4):
        packet[14 + i * 2] = 1 if i == slot or brand == 3 else 2
        packet[15 + i * 2] = power
    packet[23] = variant
    return checksum(packet)


def checksum(packet):
    return bytes(packet) + bytes([(sum(packet) + 1) & 255])


def send(board, packet):
    if isinstance(board, shoe.Bench):
        for byte in packet:
            board.byte(byte)
        return
    for byte in packet:
        board.put(shoe.SR, 3, 4)
        board.put(shoe.DR, byte)
        wake.call(board, shoe.RX)
        board.put(shoe.SR, 2, 4)


def configure_camera(board, role, brand=1, slot=0, power=100, mode=1):
    m = Memory(board)
    for address, value in (
        (rtc.ROLE, role), (0x200000bd, role), (0x200000bc, brand), (0x200009f6, brand),
        (0x200000c8, slot), (0x200000c9, slot), (0x20000af9, mode),
        (0x20000afa + slot, mode), (POWER + slot, power), (MIRROR + 6 * slot, power),
        (0x20000115, 1), (0x20000a23, 1), (0x20000b0d, 1),
        (0x20000b44, 1), (0x20000b3c, 1), (0x20000b3c + slot, 1),
    ):
        m.put(address, value)


def package():
    image = IMAGE.read_bytes()
    reference = PARENT.read_bytes()
    assert sha256(reference).hexdigest() == build.PARENT_SHA256
    digest = sha256(image).hexdigest()
    assert IMAGE.with_name('SHA256SUMS.txt').read_text() == f'{digest}  {IMAGE.name}\n'
    assert len(image) == build.SIZE and md5(image[:build.SEAL]).digest() == image[build.SEAL:build.SEAL + 16]
    assert image[build.APP_SIZE:build.SEAL] == reference[build.APP_SIZE:build.SEAL]
    assert image[build.SEAL + 16:] == reference[build.SEAL + 16:]
    code, symbols = build.compile_overlay()
    patched = bytearray(reference)
    for address, before, after in build.patch_list(code, symbols):
        i = address - build.BASE
        assert reference[i:i + len(before)] == before
        patched[i:i + len(after)] = after
    patched[build.SEAL:build.SEAL + 16] = md5(patched[:build.SEAL]).digest()
    assert image == patched
    F.PINS[IMAGE] = digest
    print(f'PASS deterministic package {len(image)} bytes, SHA-256 {digest}, MD5 {image[build.SEAL:build.SEAL + 16].hex()}')
    for index, (start, end) in enumerate(zip(SLOTS, SLOTS[1:])):
        print(f'PASS X5 slot {index} [{start:#x}, {end:#x}) byte-identical, SHA-256 {sha256(image[start:end]).hexdigest()}')
    return symbols


def cold_init():
    s = wake.shoe_bench(IMAGE, 0, dark=False)
    m = Memory(s)
    s.uc.mem_write(CAMERA - 8, b'\xa5' * 24)
    pc = 0x0808b0c8
    # Execute the cold reservation wipe and its actual initialization trampoline.
    s.call(0x0808e180, end=pc)
    assert s.uc.reg_read(UC_ARM_REG_PC) == pc
    assert bytes(s.uc.mem_read(CAMERA - 8, 24)) == b'\xa5' * 8 + b'\xff' * 6 + b'\0' * 2 + b'\xa5' * 8
    m.put(CAMERA + 5, 0)
    s.uc.mem_write(HISTORY, b'\x5a' * 5)
    m.put(rtc.ROLE, 3)
    s.call(TICK)
    assert bytes(s.uc.mem_read(HISTORY, 7)) == b'\xff' * 5 + b'\x03\x00'
    print('PASS cold CCM init, neighboring bytes, and role-change history reset')


POWER_ROUTES = (
    ('Canon group', 1, 0, 1, True, 0x0801d070, True),
    ('Canon group', 1, 3, 1, True, 0x0801d070, True),
    ('Canon single', 1, 0, 0, False, 0x0801d0d6, False),
    ('Canon single', 1, 3, 0, False, 0x0801d0d6, False),
    ('Fuji single', 5, 0, 0, False, 0x0801cf50, True),
    ('Fuji single', 5, 3, 1, False, 0x0801cf50, True),
    ('Sony single', 3, 0, 0, False, 0x0801cf9a, False),
    ('Sony single', 3, 3, 1, False, 0x0801cf9a, False),
    ('Sony group', 3, 0, 1, True, 0x0801cfe6, False),
    ('Sony group', 3, 3, 1, True, 0x0801cfe6, False),
)


def power_matrix():
    cases = (
        (100, [80, 80], [100, 100]), (90, [80, 80], [90, 90]), (83, [80], [83]),
        (100, [90, 90], [100, 100]), (100, [70, 70], [100, 100]),
        (100, [80, 70], [100, 70]), (100, [80, 60], [100, 60]),
        (100, [90, 80], [100, 80]), (100, [90, 70], [100, 70]),
        (100, [77, 70], [77, 70]), (100, [0], [0]), (30, [255], [100]),
        (255, [80], [80]),
    )
    for name, brand, role, slot, group, hook, mirror in POWER_ROUTES:
        for local, incoming, expected in cases + ((100, [80], [80]),):
            manual = (local, incoming, expected) != (100, [80], [80])
            s = wake.shoe_bench(IMAGE, role, dark=False)
            m = Memory(s)
            configure_camera(s, role, brand, slot, local, int(manual))
            hit = []
            s.at(hook, lambda: hit.append(hook))
            for i, (power, want) in enumerate(zip(incoming, expected), 1):
                send(s, b0(power, brand=brand, group=group, slot=slot))
                assert s.bus == [0xb0] * i and len(hit) == i, (name, role, incoming, s.bus, hit)
                assert m.get(POWER + slot) == want, (name, role, local, incoming, i, want, m.get(POWER + slot))
                assert m.get(HISTORY + slot) == min(100, power)
                if mirror:
                    assert m.get(MIRROR + 6 * slot) == want
        print(f'PASS {name} role={role} slot={slot} site={hook:#010x}, {len(cases) + 1} power sequences')
    s = wake.shoe_bench(IMAGE, 3, dark=False)
    m = Memory(s)
    for slot, incoming, want in ((0, 90, 100), (1, 80, 100), (0, 80, 80)):
        configure_camera(s, 3, 3, slot)
        send(s, b0(incoming, brand=3, slot=slot))
        assert m.get(POWER + slot) == want
    configure_camera(s, 3, 3, 6)
    send(s, b0(90, brand=3, slot=6))
    assert m.get(HISTORY) == 90 and m.get(POWER + 6) == 100
    print('PASS B0 camera history is per slot, including the out-of-range slot-key fallback')


def downstream_power():
    # Canon's M mirror had a second writer that copied even a stale mirror
    # after a B0 that omitted the group. Trace that path with inconsistent data.
    for role in (0, 3):
        s = wake.shoe_bench(IMAGE, role, dark=False)
        m = Memory(s)
        configure_camera(s, role, slot=0)
        m.put(MIRROR, 80)
        m.put(0x20000afa + 1, 1)
        m.put(POWER + 1, 90)
        send(s, b0(80, group=True, slot=1))
        assert m.get(POWER) == 100 and m.get(MIRROR) == 80
        assert m.get(POWER + 1) == 90 and m.get(MIRROR + 6) == 90

    for brand in (0, 1, 2, 3, 4, 5, 6, 7):
        s = wake.shoe_bench(IMAGE, 0, dark=False)
        m = Memory(s)
        configure_camera(s, 0, brand)
        m.put(0x20000af9, 0x11)
        send(s, b0(80, brand=brand))
        assert m.get(POWER) == 100, (brand, m.get(POWER))
    s = wake.shoe_bench(IMAGE, 0, dark=False)
    m = Memory(s)
    configure_camera(s, 0, 2)
    m.put(0x20000af9, 0x11)
    s.call(0x0801fca4)
    assert m.get(POWER) == 40  # OEM HSS action still runs through its original path.
    print('PASS downstream writers, Canon omitted group, all brand codes, and native HSS cap outside B0')


def foreground_camera():
    for role in (0, 3):
        for brand in (1, 3, 5):
            for dark in (False, True):
                s = wake.shoe_bench(IMAGE, role, dark)
                m = Memory(s)
                configure_camera(s, role, brand)
                saved = seed_ages(s, role)
                inactive, active = b0(active=False, brand=brand), b0(brand=brand)
                send(s, inactive)
                assert ages(s) == saved and m.get(lock.JOB) != 0xa7
                send(s, active[:-1] + bytes([active[-1] ^ 1]))
                assert ages(s) == saved and m.get(lock.JOB) != 0xa7
                send(s, active)
                reset_ages(s)
                assert m.get(POWER) == 100 and (m.get(lock.JOB) == 0xa7) == dark
                assert (m.get(lock.FLAGS) & 0x20 != 0) == dark
                wake.service(s)
                assert (41 in s.lcd) == dark and m.get(lock.PWM, 4) == 28
                saved = seed_ages(s, role)
                send(s, active)
                send(s, b0(83, brand=brand, variant=1))
                assert ages(s) == saved and m.get(lock.JOB) != 0xa7
            print(f'PASS B0 role={role} brand={brand}, lit/dark rising edge, checksum, identical/changed keepalive and LCD')
        s = wake.shoe_bench(IMAGE, role)
        m = Memory(s)
        configure_camera(s, role, 5)
        frame = bytearray(b0(brand=5)[:-1])
        frame[3] = frame[7] = 0  # OEM Fuji early return at 0x08028ed2.
        path = []
        s.at(0x08028ed2, lambda: path.append(True))
        seed_ages(s, role)
        send(s, checksum(frame))
        assert path and m.get(lock.JOB) == 0xa7 and m.get(POWER) == 100
        reset_ages(s)
        print(f'PASS Fuji special B0 parser branch wakes role={role}')


def light_silence():
    for role in (0, 3):
        for ticks in (99, 100):
            s = wake.shoe_bench(IMAGE, role, dark=False)
            m = Memory(s)
            configure_camera(s, role)
            m.put(0x20001532, 0)
            m.put(0x40020010, 0x300, 4)
            send(s, b0())
            m.put(shoe.SCREEN_COUNT, 1499, 4)
            s.call(TICK)
            s.call(lock.DISPLAY)
            assert m.get(lock.FLAGS) & 16 and m.get(ACTIVE_TICKS) == 99
            for _ in range(ticks - 1):
                s.call(TICK)
            saved = seed_ages(s, role)
            send(s, b0())
            assert (m.get(lock.JOB) == 0xa7) == (ticks == 100)
            if ticks == 99:
                assert ages(s) == saved
                send(s, b0(active=False))
                assert ages(s) == saved and m.get(ACTIVE_TICKS) == 0
                send(s, b0())
            reset_ages(s)
            wake.service(s)
            assert 41 in s.lcd
        print(f'PASS light-sleep role={role}, active through blanking, 99/100-tick boundary and true falling/rising edge')


def spi_chatter():
    for role in (0, 3, 4):
        for dark in (True, False):
            for command, length in zip(range(0xb1, 0xb9), (3, 4, 3, 3, 3, 9, 3, 3)):
                s = wake.shoe_bench(IMAGE, role, dark)
                m = Memory(s)
                configure_camera(s, role, 3)
                m.put(0x20000ae3, 1)  # Reproduce the parent's generic activity gate.
                saved = seed_ages(s, role)
                send(s, checksum(bytes([command]) + bytes(length - 2)))
                assert s.bus == [command] and ages(s) == saved and m.get(lock.JOB) != 0xa7
                wake.service(s)
                assert ages(s) == saved and 41 not in s.lcd
        print(f'PASS complete SPI2 B1–B8 with OEM metering latched, lit/dark role={role}')

def shutter():
    cases = ('unarmed', 'B6 only', 'PB15 high', 'selected', 'late deselect',
             'pending PC13', 'disabled', 'TTL', 'M')
    for role in (0, 3, 4):
        for dark in (True, False):
            for case in cases:
                s = wake.shoe_bench(IMAGE, role, dark)
                m = Memory(s)
                saved = seed_ages(s, role)
                for address in (0x20000b44, 0x20000b3c, 0x20000b3d):
                    m.put(address, int(case != 'disabled'))
                if case != 'unarmed':
                    s.wake_frame()
                    assert ages(s) == saved and m.get(lock.JOB) != 0xa7
                m.put(0x20000af9, int(case == 'M'))
                m.put(0x40020410, 0x8000 if case == 'PB15 high' else 0, 4)
                m.put(shoe.PINS, 0x1000 if case in ('selected', 'late deselect') else 0x3000, 4)
                output = []
                for driver in (0x0800ed1c, 0x08010888, 0x08013e14):
                    s.stub(driver, lambda driver=driver: output.append(driver))
                if case == 'late deselect':
                    s.at(0x08017f24, lambda: m.put(shoe.PINS, 0x3000, 4))
                if case != 'B6 only':
                    pending = [0xa000 if case == 'pending PC13' else 0x8000]
                    s.uc.hook_add(UC_HOOK_MEM_READ, lambda *_: m.put(shoe.PR, pending[0], 4),
                                  begin=shoe.PR, end=shoe.PR)
                    s.uc.hook_add(UC_HOOK_MEM_WRITE, lambda u,k,a,n,v,d: pending.__setitem__(0, pending[0] & ~v),
                                  begin=shoe.PR, end=shoe.PR)
                    s.call(shoe.EXTI)
                    assert not pending[0]
                accepted = role in (0, 3) and case in ('TTL', 'M')
                if accepted:
                    assert output == [0x0800ed1c if case == 'TTL' else 0x08010888], output
                    reset_ages(s)
                else:
                    assert ages(s) == saved, (role, dark, case, ages(s), saved)
                assert (m.get(lock.JOB) == 0xa7) == (accepted and dark)
                wake.service(s)
                assert (41 in s.lcd) == (accepted and dark)
                assert m.get(lock.PWM, 4) == (28 if accepted or not dark else 0)
        print(f'PASS EXTI15 role={role}, lit/dark TTL, M and seven nonqualifying paths')


def foreground_inputs():
    down = wake.PACKET
    drag = down[:3] + bytes([0x80]) + down[4:]
    lift = down[:3] + bytes([0x40]) + down[4:]
    bad_x = down[:5] + bytes([2]) + down[6:]
    bad_y = down[:3] + bytes([1]) + down[4:]
    for role in (0, 3, 4):
        for dark in (True, False):
            for case in ('tap', 'drag', 'lift', 'empty lift', 'SET', 'PA8', 'PA9',
                         'bare zero', 'bad x', 'bad y', 'failed I2C', 'dial', 'thermal', 'notify', 'chord'):
                b = wake.board(IMAGE, role)
                if dark:
                    lock.blank(b)
                if case in ('drag', 'lift', 'empty lift'):
                    lock.touch(b, down)
                    if dark:
                        wake.service(b)
                        lock.blank(b)
                saved = seed_ages(b, role)
                if case in ('tap', 'drag', 'lift', 'empty lift', 'bare zero', 'bad x', 'bad y', 'failed I2C'):
                    packet = {'drag': drag, 'lift': lift, 'empty lift': bytes(15),
                              'bare zero': bytes(15), 'bad x': bad_x, 'bad y': bad_y}.get(case, down)
                    lock.touch(b, packet, case == 'failed I2C')
                elif case == 'SET':
                    lock.press(b)
                elif case in ('PA8', 'PA9', 'chord'):
                    b.call(0x0801e0f4)
                    b.put(0x40020010, b.get(0x40020010, 4) & ~(0x200 if case == 'chord' else 1 << int(case[-1])), 4)
                    if case == 'chord':
                        b.put(shoe.PINS, b.get(shoe.PINS, 4) & ~0x1000, 4)
                    for _ in range(4):
                        b.call(0x0801e0f4)
                elif case == 'dial':
                    lock.spin(b)
                elif case == 'thermal':
                    lock.thermal(b)
                else:
                    lock.storm(b, 4)
                accepted = case in ('tap', 'drag', 'lift', 'empty lift', 'SET', 'PA8', 'PA9', 'chord')
                if accepted:
                    reset_ages(b)
                else:
                    assert ages(b) == saved, (role, dark, case, ages(b))
                assert (b.get(lock.JOB) == 0xa7) == (accepted and dark), (role, dark, case)
                wake.service(b)
                assert (41 in b.on) == (accepted and dark), (role, dark, case, b.on)
                assert b.get(lock.PWM, 4) == (28 if accepted or not dark else 0)
        print(f'PASS local inputs role={role} lit/dark, tap/drag/lift, SET/PA8/PA9, dial and invalid touch/notifications')


def stop_inputs():
    for role in (0, 3):
        for case in ('touch', 'SET', 'PA8', 'PA9', 'empty', 'bad coordinates', 'I2C failure',
                     'PC13', 'RTC dual-low', 'PC13+PB14', 'PC13 high'):
            b = wake.idle.deep.asleep(role, image=IMAGE)
            lcd, pwm = wake.observe_restart(b)
            saved = seed_ages(b, role)
            accepted = case in ('touch', 'SET', 'PA8', 'PA9')
            b.frame = wake.PACKET
            if case in ('touch', 'empty', 'bad coordinates', 'I2C failure'):
                if case == 'empty':
                    b.frame = bytes(15)
                if case == 'bad coordinates':
                    b.frame = wake.PACKET[:5] + bytes([2]) + wake.PACKET[6:]
                if case == 'I2C failure':
                    def fail(pc):
                        b.u.reg_write(UC_ARM_REG_R0, 1)
                        b.u.reg_write(UC_ARM_REG_PC, b.u.reg_read(UC_ARM_REG_LR))
                    b.at(0x0803ee28, fail)
                else:
                    b.at(0x0803ee28, b.bus)
                b.interrupt(irq=10, pins=0x3000)
            elif case == 'PC13+PB14':
                b.put(0x1000fa65, 1)
                b.put(0x1000fa66, 1)
                b.interrupt(irq=40, pins=0x1000)
            elif case == 'PC13 high':
                b.interrupt(irq=40, pins=0x3000)
            elif case == 'RTC dual-low':
                b.interrupt(irq=41, pins=0x1000)
                b.low_at = {0, 599}
            else:
                b.interrupt(irq=40, pins=0x1000 if case == 'PC13' else 0x3000)
                if case == 'SET':
                    b.pc_pins &= ~0x1000
                if case == 'PA8':
                    b.pa &= ~0x100
                if case == 'PA9':
                    b.pa &= ~0x200
            end = b.run(b.pc, wake.RESUME)
            assert b.get(GRANT) == int(accepted), (role, case, end, b.get(GRANT))
            if accepted:
                assert end == wake.RESUME
                reset_ages(b)
                assert wake.restore_and_service(b) == 0xa7 and lcd == [41] and pwm[-1] == 28
            else:
                if case in ('PC13', 'PC13+PB14'):
                    assert end == wake.RESUME and wake.restore_and_service(b) == 0
                else:
                    assert end == rtc.DEEP + 2, (role, case, hex(end))
                assert not lcd and not any(pwm)
                # RTC advances accounting, and leaves every age at least as old.
                if case == 'RTC dual-low':
                    assert all(a >= n for a, n in zip(ages(b), saved)), (role, case, ages(b), saved)
                else:
                    assert ages(b) == saved, (role, case, ages(b), saved)
        print(f'PASS STOP role={role}, valid touch/SET/PA8/PA9 grant; RTC, EXTI and invalid touch preserve dark and ages')
        wake.residency(IMAGE, role, True)


def prepare_stop_camera(role):
    b = wake.idle.deep.asleep(role, image=IMAGE)
    b.u.reg_write(UC_ARM_REG_C1_C0_2, 0xf << 20)
    b.u.reg_write(UC_ARM_REG_FPEXC, 1 << 30)
    configure_camera(b, role)
    lcd, pwm = wake.observe_restart(b)
    for address in (0x0803e484, 0x0803e508, 0x08036c28):
        b.at(address, b.stub)
    b.put(0x40020010, 0x300, 4)
    return b, lcd, pwm


def dark_restore(b):
    assert b.interrupt(irq=40, pins=0x1000) == 0
    assert b.run(b.pc, wake.RESUME) == wake.RESUME
    assert not b.get(GRANT) and wake.restore_and_service(b) == 0


def stop_camera():
    for role in (0, 3):
        for seconds in (0, 1, 2):
            b, lcd, pwm = prepare_stop_camera(role)
            seed_ages(b, role)
            frame = b0()
            b.u.mem_write(0x20001469, frame[1:24])  # byte-for-byte duplicate
            b.u.mem_write(HISTORY, b'\x50\xff\xff\xff\xff' + bytes([role, 100 if seconds else 0]))
            for _ in range(seconds):
                b.interrupt(irq=41, pins=0x3000)
                assert b.run(b.pc, wake.RESUME) == rtc.DEEP + 2
            saved = ages(b)
            assert b.get(ACTIVE_TICKS) == (50 if seconds == 1 else 0)
            dark_restore(b)
            assert ages(b) == saved and not lcd and not any(pwm)
            ack = []
            b.u.hook_add(UC_HOOK_MEM_WRITE, lambda u,k,a,n,v,d: ack.append(v & 255),
                         begin=shoe.DR, end=shoe.DR)
            send(b, frame)
            accepted = seconds != 1
            assert ack == [0xb0] and b.get(POWER) == 100
            assert (b.get(lock.JOB) == 0xa7) == accepted, (role, seconds, b.get(lock.JOB))
            if accepted:
                reset_ages(b)
            else:
                assert ages(b) == saved
            for _ in range(32):
                wake.call(b, lock.DISPLAY)
            assert lcd == ([41] if accepted else []) and b.get(lock.PWM, 4) == (28 if accepted else 0)
        print(f'PASS STOP role={role}, duplicate B0 wakes on real rise or 2 RTC seconds of silence, recent keepalive rejected')
        wake.joined(IMAGE, role)


def stop_auto_off():
    for role in (0, 3):
        b, lcd, pwm = prepare_stop_camera(role)
        seed_ages(b, role)
        b.put(AGE, 4749, 2)
        b.put(0x20001532, 0)
        b.put(0x20000ab1, 29)
        b.put(0x20000abe, 2949, 2)
        b.put(IDLE, 89949, 4)
        b.u.mem_write(HISTORY, b'\x50\xff\xff\xff\xff' + bytes([role, 100]))
        dark_restore(b)
        saved = ages(b)
        send(b, b0())
        assert ages(b) == saved and not lcd and not any(pwm)
        wake.call(b, TICK)
        b.u.reg_write(UC_ARM_REG_LR, rtc.RET | 1)
        assert b.run(rtc.WORKER, rtc.RET) == rtc.DEEP + 2
        b.interrupt(irq=41, pins=0x3000)
        assert b.run(b.pc, rtc.OFF) == rtc.OFF
        assert not lcd and not any(pwm)
        print(f'PASS role={role} PC13/dark B0 keepalive, re-entry to STOP, then native auto-off on schedule')


def dock():
    for role in (0, 3, 4):
        for status in ('dock', 'undock'):
            s = wake.shoe_bench(IMAGE, role)
            m = Memory(s)
            saved = seed_ages(s, role)
            for address, value in ((0x20000a28, 1), (0x200009ec, 0), (0x20000b70, 0),
                                   (0x20000a24, 3), (0x20000a29, 7), (0x20000a23, int(status == 'undock'))):
                m.put(address, value)
            s.stub(0x0803da38)
            m.put(shoe.PINS, 0x1000 if status == 'undock' else 0x3000, 4)
            hits = []
            site = 0x0801cb42 if status == 'undock' else 0x0801cc2a
            s.at(site, lambda: hits.append(site))
            s.call(0x0801c988)
            assert hits, (role, status)
            assert ages(s) == saved and not (m.get(lock.FLAGS) & 0x20)
            assert m.get(lock.JOB) != 0xa7
            wake.service(s)
            assert 41 not in s.lcd
    s = wake.shoe_bench(IMAGE, 0)
    m = Memory(s)
    saved = seed_ages(s, 0)
    for address, value in ((0x20000a28, 1), (0x20000a24, 3), (0x20000a29, 7),
                           (0x20000a23, 1), (0x20000be3, 3)):
        m.put(address, value)
    m.put(shoe.PINS, 0x1000, 4)
    m.put(0x40020010, 0x300, 4)
    s.stub(0x0803da38)
    s.call(0x0801c988)
    assert m.get(rtc.ROLE) == 4 and ages(s) == saved
    s.call(TICK)
    assert m.get(AGE, 2) == saved[0] and m.get(IDLE, 4) == saved[1] + 1
    print('PASS GPIO-debounced dock and undock through both OEM call sites, roles 0/3/4')


def rf_packets():
    filepath = ROOT.parent / '2026-12-08/gen/work/model-light-rf/probe.py'
    radio = load('wake_radio_fixture', filepath)
    radio.IMAGES['candidate'] = (IMAGE, build.BASE, F.PINS[IMAGE])
    frames = (
        ('d5090000', 1, 1, 40, 0x0803121c), ('d5190000', 1, 2, 40, 0x08031650),
        ('d5090000', 0, 1, 40, 0), ('d5190000', 1, 2, 255, 0),
        ('d5880000', 1, 0, 0, 0), ('d5890000', 1, 0, 0, 0),
        ('d53a0000', 1, 0, 0, 0), ('a90abc24', 1, 1, 40, 0),
        ('a90bbc24', 1, 1, 40, 0), ('a90ad125', 1, 1, 40, 0),
    )
    for role in (0, 3, 4):
        board = wake.board(IMAGE, role)
        lock.blank(board)
        board.put(0x2000082a, 10)
        for command, value in ((0xbc, 40), (0xbd, 55), (0xbe, 7), (0xbf, 12), (0xd1, 37),
                               (0xd3, 1), (0xb9, 8), (0xc2, 1)):
            saved = seed_ages(board, role)
            board.call(0x080268fc, 10, command, value)
            assert ages(board) == saved and board.get(lock.JOB) != 0xa7
        wake.service(board)
        assert not board.on and not any(board.pwm)
        b = radio.Rig('candidate')
        m = Memory(b)
        for a, v in ((rtc.ROLE, role), (0x200000a4, 4), (0x2000082a, 10), (lock.FLAGS, 16)):
            m.put(a, v)
        resets, fifo, fired = [], [], []
        b.u.hook_add(UC_HOOK_CODE, lambda *_: resets.append(True), begin=RESET, end=RESET)
        b.stub(0x0803e3f8, lambda: b.u.reg_write(UC_ARM_REG_R0, fifo.pop(0)))
        for address in (0x0803e508, 0x0803e484, 0x0803d982, 0x08036c28):
            b.stub(address, lambda: None)
        for address in (0x0803121c, 0x08031650):
            b.stub(address, lambda address=address: fired.append(address))
        for frame, enabled, mode, power, driver in frames:
            for a, v in ((0x20000b44, enabled), (0x20000af9, mode), (POWER, power), (POWER + 20, power)):
                m.put(a, v)
            saved = seed_ages(b, role)
            fifo.extend(bytes.fromhex(frame))
            fired.clear()
            b.call(0x08022e94)
            assert len(fifo) in (0, 4) and not resets and ages(b) == saved and m.get(lock.JOB) != 0xa7, (role, frame, ages(b), fifo, resets, m.get(lock.JOB))
            if role == 4:
                assert not fifo
            fifo.clear()
            if role == 4:
                assert fired == ([driver] if driver else []), (frame, fired)
        print(f'PASS RF role={role}, A9 settings and D5/flash through native FIFO, no wake or timer reset')


def background_tails():
    for role in (0, 3, 4):
        # This fixture leaves the peripheral restart entry itself executable.
        b = wake.idle.deep.local.Board(IMAGE.read_bytes())
        b.put(rtc.ROLE, role)
        for address in (0x0803d988, 0x08036884, 0x08036ce0, 0x080341d8, 0x0801979c,
                        0x080305d4, 0x08030740, 0x08030668, 0x080307d8, 0x080307d4,
                        0x0803052c, 0x0803cc88, 0x08030fb0, 0x0803e590, 0x0803e6b0):
            b.at(address, b.stub)
        for entry, tail in ((0x080181f4, 0x080182d8), (0x08030f14, 0x08030f98)):
            reached = []
            b.at(tail, reached.append)
            saved = seed_ages(b, role)
            wake.call(b, entry)
            assert reached == [tail] and ages(b) == saved and b.get(lock.JOB) != 0xa7
            print(f'PASS background role={role} entry {entry:#010x}, tail {tail:#010x} preserves all ages')


def deadline_with_traffic():
    for role in (0, 3, 4):
        s = wake.shoe_bench(IMAGE, role, dark=False)
        m = Memory(s)
        configure_camera(s, role)
        m.put(0x20001532, 0)
        m.put(0x20001533, 1)
        m.put(0x40020010, 0x300, 4)
        send(s, b0())
        if role == 4:
            saved = seed_ages(s, role)
            send(s, b0())
            assert ages(s) == saved
            print('PASS receiver B0 active and idle never grant wake or change the four-source timers')
            continue
        for tick in range(1, 4750):
            if tick % 25 == 0:
                send(s, b0(80, variant=tick & 255))
            s.call(TICK)
            s.call(lock.DISPLAY)
            if tick in (1499, 1500, 4748, 4749):
                assert (m.get(lock.PWM, 4) == 0) == (tick >= 1500), (tick, m.get(lock.PWM, 4), ages(s))
                assert m.get(AGE, 2) == tick, (role, tick, ages(s), m.get(ACTIVE_TICKS), m.get(0x20000b73), m.get(0x200009ec), m.get(0x200000a6))
        assert 41 not in s.lcd and m.get(POWER) == 100
        # Same instance reaches the real power worker with the queued standby request.
        s.call(rtc.WORKER, end=rtc.DEEP + 2)
        assert m.get(rtc.SCR, 4) & 4 and m.get(AGE, 2) == 4749
        print(f'PASS active B0 every 500 ms role={role}, LCD off at 30.00 s and deep WFI at 94.98 s')
    for role in (0, 3, 4):
        s = wake.shoe_bench(IMAGE, role, dark=False)
        m = Memory(s)
        configure_camera(s, role)
        m.put(0x20001532, 1)
        m.put(0x20001533, 1)
        m.put(0x40020010, 0x300, 4)
        send(s, b0())
        s.call(TICK)
        if role == 3:
            m.put(0x20000ab1, 29)
            m.put(0x20000abe, 2999, 2)
        else:
            m.put(IDLE, 89999, 4)
        send(s, b0(variant=1))
        s.call(TICK)
        s.call(lock.DISPLAY, end=rtc.OFF)
        assert s.uc.reg_read(UC_ARM_REG_PC) == rtc.OFF
        print(f'PASS nonqualifying traffic leaves 30-minute auto-off boundary intact, role={role}')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('section', nargs='*')
    sections = parser.parse_args().section
    symbols = package()
    for name, test in (
        ('audit', lambda: audit.main_audit(PARENT.read_bytes(), IMAGE.read_bytes(),
                                           build.BASE, build.APP_SIZE, symbols)),
        ('x5', lambda: audit.x5_audit(PARENT.read_bytes(), IMAGE.read_bytes())),
        ('cold', cold_init), ('power', power_matrix), ('power-tail', downstream_power),
        ('camera', foreground_camera), ('silence', light_silence),
        ('spi', spi_chatter), ('shutter', shutter),
        ('inputs', foreground_inputs), ('stop', stop_inputs),
        ('stop-camera', stop_camera), ('stop-off', stop_auto_off), ('dock', dock), ('rf', rf_packets),
        ('background', background_tails), ('deadline', deadline_with_traffic),
    ):
        if not sections or name in sections:
            test()
