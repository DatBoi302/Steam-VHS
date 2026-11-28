"""Where face marks land, over ref55 x offsets: a heat map of every mark box (outline per mark, centre dots), split printed glyph vs stuck-on sticker.
usage: python mark_heat.py TAG [patch_module]   -> heat_<TAG>.png + heat_<TAG>.json (boxes)"""
import os, sys, json, importlib
SC = r'D:\Code Projects\Steam Plugins\Artworks VHS Stylizer\Scipts'; sys.path.insert(0, SC); os.chdir(SC)
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
from PIL import Image, ImageDraw
import vhs_engine as v, ref55, bench, constraints as CN
from engine.state import LAYOUT
bench.offline(); TAG = sys.argv[1]
if len(sys.argv) > 2: importlib.import_module(sys.argv[2]).apply()
SKIP = {'text', 'title', 'logo', 'cutout', 'picture', 'art', 'plate'}
PHYS = {'price', 'holo', 'barcode', 'strip', 'lowprice', 'seal', 'tape', 'rental sticker'}
idx = bench.ref55_index(); rows = []; os.makedirs(os.path.join(HERE, 'r_' + TAG), exist_ok=True)
for off in (0, 1):
    for k in sorted(idx):
        meta, cap, a = ref55.load(k, idx[k]); s = idx[k]['appid'] + off; st = v.art_direct(cap, meta, s, a); im = v.render(cap, meta, s, st, a)
        im.convert('RGB').save(os.path.join(HERE, 'r_' + TAG, f'{k}_{off}.jpg'), quality=92)
        rows.append(dict(game=k, off=off, fam=LAYOUT.get('family') or st.family, marks=[(it.kind, [round(x) for x in it.box]) for it in CN.PRINT.items if it.panel == 'face' and it.kind not in SKIP and not ({'title', 'logo', 'baked_title', 'flush', 'bleed'} & set(it.tags))]))
json.dump(rows, open(os.path.join(HERE, f'heat_{TAG}.json'), 'w'))
H = np.zeros((900, 600, 2), np.float32)
for r in rows:
    for kd, b in r['marks']:
        c = 1 if kd.replace('extra ', '') in PHYS else 0; x0, y0, x1, y1 = [max(0, int(t)) for t in b]; H[y0:y1, x0:x1, c] += 1
im = Image.new('RGB', (600, 900), (20, 20, 20)); a = np.asarray(im, np.float32)
g = np.clip(H[..., 0] / max(H[..., 0].max(), 1), 0, 1); p = np.clip(H[..., 1] / max(H[..., 1].max(), 1), 0, 1)
a[..., 1] += 200 * g; a[..., 2] += 120 * g; a[..., 0] += 230 * p; a[..., 1] += 60 * p
im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(im)
for r in rows:
    for kd, b in r['marks']:
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2; d.ellipse([cx - 2, cy - 2, cx + 2, cy + 2], fill=(255, 255, 255))
d.text((8, 8), f'{TAG}: {sum(len(r["marks"]) for r in rows)} face marks, {len(rows)} covers   teal = printed glyph, orange = stuck-on sticker', fill=(255, 255, 255))
im.save(os.path.join(HERE, f'heat_{TAG}.png')); print('ok', TAG)
