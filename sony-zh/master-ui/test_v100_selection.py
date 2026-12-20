"""Native V100 Select/Link events and complete SPI stream, including TEST and exit."""
from suite_guard import run_suite
import hashlib
import json
import struct
import sys
from testv import Board, H, S, cfg
from v100_abi import LOCAL
from strobe import replay_test

MENU = dict(C=0x9DA0, F=0xAB84, N=0x9D2C, O=0x9C80, S=0xA914)
M = 1 << 16


def packets(raw):
    # Reject unknown bytes anywhere, including Gr commands before the test tail.
    out = []
    while raw:
        size = {0xA9: 7, 0xD5: 5}[raw[1]]
        assert raw[0] == 127 and raw[size-2:size] == b'\x35\x3b', raw.hex()
        out.append(tuple(raw[1:size-2]))
        raw = raw[size:]
    return out


def run(m):
    c = cfg[m]
    image = (H / 'output/v100' / c['name']).read_bytes()
    b = Board(m, image)
    u, rd = b.u, b.rd
    shift = c['shift']
    locked = c['ctrl'] + (0x86 if m == 'N' else 0x88)
    traces = []

    def byte(a):
        return u.mem_read(a, 1)[0]

    def feed(x=0, y=0, down=0):
        b.call(c['tick'], 16)
        b.feed('touch', down, x, y)

    def gesture(*points):
        for x, y in points:
            feed(x, y, 1)
        feed(x, y)
        b.layout_now()

    def tap(x, y):
        gesture((x, y))

    def settle():
        b.settle()
        feed()
        b.layout_now()

    def page():
        return byte(S+75)

    def children():
        obj = b.call(c['child'], rd(b.ui + 0x64), -1)
        return rd(rd(obj+8)+4)

    def read_rows():
        return bytes(u.mem_read(S, 64))

    def check(mask):
        assert rd(S+104) == mask, (m, path, hex(rd(S+104)), hex(mask))
        assert rd(S+66) & 65535 == live
        assert bytes(u.mem_read(c['ctrl'], 1+shift+5)) == modes
        assert bytes(u.mem_read(0x1000ff88, 11)) == extra

    def stage(name):
        nonlocal cursor
        data = bytes(b.wire[cursor:])
        cursor = len(b.wire)
        traces.append([path, name, rd(S+104), data.hex()])
        return packets(data)

    def sync_packets(mask, targets):
        want = [] if group else [(213, 128), (213, 64), (169, 80, 177, 2)]
        for i in range(16):
            if not targets >> i & 1:
                continue
            slot = (10 + i) % 16
            p, n, h, z = u.mem_read(S + i*4, 4)
            on = live >> i & 1 and (not mask or mask >> i & 1)
            want += [(169, slot, 177, 2), (169, slot, 189, p if on else 255)]
            if on:
                assert not z
                want += [(169, slot, 190, n), (169, slot, 191, h), (169, slot, 178, 24)]
        return want

    def test(mask, targets=65535):
        check(mask)
        replay_test(b, 1 if mask and not mask & M else local)
        want = sync_packets(mask, targets)
        want.append((213, 9))
        got = stage('TEST')
        assert got == want, (m, path, mask, got, want)
        check(mask)

    def choose(k, mask):
        if path.startswith('select'):
            tap(67+116*(k%4), 79+60*(k//4))
        elif k == 19:
            tap(394, 299)
        else:
            tap(55+75*(k%6), 53+73*(k//6))
        check(mask)
        assert not stage('key '+str(k))

    def enter():
        if path.startswith('top'):
            tap(330, 18)
            settle()
        else:
            gesture(*[(x, 165) for x in (3, 30, 80, 160, 220)])
            settle()
            assert children() == 12
            tap(*((390, 297) if path.startswith('select') else (240, 175)))
        assert byte(b.ui+7) == 5 and children() == 20
        assert page() == (4 if path.startswith('select') else 3)
        check(0)
        assert not stage('entry')

    def leave(how):
        if how == 'back':
            if page() == 4:
                tap(439, 22)
            else:
                if children() == 8:
                    tap(55, 47)
                    assert page() == 3 and children() == 20
                tap(430, 200)
        elif how == 'edge':
            gesture(*[(x, 188) for x in (467, 440, 370, 300, 200)])
        elif how == 'menu':
            b.call(MENU[m])
        elif how == 'lock':
            u.mem_write(locked, b'\1')
            feed()
            assert page() == 0
            u.mem_write(locked, b'\0')
        elif how == 'interrupt':
            b.call(c['nav'], 1, 5)
            assert byte(b.ui+2)
        feed()
        settle()
        assert not page() and byte(b.ui+7) == 1, (m, path, page(), byte(b.ui+7))
        b.call(b.refresh, b.timer)
        assert (byte(S+72), byte(S+73), byte(S+80)) == scroll
        assert byte(LOCAL[m]) == local
        check(original)
        assert not stage(how)

    # Freeze a clean master instance, then replay independent exits from identical RAM.
    feed()
    b.call(b.refresh, b.timer)
    saved = u.context_save()
    regions = [(a, bytes(u.mem_read(a, n))) for a,n in
               [(0x10000000,65536), (0x20000000,0x100000), (0x40000000,0x30000)]]
    for entry in ('select', 'top', 'menu-link'):
        for case in ('back', 'edge', 'menu', 'lock', 'interrupt', 'empty', 'group', 'group-restore'):
            path = entry + '/' + case
            u.context_restore(saved)
            for addr, data in regions:
                u.mem_write(addr, data)
            group = case.startswith('group')
            empty = case == 'empty'
            original = {'interrupt': 2, 'group-restore': 0x8000}.get(case, 0)
            local = int(empty or case == 'lock')
            live = 0 if empty else 0x8003
            scroll = (6, 5, 8)
            u.mem_write(S+72, bytes(scroll[:2]))
            u.mem_write(S+80, bytes([scroll[2]]))
            u.mem_write(S+104, struct.pack('<I', original))
            u.mem_write(S, bytes([70,9,9,0,60,7,8,0] + [70,3,5,0]*14))
            u.mem_write(S+66, struct.pack('<HH', live, 65535))
            u.mem_write(c['power'], bytes([255 if empty else 70]))
            u.mem_write(c['count'], b'\x03')
            u.mem_write(c['hz'], b'\x05')
            u.mem_write(LOCAL[m], bytes([local]))
            u.mem_write(0x1000ffe4, b'NOSA' if group else bytes(4))
            modes = bytes(u.mem_read(c['ctrl'], 1+shift+5))
            extra = bytes(u.mem_read(0x1000ff88, 11))
            before = read_rows()
            cursor = 0
            b.wire.clear()
            enter()
            if empty:
                for k in (0, 1, 16, 17 if entry == 'select' else 19):
                    choose(k, 0)
                test(0)
                leave('back')
            else:
                choose(1, 1)
                choose(3, 1)  # disabled C must not broaden an existing A selection
                test(1, 1 if group else 65535)
                if case in ('back', 'group'):
                    choose(2, 3)
                    test(3, 3 if group else 65535)
                    choose(1, 2)
                    test(2, 3 if group else 65535)
                    choose(2, 0)
                    test(0, 1 if group else 65535)
                    if not group:
                        choose(0, shift*M)
                        test(shift*M)
                        if shift:
                            choose(0, 0)
                        choose(16, 0x8000)
                        test(0x8000)
                        if entry == 'select':
                            choose(17, live | shift*M)
                            test(live | shift*M)
                            choose(17, 0)
                        else:
                            choose(1, 0x8001)
                            choose(2, live)
                            choose(0, live | shift*M)
                            test(live | shift*M)
                            choose(19, 0)
                        test(0)
                    choose(1, 1)
                if entry != 'select':
                    tap(165, 295)
                    assert children() == 8
                    tap(210, 47)
                    tap(350, 85)  # Times
                    assert byte(S+74) == 2
                    tap(125, 295)
                    assert byte(S+1) == 8 and read_rows()[4:] == before[4:]
                    tap(400, 202)  # Apply A only
                    tap(210, 47)
                    tap(95, 251)  # Hz, leave pending
                    assert byte(S+74) == 3
                    tap(358, 295)
                    assert byte(S+2) == 10 and read_rows()[4:] == before[4:]
                    b.call(b.refresh, b.timer)  # Font scratch must not overwrite the snapshot.
                    assert not stage('adjust')
                    test(1, 3 if case == 'group' else 1 if group else 65535)
                    before = bytes([70,8,9,0]) + before[4:]
                leave({'group': 'back', 'group-restore': 'interrupt'}.get(case, case))
            assert read_rows() == before, (path, read_rows()[:8], before[:8])
            b.call(c['sync'], 0)
            restored = stage('sync')
            targets = {'group': 3, 'group-restore': 1}.get(case, 65535)
            assert restored == sync_packets(original, targets), (path, restored)
            assert byte(c['count']) == 3
            assert byte(c['hz']) == 5 and byte(c['power']) == (255 if empty else 70)
            print('PASS', m, path, flush=True)
    # Switch the same instance to Gr. Confirm that the original data handlers
    # still send Gr settings, including after the Multi context has been used.
    b.nav(5)
    u.mem_write(c['ctrl'], b'\0')
    u.mem_write(0x1000ffe4, bytes(4))
    b.nav(1)
    feed()
    gesture(*[(x, 165) for x in (3, 30, 80, 160, 220)])
    settle()
    gr = bytes(u.mem_read(c['ctrl'], 6 + shift))
    b.wire.clear()
    tap(390, 297)
    tap(180, 80)
    assert children() == 20 and not page()
    assert any(p[0] == 169 and p[2] == 188 for p in packets(bytes(b.wire)))
    tap(439, 22)
    settle()
    assert children() == 12 and bytes(u.mem_read(c['ctrl'], 6 + shift)) == gr
    tap(240, 175)
    tap(130, 53)
    assert children() == 20 and not page() and rd(rd(0x1000fe84)+88) == 1
    tap(165, 295)
    assert children() == 8
    tap(125, 295)
    tap(55, 47)
    assert children() == 20
    tap(430, 200)
    settle()
    assert children() == 12 and read_rows() == before
    print('PASS', m, 'native Gr Select and Link after Multi', flush=True)
    out = H / 'output/v100' / f'{m}-selection.json'
    out.write_text(json.dumps(dict(sha256=hashlib.sha256(image).hexdigest(),
                                   columns=['case','stage','selected','spi_hex'], traces=traces)))


def main():
    for mount in sys.argv[1:] or 'CFNOS':
        run(mount)


if __name__ == "__main__":
    run_suite(__file__, main)
