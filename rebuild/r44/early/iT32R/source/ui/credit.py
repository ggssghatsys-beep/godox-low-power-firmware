from ui.screens import *
from capstone import *
cs=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS)
rom=Path(sys.argv[1]).read_bytes()
for site in [0x4b500,0x4b4f0]:
 b=Board(sys.argv[1],2)
 entry=next(cs.disasm(rom[site:site+4],BASE+site))
 assert entry.mnemonic=='bl'
 dest=int(entry.op_str[1:],16)
 b.call(dest,0,raw=True)
 if site==0x4b4f0:
  b.set(0x20000be3,13)
  b.call(0x08042fe4,b.read(0x20000c34,4),raw=True)
 b.settle(2)
 capture(b,'Credit' if site==0x4b500 else 'Lock')
 b.settle(12)
 capture(b,'CreditDone' if site==0x4b500 else 'LockDone')
