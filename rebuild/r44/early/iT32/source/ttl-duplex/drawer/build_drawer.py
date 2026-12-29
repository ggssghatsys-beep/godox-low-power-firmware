"""Restore the role-specific drawer and size the Preset caption for its 145×71 card."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'it32-preset-page'))
import build as package

step = package.load('role_shortcut', package.WORK / 'step-nonmaster/overlay.py')
parent = (HERE.parent / 'candidate/iT32_V1.18.bin').read_bytes()
assert sha256(parent).hexdigest() == 'b148b20d6cc84167ea662f878622fed5c26e74fabf40686b5248b61613a3f016'
image = bytearray(parent)
edits = [(addr, step.branch(addr, target, link), bytes.fromhex(original))
         for addr, original, target, link in step.HOOKS]
# Scale the OEM Latin face proportionally and embolden only the five unique glyphs.
caption = package.load('drawer_caption', ROOT / 'it32-preset-page/caption-26/build.py')
stock = caption.stock_face(parent, 0x08078024)
caption.ADDRESS = 0x08097020
with TemporaryDirectory() as tmp:
    font = bytearray(caption.font_blob(Path(tmp), stock, 36))
baseline, = struct.unpack_from('<h', font, 10)
struct.pack_into('<h', font, 10, baseline - 2)
assert caption.ADDRESS + len(font) <= 0x08097858
edits.append((caption.ADDRESS, b'\xff' * len(font), font))
edits.append((0x0808fdf0, struct.pack('<I', 0x0808fe24), struct.pack('<I', caption.ADDRESS)))
package.apply(image, edits)
digest = package.seal(image, parent)
out = HERE / 'candidate'
out.mkdir(exist_ok=True)
(out / 'iT32_V1.18.bin').write_bytes(image)
(out / 'SHA256SUMS.txt').write_text(f'{digest}  iT32_V1.18.bin\n')
print(digest)
