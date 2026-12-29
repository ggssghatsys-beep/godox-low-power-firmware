"""Replay IRQ23 and bit-banged RF FIFO through role-4 idle. Run python3 -B bench_radio.py."""
import argparse
import hashlib
import json
from collections import deque
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
from unicorn import (Uc, UC_ARCH_ARM, UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE,
                     UC_MEM_READ, UC_MODE_MCLASS, UC_MODE_THUMB)
from unicorn.arm_const import (UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_PRIMASK,
                               UC_ARM_REG_SP, UC_ARM_REG_XPSR, UC_ARM_REG_R6, UC_ARM_REG_R7,
                               UC_ARM_REG_R8, UC_ARM_REG_R9)

BASE, STOP, STACK = 0x0800c000, 0x08001000, 0x2002f000
BOOT, WFI, BUSY, ISB = 0x08055d3a, 0x0808d216, 0x0808d222, 0x0808d21a
ARM_RX, RF_IRQ, RADIO_TASK, END_TASK = 0x08018874, 23, 0x08055d6e, 0x08055d7a
EXTICR3, IMR, RTSR, FTSR, PR = 0x40013810, 0x40013c00, 0x40013c08, 0x40013c0c, 0x40013c14
ISER, ICER, PA_BSRR, PC_BSRR, PC_IDR = 0xe000e100, 0xe000e180, 0x40020018, 0x40020818, 0x40020810
POWER, COUNT, ROLE, DARK = 0x1000ff20, 0x20000841, 0x20000828, 0x2000009d
AGE, IDLE_AGE, LCD_JOB, PWM = 0x1000fa60, 0x1000fa6c, 0x20000ab7, 0x40014034
BIT8 = 1 << 8
MANUAL_FIRE, TTL_FIRE = 0x0803121c, 0x08031650
CASES = {WFI:'shallow', BUSY:'busy'}


def pack_bits(bits):
    assert len(bits) % 8 == 0
    return bytes(sum(bit << (7-i) for i, bit in enumerate(bits[p:p+8]))
                 for p in range(0, len(bits), 8)).hex()


