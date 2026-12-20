"""Replay actual V100 TEST SPI writes. Timers are invoked manually, with no optical model."""
from suite_guard import run_suite
import json
import struct
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_SP
from testit import H, paths
from testv import Board, S, cfg
from strobe import replay_test
from v100_abi import LOCAL
from lab import fn, ram
from receive import board, run, w, r


def transmit(m):
    c = cfg[m]
    b = Board(m, (H / 'output/v100' / c['name']).read_bytes())
    b.call(b.refresh, b.timer)
    u = b.u
    u.mem_write(S, bytes([70, 9, 9, 0]))
    u.mem_write(S + 66, struct.pack('<HH', 1, 65535))
    w(u, 0x1000ffe4, 0, 4)
    for key, value in [('count', 9), ('hz', 9), ('power', 70)]:
        w(u, c[key], value)
    w(u, LOCAL[m], 0)
    b.wire.clear()
    replay_test(b, False)
    packets = [bytes(b.wire[i+1:i+5]) for i in range(len(b.wire)-4)
               if b.wire[i] == 127 and b.wire[i+1] in (169, 213)]
    assert len(packets) == 39 and packets[-1][:2] == b'\xd5\x09'
    assert sum(p[:2] == b'\xd5\x09' for p in packets) == 1
    for power, times, excluded in ((70, 1, 0), (70, 2, 0), (255, 9, 0), (70, 9, 1)):
        w(u, c['power'], power)
        w(u, c['count'], times)
        w(u, LOCAL[m], excluded)
        b.wire.clear()
        replay_test(b, excluded)
        assert b.wire.count(bytes.fromhex('7fd509353b')) == 1
    return packets


def replay(packets, model, enable, historical=False, case='normal', count=9, hz=9):
    addr = ram if model else lambda a: a
    code = fn if model else lambda a: a
    path = H / 'output/it' / paths[model]
    if historical:
        path = (H.parent / 'inputs' / paths[model]).with_suffix('.input')
    u = board(path)
    queue, pins, drivers = [], [], []
    # Substitute FIFO, SPI and peripheral waits only. Run both GPIO writers.
    for a in (0x803e3f8, 0x803e508, 0x803e484, 0x803d982, 0x8036c28, 0x802a1d4):
        u.mem_write(code(a), b'\x70\x47')
    u.hook_add(UC_HOOK_MEM_READ, lambda *_: w(u, 0xe000e010, 0x10005, 4),
               begin=0xe000e010, end=0xe000e010)
    fifo = code(0x803e3f8)
    u.hook_add(UC_HOOK_CODE, lambda cpu, *_: cpu.reg_write(UC_ARM_REG_R0, queue.pop(0)),
               begin=fifo, end=fifo)
    for a, value in [(0x828, 4), (0x82a, 10), (0xb3b, 1), (0xbc, 3), (0xa23, 1),
                     (0xb87, 3), (0xa4, 4), (0xb44, 1), (0xae0, 1), (0xae2, 1), (0xb3c, enable)]:
        w(u, addr(0x20000000 + a), value)
    w(u, addr(0x20000b42), 495, 2)
    hi, lo = (128, 8388608) if model else (1, 65536)
    def pin(cpu, access, a, size, value, _):
        if value in (hi, lo):
            pins.append(value)
    u.hook_add(UC_HOOK_MEM_WRITE, pin, begin=0x40020018, end=0x40020018)
    driver = code(0x8020ef4)
    u.hook_add(UC_HOOK_CODE, lambda cpu, pc, *_: drivers.append(pc), begin=driver, end=driver)
    for packet in packets:
        if packet[:2] == b'\xd5\x09':
            assert [r(u, addr(a)) for a in (0x20000af9, 0x1000ff35, 0x20000ae0, 0x20000ae2)] == [2,70,9,9]
            w(u, 0x1000ff34, 255 if case == 'local-off' else 70)
            if case == 'limits':
                w(u, addr(0x20000ae0), count)
                w(u, addr(0x20000ae2), hz)
            if case == 'off': w(u, 0x1000ff35, 255)
            if case == 'unready': w(u, addr(0x20000b44), 0)
        queue.extend(packet)
        run(u, code(0x8022e94))
        assert not queue
    assert r(u, addr(0x20000b3c)) == enable
    if case in ('normal', 'local-off'):
        assert r(u, 0x1000ff34) == (255 if case == 'local-off' else 70)
    if case == 'late-off': w(u, 0x1000ff35, 255)
    if case == 'stop': w(u, addr(0x20000b1c), 0)
    if case == 'busy': w(u, addr(0x20000b44), 0)
    expected = (0 if case in ('off', 'unready') else
                1 if case in ('stop', 'busy', 'late-off') else count)
    assert pins == [hi, lo] * min(expected, 1), (model, case, pins)
    for _ in range(count + 2):
        run(u, code(0x802df44))
    assert pins == [hi, lo] * expected and len(drivers) == max(0, expected-1), (
        model, case, enable, count, len(pins), len(drivers))
    if expected > 1:
        assert r(u, addr(0x20000b92)) == expected
    print(model, path.name, 'input' if historical else 'new', case, enable, hz, len(pins)//2, 'pairs')


def gate(model):
    # Isolate the guard from the timer, observing entry to the unchanged driver.
    path = H / 'output/it' / paths[model]
    addr = ram if model else lambda a: a
    u = board(path)
    entry = json.loads(path.with_suffix('.json').read_text())['symbols']['multi_test_fire']
    driver = 0x8020f84 if model else 0x8020ef4
    u.mem_write(driver, b'\x70\x47')
    calls = []
    u.hook_add(UC_HOOK_CODE, lambda *args: calls.append(1), begin=driver, end=driver)
    for slot in (0, 1):
        w(u, addr(0x20000828), 3)
        w(u, addr(0x200000c8), slot)
        for enable in (0, 1):
            for power in (70, 255):
                w(u, addr(0x20000b3c) + slot, enable)
                w(u, 0x1000ff34 + slot, power)
                calls.clear()
                run(u, entry)
                assert len(calls) == (enable and power != 255), (slot, enable, power)
    w(u, addr(0x20000828), 4)
    for slot in (0, 2, 16, 17):
        w(u, addr(0x20000b3b), slot)
        for power in (70, 255):
            w(u, 0x1000ff34 + slot, power)
            calls.clear()
            run(u, entry)
            assert len(calls) == (slot <= 16 and power != 255)
    print('PASS TX enable/OFF and RX active slot', model)


def main():
    for mount in 'CFNOS':
        packets = transmit(mount)
        for model in (0, 1):
            for historical in (False, True):
                for enable in (0, 1):
                    replay(packets, model, enable, historical)
                    if not historical:
                        replay(packets, model, enable, case='local-off')
        print('PASS', mount, '39 commands, 8 new RX cases + 4 historical')
    for model in (0, 1):
        gate(model)
        for case in ('off', 'late-off', 'unready', 'busy', 'stop', 'local-off'):
            replay(packets, model, 1, case=case)
        for count, hz in [(1,1), (2,9), (9,100), (100,1)]:
            replay(packets, model, 0, case='limits', count=count, hz=hz)
        print('PASS RX edge cases', model)


if __name__ == "__main__":
    run_suite(__file__, main)
