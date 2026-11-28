"""Decal closeups (dev): one damage kind forced on several games / seeds, each cropped around where the decal landed (from wear_decals.LAST['where']), 2x.
  python Scipts/decal_close.py out.jpg KIND [Game:seed ...]      e.g.  decal_close.py c.jpg peel Hades:63 Celeste:74 HollowKnight:41
Default: 6 games / seeds. Reads FORCE_DAMAGE; the cover is a rental-profile poster at wear 1.3."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import review_sheet as rs
from PIL import Image
import wear_decals as WD
v = rs.v; out, kind = sys.argv[1], sys.argv[2]
items = [a.split(':') for a in sys.argv[3:]] or [('HollowKnight', '41'), ('Hades', '52'), ('Celeste', '63'), ('HollowKnight', '74'), ('Hades', '85'), ('Celeste', '96')]
v.tune('FORCE_DAMAGE', [kind]); B = int(os.environ.get('B', 190)); Z = int(os.environ.get('Z', 2)); cells = []
for g, sd in items:
    im, fam = rs.render_item({'src': 'new', 'key': g, 'seed': int(sd), 'cap': '', 'style': {'family': 'poster', 'profile': 'rental', 'wear': 1.3}}); im = im.convert('RGB'); w = WD.LAST.get('where', {}).get(kind, {}); print(g, sd, w)
    if 'x' in w: cx, cy = w['x'], w['y']
    elif 'corner' in w: cx = 150 if 'left' in w['corner'] else 520; cy = 90 if 'top' in w['corner'] else 810
    elif 'edge' in w:
        m_ = w.get('u0', 330 if w['edge'] in ('top', 'bottom') else 450) + w.get('length', 0) / 2
        cx, cy = {'top': (m_, 50), 'bottom': (m_, 850), 'right': (550, m_), 'spine-side': (135, m_)}[w['edge']]
    else: cx, cy = 330, 120
    x0 = int(min(max(cx - B // 2, 0), 600 - B)); y0 = int(min(max(cy - B // 2, 0), 900 - B)); cells.append(im.crop((x0, y0, x0 + B, y0 + B)).resize((B * Z, B * Z), Image.LANCZOS))
cols = min(len(cells), 4); rows = (len(cells) + cols - 1) // cols; S = Image.new('RGB', (cols * (B * Z + 4), rows * (B * Z + 4)), (20, 20, 22))
for i, c in enumerate(cells): S.paste(c, ((i % cols) * (B * Z + 4), (i // cols) * (B * Z + 4)))
S.save(out, quality=92); print(out, S.size)
