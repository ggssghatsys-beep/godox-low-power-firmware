"""Regenerate the ten Chinese glyphs for the centered 30 px drawer labels."""
from pathlib import Path
import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import make_cjk_font as generator
generator.HERE = HERE
generator.SWIFT_SRC = "import AppKit\n" + generator.SWIFT_SRC
generator.CHARS = '步长联调预设群拍选灯'
generator.SWIFT_SRC = generator.SWIFT_SRC.replace('23.0','30.0').replace('W = 28, H = 28','W = 38, H = 38').replace('baseY = 6','baseY = 7').replace('(24 - gw)', '(30 - gw)').replace('adv: 24','adv: 30')
generator.main()
out=HERE/'cjk_font.S'
out.write_text(out.read_text().replace('.short 26, 5','.short 33, 7').replace('.Lcjk_dsc, font','.Lcjk_dsc, han_font'))
