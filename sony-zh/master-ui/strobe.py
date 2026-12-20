"""Replay the conditional POP and the patched TEST call, stopping at BL +38."""
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_PC, UC_ARM_REG_LR, UC_ARM_REG_R0, UC_ARM_REG_SP
from vsim import BASE, SP
from v100_abi import TEST, STROBE, KEEP


def replay_test(b, excluded):
    m, c, u = b.m, b.cfg, b.u
    pc = BASE + TEST[m]
    # The early POP restores r4..r10 and PC. Give it a real return frame.
    context = u.context_save()
    stack = bytes(u.mem_read(SP, 32))
    stop = pc + 38
    flags, launches = [], []

    def observe(cpu, addr, *_):
        if addr == pc + 16:
            flags.append(cpu.reg_read(UC_ARM_REG_R0))
        else:
            launches.append(cpu.reg_read(UC_ARM_REG_LR))
            # Stop at the hardware driver boundary and return to the wrapper.
            cpu.reg_write(UC_ARM_REG_PC, launches[-1])

    hooks = [u.hook_add(UC_HOOK_CODE, observe, begin=a, end=a) for a in (pc+16, STROBE[m])]
    power = u.mem_read(c['power'], 1)[0]
    times = u.mem_read(c['count'], 1)[0]
    try:
        u.mem_write(KEEP[m], b'\0')
        u.mem_write(SP + 28, (stop | 1).to_bytes(4, 'little'))
        u.reg_write(UC_ARM_REG_SP, SP)
        u.emu_start(pc | 1, stop, count=3000000)
        assert u.reg_read(UC_ARM_REG_PC) == stop and flags == [int(excluded)], (m, flags)
        assert u.reg_read(UC_ARM_REG_SP) == SP + 32 * bool(excluded)
        fire = not excluded and power != 255
        assert len(launches) == int(fire), (m, excluded, power, times, launches)
        assert u.mem_read(KEEP[m], 1)[0] == int(fire and times > 1), (m, power, times)
    finally:
        for hook in hooks:
            u.hook_del(hook)
        u.context_restore(context)
        u.mem_write(SP, stack)
