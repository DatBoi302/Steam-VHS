"""Before / after sheet of two mark_heat.py runs (same games and seeds): only covers whose face marks changed, each with a 'why' line
(added / dropped / moved / now stuck-on). Reusable for any placement change.
usage: python compare_marks.py DIR TAG_BEFORE TAG_AFTER OUT_PNG "TITLE" "QUESTION" [MAX_CELLS]
DIR holds heat_<TAG>.json and r_<TAG>/ (what mark_heat.py writes)."""
import sys, os, json
from PIL import Image, ImageDraw, ImageFont
D, A, B, OUT, TITLE, Q = sys.argv[1:7]; MAXC = int(sys.argv[7]) if len(sys.argv) > 7 else 24
NAME = {'rating box': 'rating', 'score stamp': 'score', 'studio mark': 'studio', 'rental sticker': 'rental', 'ribbon': 'new', 'label box': 'store label'}
nm = lambda k: NAME.get(k, k.replace('extra ', ''))
ra = {(r['game'], r['off']): r for r in json.load(open(os.path.join(D, f'heat_{A}.json')))}
rb = {(r['game'], r['off']): r for r in json.load(open(os.path.join(D, f'heat_{B}.json')))}
cells = []
for key in sorted(ra):
    if key not in rb: continue
    wa = {nm(k): b for k, b in ra[key]['marks']}; wb = {nm(k): b for k, b in rb[key]['marks']}
    if wa == wb: continue
    add = [k for k in wb if k not in wa]; gone = [k for k in wa if k not in wb]
    moved = [k for k in wb if k in wa and max(abs(p - q) for p, q in zip(wa[k], wb[k])) > 3]
    small = [k for k in wb if k in wa and k not in moved and wa[k] != wb[k]]
    why = ([f'now prints {", ".join(add)}'] if add else []) + ([f'drops {", ".join(gone)}'] if gone else []) + ([f'moved: {", ".join(moved)}'] if moved else []) + ([f'tilt / nudge: {", ".join(small)}'] if small else [])
    cells.append((key, rb[key]['fam'], '; '.join(why), len(wa), len(wb)))
print(len(cells), 'covers changed of', len(ra))
cells.sort(key=lambda c: -len(c[2])); cells = cells[:MAXC]
f = ImageFont.truetype('arial.ttf', 13); fb = ImageFont.truetype('arialbd.ttf', 15); tw, th = 300, 450; cw = 2 * tw + 16; ch = th + 52; cols = 2
rows = (len(cells) + cols - 1) // cols; S = Image.new('RGB', (cols * (cw + 20) + 20, 70 + rows * ch), (26, 26, 26)); d = ImageDraw.Draw(S)
d.text((20, 12), TITLE, font=fb, fill=(255, 255, 255)); d.text((20, 36), 'QUESTION: ' + Q, font=fb, fill=(255, 214, 90))
for i, ((g, o), fam, why, n0, n1) in enumerate(cells):
    x = 20 + (i % cols) * (cw + 20); y = 70 + (i // cols) * ch
    d.text((x, y), f'{g} +{o}  ({fam})  marks {n0} -> {n1}', font=fb, fill=(255, 255, 255)); d.text((x, y + 18), why[:105], font=f, fill=(200, 200, 200))
    for j, t in enumerate((A, B)):
        S.paste(Image.open(os.path.join(D, f'r_{t}', f'{g}_{o}.jpg')).resize((tw, th), Image.LANCZOS), (x + j * (tw + 16), y + 40))
S.save(OUT); print(OUT, S.size)
