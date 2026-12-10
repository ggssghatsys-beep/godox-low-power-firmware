"""Generate the small Chinese TTL subset from Unifont HEX (same face as presets)."""
from pathlib import Path
import gzip, sys
chars = set('TTL协议原厂精准线性接收发射仅自动跟随')
with gzip.open(sys.argv[1], 'rt') as src:
    glyphs = {int(k,16):bytes.fromhex(bits) for k,bits in (line.rstrip().split(':') for line in src) if chr(int(k,16)) in chars}
keys = sorted(glyphs)
assert len(keys) == len(chars)
lines = ['.syntax unified','.section .rodata.ttlfont,"a",%progbits','.balign 4','.global ttl_font','ttl_font:', '.word 0x08047a95,0x08047999','.short 20,2','.word 0x1fe00,info,0,0','info:', '.word masks,metrics,cmap,0','.short 0,0x201','.word 0','cmap:',f'.word {keys[0]}',f'.short {keys[-1]-keys[0]+1},1','.word codes,0',f'.short {len(keys)}','.byte 3,0','codes:', '.short '+','.join(str(k-keys[0]) for k in keys),'.balign 4','metrics:','.space 16']
offset = 0
for key in keys:
    size = len(glyphs[key]); width = size//2
    lines.extend([f'.word {offset},{(width+1)*16}',f'.short {width},16,0,0']); offset += size
lines.extend(['masks:']+['.byte '+','.join(map(str,glyphs[key])) for key in keys]);Path(__file__).with_name('font.S').write_text('\n'.join(lines)+'\n')
