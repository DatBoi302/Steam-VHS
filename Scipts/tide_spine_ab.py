"""Tide on the spine (dev): the same Hollow Knight cover with the tide forced, rendered with the three spine settings side by side:
  OLD (1,1) full tide + bloom over the spine | NOW (.6,0) lighter stain, no bloom on the spine | NONE (0,0) spine untouched (the first R1 fix).
  python Scipts/tide_spine_ab.py out.jpg [Game] [N]      picks N seeds whose tide lands on the spine side / top / bottom"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import review_sheet as rs
from PIL import Image, ImageDraw
import wear_decals as WD
v = rs.v; out = sys.argv[1]; game = sys.argv[2] if len(sys.argv) > 2 else 'HollowKnight'; N = int(sys.argv[3]) if len(sys.argv) > 3 else 3
v.tune('FORCE_DAMAGE', ['tide']); cw, ch = 300, 450; rows = []; sd = 40
VAR = [('OLD 1,1', [1., 1.]), ('NEW 1,.6', [1., .6]), ('NONE 0,0', [0., 0.])]
while len(rows) < N and sd < 400:
    sd += 1; WD.TIDE_SPINE[:] = [1., .6]
    im, fam = rs.render_item({'src': 'new', 'key': game, 'seed': sd, 'cap': '', 'style': {'family': 'poster', 'profile': 'rental', 'wear': 1.4}}); e = WD.LAST.get('where', {}).get('tide', {}).get('edge')
    if e not in ('spine-side', 'bottom', 'top'): continue
    cells = []
    for lab, val in VAR:
        WD.TIDE_SPINE[:] = val; im, fam = rs.render_item({'src': 'new', 'key': game, 'seed': sd, 'cap': '', 'style': {'family': 'poster', 'profile': 'rental', 'wear': 1.4}}); cells.append((im.convert('RGB').resize((cw, ch), Image.LANCZOS), '%s seed %d edge %s  %s' % (game[:10], sd, e, lab)))
    rows.append(cells); print(sd, e)
WD.TIDE_SPINE[:] = [1., .6]
S = Image.new('RGB', (3 * (cw + 6) + 6, len(rows) * (ch + 24) + 6), (24, 24, 26)); d = ImageDraw.Draw(S)
for r, cells in enumerate(rows):
    for c, (im, lab) in enumerate(cells): x = 6 + c * (cw + 6); y = 6 + r * (ch + 24); S.paste(im, (x, y)); d.text((x, y + ch + 4), lab, fill=(255, 214, 120))
S.save(out, quality=92); print(out, S.size)
