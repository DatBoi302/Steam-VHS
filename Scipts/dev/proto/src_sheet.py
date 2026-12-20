"""big source-logo cells on cream (spine ground) for the census failures"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.dirname(os.path.dirname(HERE)); ROOT = os.path.dirname(SC)
sys.path.insert(0, SC); sys.path.insert(0, os.path.dirname(HERE))
from PIL import Image, ImageDraw, ImageFont
import logo_engine as LG
from engine.title_erase import trim_logo
from logo_spine_sheet import logo_path

IDS = [282070, 744900, 3240220, 665360, 1286350, 530700, 2427410, 1222680, 636930, 594650]
CELL, COLS = 340, 3
rows = (len(IDS) + COLS - 1) // COLS
sheet = Image.new('RGB', (COLS * CELL, rows * (CELL + 22)), (240, 234, 216))
d = ImageDraw.Draw(sheet)
try: font = ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', 16)
except Exception: font = ImageFont.load_default()
for i, aid in enumerate(IDS):
    lg = trim_logo(LG.load_logo(logo_path(aid)))
    x, y = (i % COLS) * CELL, (i // COLS) * (CELL + 22)
    t = lg.copy(); t.thumbnail((CELL - 16, CELL - 16))
    sheet.paste(t, (x + (CELL - t.width) // 2, y + 22 + (CELL - t.height) // 2), t)
    d.text((x + 6, y + 4), f"{aid} {lg.width}x{lg.height}", font=font, fill=(20, 20, 20))
out = os.path.join(ROOT, 'Review', 'live', 'logo_scan', 'src_failures.png')
sheet.save(out); print(out, sheet.size)
