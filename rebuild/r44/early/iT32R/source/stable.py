from power.manual_r import *
import firmware_work as fw
from build_it32_r3 import build as original
from tempfile import TemporaryDirectory
def donor():
 with TemporaryDirectory() as td:
  fw.ROOT=Path(td)
  (fw.ROOT/'iT32.bin').write_bytes((ROOT/'stock/iT32_V1.18.bin').read_bytes())
  saved=fw.Image
  try:img=original(all_mounts=True,presets=True,max_manual_power=100)
  finally:fw.Image=saved
  assert sha256(img.data).hexdigest()=='f9e9f04920107abead20fd343dc4502dc7e9e9dfc2538352d1917029c4eff5c6'
  return img
