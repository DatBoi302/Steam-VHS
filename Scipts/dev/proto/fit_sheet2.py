"""census set: source logo vs fit_spine+spine_ready result on cream (frostlabel worst case), post-fix look"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); SC = os.path.dirname(os.path.dirname(HERE)); ROOT = os.path.dirname(SC)
sys.path.insert(0, SC); sys.path.insert(0, os.path.dirname(HERE))
from PIL import Image, ImageDraw, ImageFont
import logo_engine as LG
from engine.title_erase import trim_logo
from logo_spine_sheet import logo_path

IDS = [495420, 594650, 2427410, 813780, 346110, 1222680, 2226800, 282070, 1806040, 530700, 1286350, 3240220, 636930, 1058370, 744900, 665360, 534380, 489830, 504230, 782330]
CW, CH = 330, 330
cols = 4; rows = (len(IDS) + cols - 1) // cols
sheet = Image.new('RGB', (cols * CW, rows * (CH + 20)), (240, 234, 216))
d = ImageDraw.Draw(sheet)
try: font = ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', 15)
except Exception: font = ImageFont.load_default()
for i, aid in enumerate(IDS):
    p = logo_path(aid)
    if not p: continue
    lg = trim_logo(LG.load_logo(p))
    sl, rot = LG.fit_spine(LG.crisp(lg), 520, 91, force_rot=True)
    rd = LG.spine_ready(sl, .9, (30, 26, 24), ground=(240, 234, 216))
    x, y = (i % cols) * CW, (i // cols) * (CH + 20)
    t = lg.copy(); t.thumbnail((CW - 8, CH - 8)); sheet.paste(t, (x + (CW - t.width) // 2, y), t)
    r = rd.copy(); r.thumbnail((90, CH - 8))
    sheet.paste(r, (x + CW - 98, y + (CH - r.height) // 2), r)
    d.text((x + 6, y + CH + 2), f"{aid} {sl.width}x{sl.height} rot={int(rot)}", font=font, fill=(20, 20, 20))
out = os.path.join(ROOT, 'Review', 'live', 'logo_scan', 'fit_sheet_fix2.png')
sheet.save(out); print(out, sheet.size)
