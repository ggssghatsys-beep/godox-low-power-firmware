from probe import *
from build_sony import build
def sony(mode):
 cpu=Uc(UC_ARCH_ARM,UC_MODE_THUMB|UC_MODE_MCLASS)
 for a,n in [(0x08000000,0x20000),(0x20000000,0x10000),(0x40000000,0x30000)]:cpu.mem_map(a,n)
 cpu.mem_write(0x8002000,Path('base.bin').read_bytes()[0xc1000:0xcb000])
 for a,v in [(0x10e,mode),(0x119,0),(0x15e,1),(0x16d,16),(0x12f,mode&3),(0x135,50)]:cpu.mem_write(0x20000000+a,bytes([v]))
 cpu.reg_write(UC_ARM_REG_SP,0x2000f000);cpu.reg_write(UC_ARM_REG_LR,0x8001001)
 cpu.emu_start(0x8009c6d,0x8001000,count=30000)
 assert cpu.reg_read(UC_ARM_REG_PC)==0x8001000
 packet=bytes(cpu.mem_read(0x200003a8,24))
 assert packet[0]==176 and packet[8]&64 and packet[2]==mode
 return packet
def incoming(b,m):
 pkt=sony(m)
 b.u.mem_write(0x20001469,pkt[1:]);b.set(0x20000a0a,1);b.call(0x801cd24)
 print(pkt.hex(),b.get(0x20000af9),b.get(0x1000ff20))
if __name__=='__main__':
 assert build(Path('base.bin').read_bytes())==Path('iT32_V1.18.bin').read_bytes()
 for f in ['base.bin','iT32_V1.18.bin']:
  lcd.old=f
  b=start()
  incoming(b,0)
  tap2(b);assert b.get(0x20000af9)&3==1
  incoming(b,0)
  assert b.get(0x20000af9)&3==int(f!='base.bin')
  if f=='base.bin':continue
  incoming(b,16);assert b.get(0x20000af9)==17
  incoming(b,0);assert b.get(0x20000af9)==1
  b.settle(2);b.capture('M_after')
  tap2(b);assert b.get(0x20000af9)==0
  incoming(b,1);assert b.get(0x20000af9)==0
  b.settle(2);b.capture('TTL_after')
  b.set(0x20000af9,1);b.set(0x1000ff20,100)
  incoming(b,0);assert b.get(0x20000af9)==1 and b.get(0x1000ff20)==100
  b0(b,1);assert b.get(0x1000ff20)==60
  b.set(0x20000828,3);incoming(b,0);assert b.get(0x20000af9)==0
  b.set(0x20000828,0);b.set(0x20000af9,1);b.set(0x200000bc,2);b.set(0x200009f6,2)
  b0(b,0,0);assert b.get(0x20000af9)==0
 print('PASS simulated Sony B0 + double taps, opposite report, sync bits, local power, matching M, master and Nikon controls')
