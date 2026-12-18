import sys
from io import StringIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from subset import glyph

# Retain the shipped small bitmap faces verbatim. They use different
# bearings from a fresh rasterization of the upstream font.
output = Path(__file__).with_name("subset.hex")
small = dict(line.split(":") for line in output.read_text().splitlines())
with StringIO() as f:
    for j, row in enumerate(
        (Path(__file__).resolve().parent.parent / "subset.hex").read_text().splitlines()
    ):
        key = row.split(":")[0]
        bits = glyph(chr(int(key, 16)), 30) if j < 8 else small[key]
        f.write(key + ":" + bits + "\n")

    from PIL import Image, ImageDraw, ImageFont

    face = ImageFont.truetype(sys.argv[1], 32)
    face.set_variation_by_axes([800])
    for c in "AUTO":
        pic = Image.new("L", (40, 40))
        pen = ImageDraw.Draw(pic)
        pen.text((0, 0), c, font=face, fill=255)
        pic = pic.crop(pic.getbbox()).resize((22, 24))
        bits = "".join(
            "0"
            + "".join("1" if pic.getpixel((x, y)) >= 116 else "0" for x in range(22))
            + "0"
            for y in range(24)
        )
        f.write(f"{ord(c):04X}:" + int(bits, 2).to_bytes(72, "big").hex() + "\n")

    # Dedicated drawer glyphs retain the smaller preset and modeling faces.
    for code, c in enumerate("选灯", 0xE100):
        f.write(f"{code:04X}:" + glyph(c, 30) + "\n")
    output.write_text(f.getvalue())
