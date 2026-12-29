"""Small boundary tests. Fast-forward counters to the interesting tick.
Flash, touch I/O, time and the last physical switch are simulated."""
import json,struct,hashlib
from pathlib import Path
from unicorn import *
from unicorn.arm_const import *
P=0x1000f900
root=Path('engineering/v4')
rom=(root/'iT32R_V1.02.bin').read_bytes()
symbols=json.loads((root/'symbols.json').read_text())
print('R Test4',hashlib.sha256(rom).hexdigest())
u=Uc(UC_ARCH_ARM,UC_MODE_MCLASS|UC_MODE_THUMB)
for p,n in [(0x8000000,0x120000),(0x20000000,0x20000),(0x10000000,0x10000),(0x40000000,0x30000),(0xe000e000,0x2000)]:u.mem_map(p,n)
BASE=0x800c000
END=0x80ff000
u.mem_write(BASE,rom)
def put(a,v,n=1):u.mem_write(a,v.to_bytes(n,'little'))
def get(a,n=1):return int.from_bytes(u.mem_read(a,n),'little')
def run(addr,*args,end=END):
 if type(addr)==str:addr=symbols[addr]
 u.reg_write(UC_ARM_REG_LR,END|1);u.reg_write(UC_ARM_REG_SP,0x2001fbc0)
 for i,v in enumerate(args):u.reg_write(UC_ARM_REG_R0+i,v)
 u.emu_start(addr|1,end,count=16000)
 pc=u.reg_read(UC_ARM_REG_PC)
 assert pc==end and u.reg_read(UC_ARM_REG_SP)==0x2001fbc0,(hex(addr),hex(pc))
 return u.reg_read(UC_ARM_REG_R0)
events=[]
def stub(cpu,pc,*args):
 events.append(pc)
 if pc==0x803ede4:
    u.mem_write(cpu.reg_read(UC_ARM_REG_R2),bytes([0,0,1,0,50,0,42])+bytes(8))
    u.reg_write(UC_ARM_REG_R0,0)
 u.reg_write(UC_ARM_REG_PC,u.reg_read(UC_ARM_REG_LR))
for pc in [0x80229e8,0x8036be0,0x803ede4,0x801ae54]:
 u.hook_add(UC_HOOK_CODE,stub,begin=pc,end=pc)
IDLE=P+12;TICKS=P+16;OFF=0x20001577;SCREEN=0x20001579;STBY=0x20001573
ROLE=0x20000828;USB=0x40021c10;KEY=0x40020810;RTC=0x20000ac2
for a,v in [(0x200000d4,3),(0x200000d5,7),(0x200000d6,9),(ROLE,3)]:put(a,v)
put(KEY,0x6002,4);put(USB,1,4)
# Use the actual R foreground hook and native epilogue, not only the C helper.
def tick():run(BASE+0x30b8a,end=BASE+0x30b8e)
def due():return run('energy_foreground')
for sel,role in [(0,0),(1,0),(2,3),(3,4),(4,3),(255,3)]:
 put(ROLE,role);put(OFF,sel);put(IDLE,11777,4)
 tick()
 if sel==0 or sel>4:
    assert not due() and not get(IDLE,4)
 else:
    assert get(IDLE,4)==1
    limit=sel*90000
    put(IDLE,limit-1,4);assert not due()
    tick();assert get(IDLE,4)==limit and due() and not get(IDLE,4)
 print('selector',sel,'role',role,'end and reset OK')
put(ROLE,3);put(OFF,2);tick();put(IDLE,180000-50,4)
run('energy_alarm');assert not events and get(IDLE,4)==179950
# The classifier credits an actual alarm. It is not the count of STOP visits.
put(0x4000280c,0x100,4);put(0x2000165c,0x40002800,4);put(0x20001650,0x40003000,4)
run(0x802384c)
assert get(RTC,2)==1
run('energy_alarm');assert events==[0x80229e8] and not get(IDLE,4)
run('energy_alarm');assert len(events)==1
print('RTC IRQ41 carries the existing menu interval once; EXTI alone gives no credit')
put(IDLE,100000,4);put(OFF,1);assert not due() and not get(IDLE,4)
put(IDLE,90000,4);put(OFF,0);put(RTC,1,2);run('energy_alarm');assert not due() and len(events)==1
print('change of selection and OFF while asleep OK')
put(OFF,1);put(ROLE,0);put(STBY,0)
for code in [0,2,3]:
 put(SCREEN,code);put(TICKS,[4749,4749,6249,9249][code]-1,2)
 assert run('energy_request')==0
 tick();assert run('energy_request')==1
 put(0x20000b72,0)
put(STBY,1);tick();assert not get(TICKS,2)
put(STBY,0);put(SCREEN,0);put(IDLE,89999,4);put(TICKS,4749,2)
put(USB,0,4);tick();assert not get(TICKS,2) and not due() and not run('energy_request')
assert run('energy_stop')==1 and not get(P+5)
put(USB,1,4);tick();assert get(IDLE,4)==1
put(0x20000afb,1);put(0x20000b85,2);put(IDLE,89999,4);put(TICKS,4749,2)
tick();assert not run('energy_request') and due()
print('screen, standby enabled/disabled, USB insertion/removal, S2 and auto-off OK')
put(0x20000b85,0);put(0x2000009d,16);put(IDLE,77000,4)
packet=0x20008000
u.reg_write(UC_ARM_REG_R4,packet);u.reg_write(UC_ARM_REG_R6,0x20009000)
def b0(active):
 put(packet+8,64*active)
 run(BASE+0x1ce4c,end=BASE+0x1ce50)
b0(0);assert get(IDLE,4)==77000
b0(1);assert not get(IDLE,4) and get(0x20000ab9)==0xa7 and get(0x2000009d)==48
put(IDLE,33000,4);b0(1);assert get(IDLE,4)==33000
put(P+10,1);tick();assert not get(P+10)
b0(1);assert not get(IDLE,4)
put(IDLE,600,4)
put(0x20000b46,1);run(BASE+0xbeb8,end=0x8013944)
assert get(P+3)==1 and get(IDLE,4)==600
run(BASE+0xaac2,end=BASE+0xaac6)
assert not get(P+3) and not get(IDLE,4)
print('R B0 rising edge, repeated B0, silence, ready shutter post-dispatch OK')
put(IDLE,3000,4);put(P+4,1);put(0x20000ab2,0)
assert run('energy_stop')==1 and get(P)==30 and get(P+2)==1 and get(IDLE,4)==3000
run('energy_restored');assert get(0x2000009d)==16
b0(0);assert get(P)==4
put(P+7,1);assert run('energy_stop')==1 and get(P+5) and not get(IDLE,4)
put(KEY,0x6000,4);put(IDLE,610,4)
assert run('energy_stop')==1 and not get(IDLE,4)
put(KEY,0x6002,4)
put(IDLE,9000,4);put(packet+2,3);run('energy_packet',packet)
assert get(IDLE,4)==9000
u.mem_write(packet,bytes([0,0,1,0,30,0,90])+bytes(8))
run('energy_packet',packet);assert not get(IDLE,4)
print('dark probe, invalid/valid touch and R key checks OK')
