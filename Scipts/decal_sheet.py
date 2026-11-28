"""Damage-decal gallery (dev): every kind forced on the same cover, plus a combined one.  python Scipts/decal_sheet.py out.jpg [Game] [seed]"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import review_sheet as rs
from PIL import Image
v = rs.v; out = sys.argv[1]; game = sys.argv[2] if len(sys.argv) > 2 else 'HollowKnight'; seed = int(sys.argv[3]) if len(sys.argv) > 3 else 41
import wear_decals as WD
cells = []
for kinds in [[k] for k in WD.KINDS] + [None]:
    v.tune('FORCE_DAMAGE', kinds)
    im, fam = rs.render_item({'src': 'new', 'key': game, 'seed': seed, 'cap': '', 'style': {'family': 'poster', 'profile': 'rental', 'wear': 1.3}}); cells.append(im.convert('RGB')); print(kinds)
cols = 5; rows = (len(cells) + cols - 1) // cols; S = Image.new('RGB', (cols * 608, rows * 900), (24, 24, 26))
for i, im in enumerate(cells): S.paste(im, ((i % cols) * 608, (i // cols) * 900))
S.save(out, quality=90); print(out, S.size)
