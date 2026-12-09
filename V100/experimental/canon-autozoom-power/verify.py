"""Run actual Thumb from both processors. Addresses in call() are image-relative."""
import struct
from hashlib import sha256
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_THUMB, UC_MODE_MCLASS, UC_HOOK_CODE, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_LR, UC_ARM_REG_SP, UC_ARM_REG_R0
from build import images, candidate, OUTPUT, SITE
from inspect_bin import BASE, AUX_BASE, AUX_OFFSET

RAM = 0x20000000
POWER, ZOOM = 0x51e, 0x518
STOP = 0x08110000

class Board:
    def __init__(self, data, base=BASE):
        self.base = base
        self.u = u = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        u.mem_map(base, (len(data)+4095) & ~4095)
        u.mem_write(base, data)
        u.mem_map(RAM, 0xc0000)
        u.mem_map(0x40003000, 0x1000)
        u.mem_map(STOP, 4096)
        self.writes = []
        if base == BASE:
            u.hook_add(UC_HOOK_MEM_WRITE, self.watch, begin=RAM+POWER, end=RAM+POWER+5)

    def watch(self, u, access, addr, size, val, userdata):
        self.writes.append((u.reg_read(UC_ARM_REG_PC)-self.base, addr-RAM, val))

    def write(self, offset, data):
        self.u.mem_write(RAM+offset, bytes(data))

    def byte(self, offset, value=None):
        if value is not None:
            self.write(offset, [value])
        return self.u.mem_read(RAM+offset, 1)[0]

    def call(self, offset, arg=0, stop=STOP):
        u = self.u
        u.reg_write(UC_ARM_REG_SP, RAM+0xe000)
        u.reg_write(UC_ARM_REG_LR, STOP|1)
        u.reg_write(UC_ARM_REG_R0, arg)
        u.emu_start((self.base+offset)|1, stop, count=100000)
        assert u.reg_read(UC_ARM_REG_PC) == stop, hex(u.reg_read(UC_ARM_REG_PC))
        return u.reg_read(UC_ARM_REG_R0)

    def stub(self, offset, callback):
        def hook(u, addr, size, _):
            value = callback(u.reg_read(UC_ARM_REG_R0))
            if value is not None:
                u.reg_write(UC_ARM_REG_R0, value)
            u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))
        addr = self.base + offset
        self.u.hook_add(UC_HOOK_CODE, hook, begin=addr, end=addr)

    def receive(self, frame):
        # SPI RX-ready and interrupt enable. Actual IRQ helper reads DR.
        self.u.mem_write(0x40003c04, struct.pack('<II', 0x40, 3))
        for byte in frame:
            self.u.mem_write(0x40003c0c, struct.pack('<I', byte))
            self.call(0x10b38)

    def touch(self, button):
        event, target = 0xc000, RAM+0xc100
        self.write(0x1bf8+4*button, struct.pack('<I', target))
        self.write(event, struct.pack('<IIB', target, target, 4))
        self.call(0x15d80, RAM+event)
        self.write(0x1bf8+4*button, bytes(4))

    def outgoing(self):
        self.call(0x10ca4, stop=BASE+0x10ea8)
        return bytes(self.u.mem_read(self.u.reg_read(UC_ARM_REG_SP), 24))


def round_trip(data, power, auto=True, focal=105, camera_power=None):
    main = Board(data)
    aux = Board(data[AUX_OFFSET:], AUX_BASE)
    main.byte(0x511, 1)
    main.byte(ZOOM, 0x12)
    main.byte(0x51a, 2)
    main.byte(0x446, 2)  # previous auto zoom index in status
    main.byte(POWER, power)
    main.touch(7 if auto else 1)
    assert main.byte(ZOOM) == (2 if auto else 0x12) and not main.writes
    d0 = main.outgoing()
    assert d0[14] == power and d0[8] == (0x82 if auto else 2)
    assert d0[-1] == (0xd1 + sum(d0[:-1])) & 255
    # Peripheral exchange boundaries only. Both protocol engines run native code.
    replies = iter(bytes([0])+d0)
    b0_tx = []
    def transfer(value):
        b0_tx.append(value)
        return next(replies, 0xb0)
    for offset in (0x3884, 0x38c4, 0x3342, 0x3320):
        aux.stub(offset, lambda _: None)
    aux.stub(0x32ac, transfer)
    aux.byte(0x114, 1)  # enables settings field in outgoing B0
    aux.byte(0x157, 1)
    aux.call(0x3758)
    assert b0_tx == [0xd0] + [255]*24
    assert aux.byte(0x123) == power
    assert aux.call(0x552c) == 0  # changed D0 tick acknowledged settings snapshot
    # Run camera command handler from its entry on each supplied byte.
    camera_command = (0xbd, 0, focal) if camera_power is None else (0xa7, 0, 0, camera_power, 0, 0)
    for val in camera_command:
        aux.byte(0x166, val)
        aux.call(0x3900)
    expected_power = power if camera_power is None else aux.call(0xfe8, camera_power)
    assert aux.byte(0x123) == expected_power
    assert aux.byte(0x103) == {28:2,50:4,105:7}[focal]
    replies = iter(bytes([0])+d0)
    b0_tx.clear()
    aux.byte(0x157, 1)  # scheduler tick
    aux.call(0x3758)
    assert b0_tx[:25] == [0xd0] + [255]*24
    del b0_tx[:25]
    if (auto and focal != 28) or expected_power != power:
        assert len(b0_tx) == 26, b0_tx
    else:
        assert not b0_tx, b0_tx
        # Same-frame control. A focal-only tick did not transmit in this case.
        assert aux.call(0x3618) == 0
    frame = bytes(b0_tx[:25])
    assert b0_tx[-1] == 0x55
    assert frame[0] == 0xb0 and len(b0_tx) == 26 and frame[15] == expected_power
    assert frame[-1] == (0xb1 + sum(frame[1:-1])) & 255
    main.receive(frame)
    assert main.byte(ZOOM) == ({28:2,50:4,105:7}[focal] if auto else 0x12)
    return main, frame

