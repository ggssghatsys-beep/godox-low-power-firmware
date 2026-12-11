"""Pinned-ROM cross-references and Cortex-M0 hotshoe serializer replay."""
from dataclasses import dataclass
from struct import unpack_from

from capstone import CS_ARCH_ARM, CS_MODE_MCLASS, CS_MODE_THUMB, Cs
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_MCLASS, UC_MODE_THUMB, Uc
from unicorn.arm_const import UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_SP

X5_BASE = 0x08002000
ADDRESS_BASE = 0x08000000
X5_RETURN = 0x08001000
SLOTS = (0xa0000, 0xa8000, 0xb0000, 0xb8000, 0xc1000, 0xcb000, 0xd3000, 0xdc800)
CS = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_MCLASS)


@dataclass(frozen=True)
class Shoe:
    name: str
    b0: int
    b0_power: int
    b6: int
    template: int
    b6_ack: int
    b6_callers: tuple
    b0_ram: tuple
    # Select, write byte, delay, read ACK, deselect.
    io: tuple


SHOES = (
    Shoe('Nikon', 0x7c54, 0x7d8a, 0x6d78, 0x6df0, 0x6de2, (0x80be, 0x818c), (0x334, 0x133, 0x137, 0x149, 0x14f),
         (0x716e, 0x6b24, 0x6b98, 0x6aa4, 0x71ac)),
    Shoe('Fuji', 0x821c, 0x835e, 0x70e8, 0x716c, 0x715e, (0x7cde,), (0x48c, 0x135, 0x138, 0x14d, 0x153),
         (0x7436, 0x6e94, 0x6f08, 0x6e14, 0x7474)),
    Shoe('OM/Panasonic', 0x7cdc, 0x7e20, 0x66e8, 0x676c, 0x675e, (0x7b12, 0x7c66), (0x42f, 0x17c, 0x1c0, 0x192, 0x198),
         (0x6a6a, 0x6494, 0x6508, 0x6414, 0x6aa8)),
    Shoe('Canon slot 3', 0x9b98, 0x9d1c, 0x7778, 0x77f8, 0x77e8, (0x917e, 0x91ac, 0x9372), (0x24a, 0x150, 0x156, 0x169, 0x16f),
         (0x7b42, 0x74c0, 0x7534, 0x7440, 0x7b80)),
    Shoe('Sony', 0x9c6c, 0x9dc4, 0x844c, 0x8554, 0x8542, (0x9692, 0x98e0), (0x3a8, 0x119, 0x15e, 0x12f, 0x135),
         (0x89d2, 0x8198, 0x8258, 0x80c8, 0x8a10)),
    Shoe('Leica', 0x8214, 0x835e, 0x71cc, 0x7248, 0x7238, (0x697a,), (0x484, 0x137, 0x147, 0x263, 0x269),
         (0x750e, 0x6f78, 0x6fec, 0x6ef8, 0x754c)),
    Shoe('Canon slot 6', 0xa070, 0xa1f4, 0x7874, 0x78f4, 0x78e4, (0x927a, 0x92a8, 0x946e), (0x24a, 0x150, 0x156, 0x169, 0x16f),
         (0x7c3e, 0x75bc, 0x7630, 0x753c, 0x7c7c)),
)

RESET = 0x0802ede8
RESET_XREFS = {
    0x080182d8: 'native shot/test completion, reached outside hotshoe EXTI15',
    0x0801cb42: 'undock state transition',
    0x0801cc2a: 'dock state transition',
    0x08023042: 'RF RX after accepted dispatch',
    0x08030f98: 'peripheral/LCD reinitialization after STOP dark restore',
    0x0808fc34: 'old touchscreen completion',
    0x0808fd62: 'front-panel key chord',
    0x08092a3e: 'superseded local-standby accepted stub',
    0x08092d3e: 'superseded shoe-deep accepted stub',
    0x08093c1a: 'old SPI2 master/general activity tail',
    0x08095450: 'active debounced physical-key accepted hook',
}


