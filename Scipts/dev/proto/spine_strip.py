"""spine strips side-by-side from rendered covers (owner 2026-12-15, logo-separation review): crop x<125 at 2.5x, label appid+title from covers.json"""
import os, sys, json, glob
from PIL import Image, ImageDraw, ImageFont

run = sys.argv[1] if len(sys.argv) > 1 else 'logoseparation1'
base = os.path.join('Review', 'live', run)
cells = []
try: cells = json.load(open(os.path.join(base, 'covers.json')))
except Exception: cells = [(p, os.path.basename(p), '', '') for p in sorted(glob.glob(os.path.join(base, '*.png'))) if 'sheet' not in p]
f = ImageFont.truetype('arialbd.ttf', 22)
cols = 3; sw, sh = 125, 900; scale = 1.6; th = int(sh * scale)
for part in range((len(cells) + 8) // 9):
    chunk = cells[part * 9:(part + 1) * 9]; rows = (len(chunk) + cols - 1) // cols
    out = Image.new('RGB', (cols * (int(sw * scale) + 8) + 8, rows * (th + 34) + 8), (20, 20, 20)); d = ImageDraw.Draw(out)
    for i, c in enumerate(chunk):
        p = c[0] if isinstance(c, (list, tuple)) else c
        im = Image.open(p).convert('RGB').crop((0, 0, sw, sh)).resize((int(sw * scale), th), Image.LANCZOS)
        x = 8 + (i % cols) * (int(sw * scale) + 8); y = 8 + (i // cols) * (th + 34)
        out.paste(im, (x, y)); d.text((x + 2, y + th + 6), os.path.basename(p)[:28], font=f, fill=(255, 255, 140))
    outp = os.path.join(base, f'spine_strip{part + 1}.png'); out.save(outp); print(outp, out.size, len(chunk))
