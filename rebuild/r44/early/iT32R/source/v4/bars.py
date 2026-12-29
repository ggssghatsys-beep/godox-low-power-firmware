"""Short color regression with the R firmware for both M and TTL."""
from pathlib import Path
from v3 import replay
replay.OUT=Path('engineering/v4')
replay.new=replay.OUT/'iT32R_V1.02.bin'
from v3.color import check
if __name__=='__main__':
    for mode in [0,1]:check(mode)
