"""Extract the final release's six footer glyphs, two page marks and return symbol."""
from pathlib import Path
from hashlib import sha256
home=Path(__file__).resolve().parent
data=(home.parents[1]/'upstream/iT32/iT32_V1.18.bin').read_bytes()
assert sha256(data).hexdigest()=='97927a1d7dcffc2397424aa8a5855473ff88023262bd9841a874459215e1d2bb'
blob=bytearray()
for addr,size in [(0x808cc34,972),(0x80876b8,140),(0x80877bc,263)]:
 blob+=data[addr-0x800c000:addr-0x800c000+size]
with (home/'lamp3_font.h').open('w') as f:
 print('/* Original iT32 footer and page glyphs, packed 4bpp. See extract.py. */',file=f)
 print('static const unsigned char ink[]={',file=f)
 for n in range(0,len(blob),20):print(','.join(str(x) for x in blob[n:n+20])+',',file=f)
 print('};',file=f)