class Receiver:
    def __init__(self, blob):
        self.u = u = Uc(UC_ARCH_ARM, UC_MODE_MCLASS | UC_MODE_THUMB)
        for a, n in ((0x08000000,0x100000), (0x10000000,0x10000), (0x20000000,0x30000),
                     (0x40000000,0x30000), (0xe000e000,0x2000)):
            u.mem_map(a, n)
        u.mem_write(BASE, blob)
        self.reg_pc = lambda: u.reg_read(UC_ARM_REG_PC)
        u.reg_write(UC_ARM_REG_SP, STACK)
        u.reg_write(UC_ARM_REG_XPSR, 1 << 24)
        self.irq_vector = self.get(BASE + (16 + RF_IRQ) * 4, 4) & ~1
        assert self.irq_vector == 0x08016b0c
        self.pending, self.nvic, self.pa, self.pc = 0, 0, 0, 1 << 15
        self.pc8 = 1
        self.fifo, self.transfers, self.drivers, self.acks = deque(), [], [], []
        self.transaction, self.stop_at = None, set()
        self.count_spi_clock = 0
        self.lcd_requests = []
        self.put(0x40020010, 0x300, 4)
        self.put(0x40021c10, 1, 4)
        # A modeled dormant bus envelope. Run registers for SYSCFG, GPIO and TIM4
        # start from zero and are established by the native callers below.
        for a, n in ((0x40023850,0x7e6791ff),(0x40023840,0x4000),
                     (0x40023860,0x10004004),(0x40023864,0x4000)):
            self.put(a, n, 4)
        for a, n in ((ROLE,4),(0x2000082a,10),(0x200000a4,4),(0x20000b44,1),
                     (0x20000af9,1),(DARK,16),(POWER,40),(POWER+20,40)):
            self.put(a, n)
        self.put(AGE, 437, 2)
        self.put(IDLE_AGE, 34567, 4)
        for a in (PR, ISER, ICER, PA_BSRR, PC_BSRR, PC_IDR, LCD_JOB, PWM):
            u.hook_add(UC_HOOK_MEM_READ | UC_HOOK_MEM_WRITE, self.mmio, begin=a, end=a)
        for pc in (MANUAL_FIRE, TTL_FIRE):
            u.hook_add(UC_HOOK_CODE, self.flash_driver, begin=pc, end=pc)
        for pc in (WFI, BUSY, END_TASK, ISB):
            u.hook_add(UC_HOOK_CODE, self.idle_stop, begin=pc, end=pc)
        self.run(0x08055ab0,0x08055ab4)  # HAL init, sets SYSCFGEN.
        self.run(0x08055abc,0x08055ac0)  # GPIO clocks and GPIO modes.
        self.run(0x08055afc,0x08055b06)  # TIM4, 1 ms at the nominal bright clock.
        self.run(0x08055c1a,0x08055c1e)  # PA13 SCLK, PA14 MOSI in push-pull output mode.
        self.run(0x0803d90a,0x0803d914)  # Dark-clock TIM4 prescaler and period.
        self.call(ARM_RX)
        assert [(self.get(0x40020000,4) >> (2*i)) & 3 for i in (13,14)] == [1,1]
        assert [(self.get(0x40020800,4) >> (2*i)) & 3 for i in (8,14,15)] == [0,0,1]
        assert self.get(0x40000828,4) == 55
        assert self.get(0x40023844,4) & 0x4000 and self.get(0x40023830,4) & 5 == 5
        assert self.nvic & (1 << 30) and self.get(0x4000082c,4) == 999
        # Caller-owned values from the native main prologue, including IWDG_KR.
        for reg, value in ((UC_ARM_REG_R6,0x20000000),(UC_ARM_REG_R7,0),
                           (UC_ARM_REG_R8,0xaaaa),(UC_ARM_REG_R9,0x2000160c)):
            u.reg_write(reg,value)
        self.put(0x2000160c,0x40003000,4)
        assert self.route() == (2, 1, 0, 1, 1)
        self.acks.clear()

    def put(self, a, v, n=1):
        self.u.mem_write(a, int(v).to_bytes(n, 'little'))

    def get(self, a, n=1):
        return int.from_bytes(self.u.mem_read(a, n), 'little')

    def route(self):
        return (self.get(EXTICR3,4)&15, bool(self.get(IMR,4)&BIT8),
                bool(self.get(RTSR,4)&BIT8), bool(self.get(FTSR,4)&BIT8),
                bool(self.nvic & (1 << RF_IRQ)))

    def mmio(self, u, access, a, n, v, _):
        reading = access == UC_MEM_READ
        if a == PR:
            if reading:
                self.put(PR, self.pending, n)
            else:
                self.acks.append(v)
                self.pending &= ~v
        elif a in (ISER, ICER):
            if reading:
                self.put(a, self.nvic, n)
            elif a == ISER:
                self.nvic |= v
            else:
                self.nvic &= ~v
        elif a == PC_IDR and reading:
            bit = 0
            if self.reg_pc() == 0x0803e45a:
                assert self.transaction is not None and self.pa & (1 << 13) and self.fifo
                bit = self.fifo.popleft()
                self.transaction['miso'].append(bit)
            self.put(a, 0x3000 | (self.pc8 << 8) | (bit << 14), n)
        elif a == PA_BSRR and not reading:
            previous = self.pa
            self.pa = (self.pa | (v & 0xffff)) & ~(v >> 16)
            if self.pa & (1 << 13) and not previous & (1 << 13) and self.transaction is not None:
                self.count_spi_clock += 1
                if self.reg_pc() == 0x0803e4c8:
                    self.transaction['mosi'].append((self.pa >> 14) & 1)
        elif a == PC_BSRR and not reading:
            previous = self.pc
            self.pc = (self.pc | (v & 0xffff)) & ~(v >> 16)
            if previous & (1 << 15) and not self.pc & (1 << 15):
                assert self.transaction is None
                self.transaction = {'mosi': [], 'miso': []}
            elif self.pc & (1 << 15) and not previous & (1 << 15):
                assert self.transaction is not None
                self.transfers.append({k:pack_bits(bits) for k,bits in self.transaction.items()})
                self.transaction = None
        elif not reading and (a == LCD_JOB and v == 0xa7 or a == PWM and v):
            self.lcd_requests.append([hex(a), v])

    def flash_driver(self,u,pc,n,_):
        self.drivers.append(hex(pc))
        u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))

    def idle_stop(self,u,pc,n,_):
        if pc in self.stop_at:
            u.emu_stop()

    def run(self,start,end):
        self.stop_at.add(end)
        self.u.emu_start(start | 1, end, count=3000000)
        self.stop_at.discard(end)
        assert self.reg_pc() == end, (hex(start),hex(end),hex(self.reg_pc()))

    def call(self,start,end=STOP):
        self.u.reg_write(UC_ARM_REG_LR, STOP | 1)
        self.run(start, end)

    def idle(self):
        self.stop_at = {WFI,BUSY}
        self.u.emu_start(BOOT | 1, 0, count=2000)
        self.stop_at.clear()
        pc = self.reg_pc()
        assert pc in (WFI,BUSY), hex(pc)
        assert self.u.reg_read(UC_ARM_REG_PRIMASK) == int(pc == WFI)
        return CASES[pc]

    def irq(self,frame,expected_idle,edge='falling',prelatched=False):
        """A routed edge raises PR. External exception stacking/return and WFI release are modeled."""
        route = self.route()
        assert route[0] == 2 and route[1] and route[2 if edge == 'rising' else 3] and route[4]
        if prelatched:
            assert self.reg_pc() == WFI and self.pending & BIT8
            mode = 'shallow'
        else:
            mode = self.idle() if expected_idle != 'immediate' else expected_idle
            assert self.pc8 == (edge == 'falling')
            self.pc8 ^= 1
            self.pending |= BIT8
        assert mode == expected_idle, (mode,expected_idle)
        if mode == 'shallow':
            assert self.get(WFI,2) == 0xbf30
            self.run(WFI+2, ISB)  # Native CPSIE i retires before IRQ23 enters.
        assert self.u.reg_read(UC_ARM_REG_PRIMASK) == 0
        context = self.u.context_save()
        self.u.reg_write(UC_ARM_REG_SP,self.u.reg_read(UC_ARM_REG_SP)-32)
        self.u.reg_write(UC_ARM_REG_XPSR, (1 << 24) | (16+RF_IRQ))
        transfer0, driver0, ack0 = len(self.transfers),len(self.drivers),len(self.acks)
        clocks = self.count_spi_clock
        assert not self.fifo and self.transaction is None
        for b in bytes.fromhex(frame):
            self.fifo.extend((b >> i) & 1 for i in range(7,-1,-1))
        ages = (self.get(AGE,2),self.get(IDLE_AGE,4))
        self.call(self.irq_vector)
        assert not self.fifo and self.transaction is None and self.pending == 0
        assert BIT8 in self.acks[ack0:] and not self.lcd_requests and self.get(DARK)&16
        assert ages == (self.get(AGE,2),self.get(IDLE_AGE,4))
        self.u.context_restore(context)
        # Return the transceiver output to the inactive level for the newly armed phase.
        self.pc8 = int(self.route()[3])
        transactions = self.transfers[transfer0:]
        if frame:
            assert transactions[0] == {'mosi':'ff','miso':frame}, (frame, transactions)
        # PA13 clocks both the outbound and inbound serial data.
        assert self.count_spi_clock-clocks == sum(4*(len(t['mosi'])+len(t['miso'])) for t in transactions)
        return {'input':frame, 'edge':edge, 'transfers':transactions, 'drivers':self.drivers[driver0:],
                'sclk_edges':self.count_spi_clock-clocks, 'power':self.get(POWER),
                'rx_countdown':self.get(COUNT), 'acks':[hex(x) for x in self.acks[ack0:]]}

    def tasks(self):
        self.call(RADIO_TASK, END_TASK)