def amended(frame, fields):
    result = bytearray(frame)
    for index, value in fields.items():
        result[index] = value
    result[-1] = (0xb1 + sum(result[1:-1])) & 255
    return bytes(result)


def display_and_timing(main, data):
    # Stop before further presentation; emulate only the GUI style call.
    main.stub(0x36780, lambda _: None)
    main.write(0xe00c, struct.pack('<I', RAM+POWER))
    main.call(0x968c, stop=BASE+0x978e)
    denominator = int.from_bytes(main.u.mem_read(RAM+0x820, 2), 'little')
    fraction = main.byte(0x81c)
    main.call(0x6f30)
    index = main.byte(0x532)
    table = struct.unpack_from('<I', data, 0x6f64)[0] - BASE
    word = struct.unpack_from('<H', data, table + 2*index)[0]
    low = int.from_bytes(main.u.mem_read(RAM+0x588, 2), 'little')
    high = int.from_bytes(main.u.mem_read(RAM+0x574, 2), 'little')
    assert (low, high) == (word & 1023, word >> 10)
    return denominator, fraction, index, word


if __name__ == '__main__':
    stock, current = images()
    fixed = OUTPUT.read_bytes()
    assert len(current) == len(fixed) and fixed == candidate(current)
    assert [i for i,(a,b) in enumerate(zip(current, fixed)) if a != b] == [SITE]
    for name, image in [('stock', stock), ('repo', current), ('test', fixed)]:
        print(name, len(image), sha256(image).hexdigest())
    print('single-byte diff @0x7c7a: 5a -> 64')
    native_stock, _ = round_trip(stock, 80)
    assert native_stock.byte(POWER) == 80
    injected, _ = round_trip(stock, 100)
    print('stock injected 100, body writes:', injected.writes)
    assert [v for _,a,v in injected.writes if a == POWER] == [90, 80]
    for auto, focal in ((True,105), (True,50), (True,28), (False,105)):
        for power in (0, 80, 90, 93, 97, 100):
            before, frame = round_trip(current, power, auto, focal)
            after, same = round_trip(fixed, power, auto, focal)
            assert frame == same and frame[5] == ({28:0x82,50:0x84,105:0x87}[focal] if auto else 2)
            for run, value in ((before,min(90,power)), (after,power)):
                assert run.writes == [(0x7c6c, POWER, value)] and run.byte(POWER) == value
            if auto and focal == 105 and power >= 90:
                old_display = display_and_timing(before, current)
                new_display = display_and_timing(after, fixed)
                assert old_display[:3] == (512,0,10)
                assert new_display[:3] == ((1024,100-power,100-power) if power > 90 else (512,0,10))
                print(f'auto 105 mm power={power} B0={same.hex()} repo/test (denominator,tenths,index,packed)={old_display}/{new_display}')
        print(f'auto={auto} focal={focal} scheduler B0={int(auto and focal!=28)}; 6 powers x 2 images OK (explicit send control if scheduler silent)')

    for name, data, cap in [('repo', current, 90), ('test', fixed, 100)]:
        board = Board(data)
        for p in range(256):
            board.byte(POWER, 100)
            board.writes.clear()
            board.receive(amended(frame, {5:0x87, 15:p}))
            expected = p if p <= cap else 90
            assert board.writes == [(0x7c6c, POWER, expected)] and board.byte(POWER) == expected, p
        print(name, 'all 256 body M payloads OK, including explicit B0 override 100 -> 90')

        for label, fields in [('apply off', {8:frame[8] & ~0x40}), ('TTL', {2:0}),
                              ('MULTI', {2:2, 11:100}), ('group M', {1:4, 14:1, 15:100}),
                              ('bad checksum', {}), ('partial', {})]:
            b = Board(data)
            b.byte(POWER, 97)
            sample = amended(frame, fields)
            if label == 'bad checksum':
                sample = sample[:-1] + bytes([sample[-1]^1])
            if label == 'partial':
                sample = sample[:-1]
            b.receive(sample)
            if label == 'group M':
                assert b.byte(POWER) == 90 and b.writes[0] == (0x777e, POWER, 90)
            else:
                assert b.byte(POWER) == 97 and all(a != POWER for _,a,_ in b.writes), (label,b.writes)
            if label == 'MULTI':
                assert b.byte(0x52a) == 90
            if label == 'group M':
                assert b.byte(0x126c) == 90
        print(name, 'apply off, TTL, MULTI, bad checksum, partial: body=97. MULTI value=90. Group M A=90 copied to first power slot at +0x777e')
    for data in (current, fixed):
        main, packet = round_trip(data, 100, focal=28, camera_power=0x38)
        assert packet[15] == 70 and main.byte(POWER) == 70
    print('Canon A7 00 00 38 00 00: AUX decoded 70, scheduled B0[15]=70, repo/test main 100 -> 70')
    codec = Board(fixed[AUX_OFFSET:], AUX_BASE)
    for p in (70,80,90,93,97,100):
        assert codec.call(0x10a0,p) == 0x38 and codec.call(0xfe8,0x38) == 70
    print('separate AUX Canon codec: 70/80/90/93/97/100 -> 0x38 -> 70')
    print('PASS')