def instructions(data, base, first, last):
    return tuple(CS.disasm(data[first - base:last - base], first))


def instruction(data, base, address):
    return instructions(data, base, address, address + 4)[0]


def direct_branches(data, base, targets):
    """Scan every aligned halfword for direct branches, including UDF/data gaps."""
    result = {target: [] for target in targets}
    for i in range(0, len(data) - 3, 2):
        half = int.from_bytes(data[i:i + 2], 'little')
        if half & 0xf000 != 0xd000 and half & 0xf800 not in (0xe000, 0xf000):
            continue
        pc = base + i
        for insn in CS.disasm(data[i:i + 4], pc, count=1):
            if insn.mnemonic.startswith('b') and insn.op_str.startswith('#0x'):
                target = int(insn.op_str[1:], 16)
                if target in result:
                    result[target].append(pc)
    return result


def main_audit(reference, candidate, base, app_size, symbols):
    app = reference[:app_size]
    reset_targets = (RESET, 0x08092a38, 0x08092d38, 0x08093c00, 0x08095448, 0x08029df4,
                     0x0801cd24, 0x0801d13c)
    refs = direct_branches(app, base, reset_targets)
    assert refs[RESET] == list(RESET_XREFS), refs[RESET]
    assert not refs[0x08092a38] and not refs[0x08092d38]
    assert refs[0x08093c00] == [0x08028df6]
    assert refs[0x08095448] == [0x08014460, 0x0801e1e6]
    assert refs[0x08029df4] == [0x08028f1c]
    assert refs[0x0801cd24] == [0x08028ee4] and refs[0x0801d13c] == [0x0801d0c8]
    for address, label in RESET_XREFS.items():
        print(f'AUDIT native activity {address:#010x}  {label}')
    for entry in (RESET, 0x08092a38, 0x08092d38, 0x08093c00, 0x08095448):
        assert ((entry | 1).to_bytes(4, 'little') not in app
                and entry.to_bytes(4, 'little') not in app), hex(entry)
    refs = direct_branches(candidate[:app_size], base, reset_targets)
    assert refs[0x08095448] == [0x0801e1e6]
    assert not any(refs[a] for a in (0x08092a38, 0x08092d38, 0x08093c00, 0x08029df4))
    assert set(refs[RESET]) - {0x08092a3e, 0x08092d3e, 0x08093c1a, 0x08095450}
    print('PASS direct and literal native-activity cross-references, SPI2 routing and B0 apply provenance')
    for label in ('canon_group', 'canon_single', 'fuji_single', 'sony_single', 'sony_group',
                  'camera_power', 'filter_cam_power', 'parsed_b0', 'finish_shutter',
                  'tick_camera', 'account_stop_camera'):
        print(f'AUDIT overlay {label} {symbols[label]:#010x}')


def x5_cpu(blob):
    cpu = Uc(UC_ARCH_ARM, UC_MODE_MCLASS | UC_MODE_THUMB)
    for address, length in ((0x08000000, 0x10000), (0x20000000, 0x10000), (0x40000000, 0x30000)):
        cpu.mem_map(address, length)
    cpu.mem_write(X5_BASE, blob)
    return cpu


def run(cpu, address, *args):
    cpu.reg_write(UC_ARM_REG_SP, 0x2000f000)
    cpu.reg_write(UC_ARM_REG_LR, X5_RETURN | 1)
    for reg, value in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2), args):
        cpu.reg_write(reg, value)
    cpu.emu_start(address | 1, X5_RETURN, count=30000)
    assert cpu.reg_read(UC_ARM_REG_PC) == X5_RETURN, (hex(address), hex(cpu.reg_read(UC_ARM_REG_PC)))
    assert cpu.reg_read(UC_ARM_REG_SP) == 0x2000f000