def run_image(blob, expected):
    b = Receiver(blob)
    snapshots = [b.irq('d5090000', expected)]
    assert snapshots[0]['drivers'] == [hex(MANUAL_FIRE)]
    for packet in ('a90abc24','a90abc2c','d5090000','a90bbc22','a90abc30','d5090000'):
        snapshots.append(b.irq(packet, expected))
    assert [r['power'] for r in snapshots] == [40,36,44,44,44,48,48]
    for index in (3,6):
        assert snapshots[index]['drivers'] == [hex(MANUAL_FIRE)]
    b.put(0x20000af9, 2)
    snapshots.append(b.irq('d5190000', expected))
    assert snapshots[-1]['drivers'] == [hex(TTL_FIRE)]
    b = Receiver(blob)
    b.put(0x20000b87, 2)
    b.put(0x20000af9, 0x10)
    first = b.irq('a950b402', expected)
    assert first['rx_countdown'] == 100 and b.route() == (2,1,1,0,1)
    phase = b.idle()
    assert phase == 'busy'
    assert b.get(COUNT) == 99  # B4 also queued bit 0: the dispatcher serviced the first RF tick.
    for i in range(98):
        b.tasks()
        assert b.get(COUNT) == 98-i
    assert b.idle() == 'busy'
    before = len(b.transfers)
    b.tasks()
    expiry = b.transfers[before:]
    assert ''.join(t['mosi'] for t in expiry) == '36333a340604'
    assert b.get(COUNT) == 0 and b.route() == (2,1,0,1,1)
    assert b.idle() == expected
    # A separate cycle exercises the asynchronous rising edge before timer expiry.
    b = Receiver(blob)
    b.put(0x20000b87, 2)
    b.put(0x20000af9, 0x10)
    b.irq('a950b402', expected)
    assert b.get(COUNT) == 100 and b.get(0x2000009c) & 1
    rising = b.irq('', 'immediate', 'rising')
    assert b.get(COUNT) == 0 and b.route() == (2,1,0,1,1) and b.idle() == expected
    b = Receiver(blob)
    # Fresh pending IRQ immediately after the previous exception returns. No dispatcher/foreground
    # instruction runs between these 32 separately acknowledged edges.
    burst = [b.irq('d5090000', expected)]
    for power in range(40,56):
        burst.append(b.irq(f'a90abc{power:02x}', 'immediate'))
        burst.append(b.irq('d5090000', 'immediate'))
        assert burst[-2]['power'] == power and burst[-1]['drivers'] == [hex(MANUAL_FIRE)]
    burst_digest = hashlib.sha256(json.dumps(burst,sort_keys=True).encode()).hexdigest()
    assert not b.lcd_requests and not b.get(PWM,4)
    clocks = {hex(a):hex(b.get(a,4)) for a in (0x40023830,0x40023850,0x40023840,0x40023860,
                                               0x40023844,0x40023864,0x40020000,0x40020800,0x40000828,
                                               EXTICR3,IMR,FTSR,RTSR)}
    clocks['nvic_iser0'] = hex(b.nvic)
    return {'stable_idle':expected, 'startup_registers':clocks, 'immediate_burst':{'frames':len(burst),'driver_calls':len(b.drivers),
            'sclk_edges':sum(r['sclk_edges'] for r in burst),'serialized_trace_sha256':burst_digest}, 'first_and_burst':snapshots,
            'recovery':{'first':first,'idle_during':phase,'ticks_to_expiry':100,
                        'expiry_transfers':expiry, 'early_rising_edge':rising}}


