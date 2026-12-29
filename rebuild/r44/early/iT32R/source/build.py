"""Rebuild the pinned R port from the two stock inputs and source snapshot."""
from pathlib import Path
import os,sys,runpy
os.chdir(Path(__file__).resolve().parent)
if not __debug__: raise RuntimeError("Run Python with assertions enabled")
from groups import make,OUT
from hashlib import sha256
import json
img=make(True,True)
rom=bytes(img.data)
hexsum=sha256(rom).hexdigest()
assert hexsum=="27b7a75c0b06d0cbdde7060f08bdd546a5e62ddf40d038cd53710d0cb02d6f08",hexsum
(OUT/"link.bin").write_bytes(rom)
(OUT/"patch-report.json").write_text(json.dumps(dict(sha256=hexsum,changes=img.changes),indent=1))
print(hexsum)