def b0_replay(blob, profile):
    cpu = x5_cpu(blob)
    ram = 0x20000000
    packet, scene, contact, mode, power = profile.b0_ram
    stores = []
    pc = ADDRESS_BASE + profile.b0_power
    cpu.hook_add(UC_HOOK_CODE, lambda *_: stores.append(pc), begin=pc, end=pc)
    cpu.mem_write(ram + scene, b'\x03')
    cpu.mem_write(ram + mode, b'\x01')
    for active in (0, 1):
        for code in (70, 80, 90, 100):
            cpu.mem_write(ram + contact, bytes([active]))
            cpu.mem_write(ram + power, bytes([code]))
            run(cpu, ADDRESS_BASE + profile.b0, 0, 0, 0)
            frame = bytes(cpu.mem_read(ram + packet, 24))
            assert frame[0] == 0xb0 and frame[14:16] == bytes([1, code]), (profile, frame.hex())
            assert (frame[8] & 64 != 0) == bool(active), (profile, frame.hex())
    assert len(stores) == 8


def b6_replay(blob, profile):
    cpu = x5_cpu(blob)
    output = bytearray()
    selected = []
    select, write, delay, ack, deselect = profile.io

    def stub(u, pc, size, data):
        pc -= ADDRESS_BASE
        if pc == select or pc == deselect:
            selected.append(pc)
        if pc == write:
            output.append(u.reg_read(UC_ARM_REG_R0) & 255)
        if pc == ack:
            u.reg_write(UC_ARM_REG_R0, 0xb6)
        u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))

    for address in profile.io:
        cpu.hook_add(UC_HOOK_CODE, stub, begin=ADDRESS_BASE + address, end=ADDRESS_BASE + address)

    if profile.name.startswith('Canon'):
        # The Canon selector reads the camera command; 0x1a sets the first flag.
        load = instruction(blob, X5_BASE, ADDRESS_BASE + profile.b6 + 8)
        literal = ((load.address + 4) & ~3) + int(load.op_str.split('#')[1][:-1], 0)
        command, = unpack_from('<I', blob, literal - X5_BASE)
        cpu.mem_write(command, b'\x1a')
    if profile.name == 'Sony':
        # Sony's B6 builder first computes preflash state and then tests the
        # send-enable byte. The sensor/optical function stays outside this replay.
        cpu.mem_write(0x2000011d, b'\x1a')
        cpu.mem_write(0x2000012a, b'\x01')
        cpu.hook_add(UC_HOOK_CODE, stub, begin=0x080037dc, end=0x080037dc)

    run(cpu, ADDRESS_BASE + profile.b6, 1, 0, 80)
    assert selected == [select, deselect] and len(output) == 9, (profile, selected, output)
    assert output[0:2] == b'\xb6\x01' and output[-1] == (sum(output[:-1]) + 1) & 255
    return output.hex()


def x5_audit(reference, candidate):
    for slot, (start, end, profile) in enumerate(zip(SLOTS, SLOTS[1:], SHOES)):
        blob = candidate[start:end]
        assert blob == reference[start:end]
        b0, b6 = ADDRESS_BASE + profile.b0, ADDRESS_BASE + profile.b6
        ack, store = ADDRESS_BASE + profile.b6_ack, ADDRESS_BASE + profile.b0_power
        assert instruction(blob, X5_BASE, ack).op_str == 'r0, #0xb6'
        assert instruction(blob, X5_BASE, store).op_str.endswith('[r1, #0xf]')
        assert any(x.mnemonic == 'movs' and x.op_str.endswith('#0xb0')
                   for x in instructions(blob, X5_BASE, b0, b0 + 0x10))
        template = ADDRESS_BASE + profile.template - X5_BASE
        assert blob[template:template + 8] == bytes.fromhex('b600003030303030')
        callers = direct_branches(blob, X5_BASE, (b0, b6))
        assert callers[b6] == [ADDRESS_BASE + a for a in profile.b6_callers]
        assert callers[b0]
        b0_replay(blob, profile)
        print(f'PASS X5 {slot} {profile.name} B0 builder {b0:#010x}, M power store {store:#010x},'
              f' codes 70/80/90/100 and metering bit, B6 builder {b6:#010x}, B6 ACK check {ack:#010x}, B6[1]=1 wire {b6_replay(blob, profile)}')