def guard_edges(blob):
    # This timestamp lies after the receiver's unmasked route check but before its final check.
    b = Receiver(blob)
    b.put(0x20000b87,2)
    b.put(0x20000af9,0x10)
    common = 0x0808d1b4
    b.run(BOOT,common)
    assert b.u.reg_read(UC_ARM_REG_PRIMASK) == 0
    changed = b.irq('a950b402','immediate')
    assert changed['rx_countdown'] == 100
    b.stop_at = {WFI,BUSY}
    b.u.emu_start(common | 1,0,count=2000)
    assert b.reg_pc() == BUSY and b.u.reg_read(UC_ARM_REG_PRIMASK) == 0

    # Record a real pending EXTI bit immediately before DSB, then execute DSB and re-enable.
    b = Receiver(blob)
    dsb = WFI-4
    b.run(BOOT,dsb)
    assert b.u.reg_read(UC_ARM_REG_PRIMASK) == 1
    b.pending |= BIT8
    b.pc8 = 0
    b.run(dsb,WFI)
    latched = b.irq('d5090000','shallow',prelatched=True)
    assert latched['drivers'] == [hex(MANUAL_FIRE)]

    # Each edit suppresses shallow sleep on its own, with the real startup route otherwise intact.
    edits = [('wrong_port',EXTICR3,lambda x:x&~15),('exti_mask',IMR,lambda x:x&~BIT8),
             ('falling_off',FTSR,lambda x:x&~BIT8),('rising_on',RTSR,lambda x:x|BIT8),
             ('gpioa_off',0x40023830,lambda x:x&~1),('gpioc_off',0x40023830,lambda x:x&~4),
             ('syscfg_off',0x40023844,lambda x:x&~0x4000),
             ('gpioa_lp_off',0x40023850,lambda x:x&~1),('syscfg_lp_off',0x40023864,lambda x:x&~0x4000)]
    refused = []
    for name,a,transform in edits:
        b = Receiver(blob)
        b.put(a,transform(b.get(a,4)),4)
        assert b.idle() == 'busy', name
        refused.append(name)
    for n in (23,30):
        b = Receiver(blob)
        b.nvic &= ~(1 << n)
        assert b.idle() == 'busy'
        refused.append(f'irq{n}_off')
    b = Receiver(blob)
    b.put(COUNT,1)
    assert b.idle() == 'busy'
    return {'rx_arms_rising_inside_guard':'busy', 'latched_before_dsb':latched,
            'independent_fallbacks':refused+['countdown_nonzero']}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--baseline',type=Path, default=ROOT/'it32-performance/candidate/iT32_V1.18.bin')
    p.add_argument('--candidate',type=Path, default=HERE/'candidate/iT32_V1.18.bin')
    p.add_argument('--output',type=Path, default=HERE/'radio-results.json')
    args = p.parse_args()
    results = {}
    for name,path,mode in (('baseline',args.baseline,'busy'),('candidate',args.candidate,'shallow')):
        data = path.read_bytes()
        results[name] = run_image(data,mode)
        results[name]['sha256'] = hashlib.sha256(data).hexdigest()
        if name == 'candidate':
            results[name]['rf_guards'] = guard_edges(data)
    for key in ('first_and_burst','recovery','immediate_burst','startup_registers'):
        assert results['baseline'][key] == results['candidate'][key], key
    results['scope'] = (
        'Native Cortex-M instructions from dispatcher to idle, IRQ23 vector from application table, '
        'EXTI9_5 handler, GPIOA/GPIOC bit-banged serial and receiver decoder, foreground RF calls and countdown. '
        'PC8 edges, transceiver-ready and FIFO MISO bits, WFI release and exception entry/return are modeled. '
        'Flash-driver entry is observed and its high-voltage output stubbed. The burst presents separate '
        'edges after preceding IRQ acknowledgement, with zero foreground RF task calls between frames. '
        'The immediate burst delivers 33 frames, reentering IRQ23 immediately after the last return on frames 2–33. '
        'No RF air link, interrupt latency, overlapping FIFO arrivals, physical flash or board current measured.')
    results['tested_power_state'] = 'Dark screen, peripheral startup and native RX arm executed. The retained-clock registers and detached inputs are modeled, and do not identify the physical MCU or prove measured residency.'
    args.output.write_text(json.dumps(results,indent=2)+'\n')
    print('PASS IRQ23 FIFO first/burst, native RF tasks, rising-edge and 100-tick recovery, dark display.')

if __name__ == '__main__':
    main()
