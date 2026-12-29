from v2.multi import check
from pathlib import Path
import inspect
src=inspect.getsource(check.exercise).replace('0,0x4000','0x2002,0x6002')
assert src!=inspect.getsource(check.exercise)
check.HERE=Path('engineering/v3/R')
exec(src,check.__dict__)
for mount in (2,1):check.exercise('engineering/v3/iT32R_V1.02.bin',mount)
