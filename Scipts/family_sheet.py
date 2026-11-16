import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw
import review_sheet as rs, new8
ks = list(new8.GAMES.keys()); out = 'Docs/Reviews/v3-round8'
seed = int(sys.argv[1]) if len(sys.argv) > 1 else 0
ims = {}
for k in ks:
    try:
        im, fam = rs.render_item({'src': 'new', 'key': k, 'style': {'family': 'frostlabel'}, 'seed': seed, 'cap': ''}); ims[k] = im
    except Exception as e: print('ERR', k, e)
    print(k, flush=True)
import pickle; pickle.dump({k: v.convert('RGB') for k, v in ims.items()}, open(os.path.join(out, '_frost_%d.pkl' % seed), 'wb'))
# spines montage: 14 per row, scale .8
sc = .8; sw, sh = int(119 * sc), int(900 * sc); per = 14; rows = [list(ims)[i:i + per] for i in range(0, len(ims), per)]
S = Image.new('RGB', (per * (sw + 8) + 8, len(rows) * (sh + 24) + 8), (24, 24, 26)); d = ImageDraw.Draw(S)
for r, row in enumerate(rows):
    for c, k in enumerate(row):
        sp = ims[k].crop((0, 0, 119, 900)).resize((sw, sh), Image.LANCZOS); x = 8 + c * (sw + 8); y = 8 + r * (sh + 24); S.paste(sp, (x, y)); d.text((x, y + sh + 4), k[:12], fill=(255, 214, 120))
S.save(os.path.join(out, 'frost_spines_s%d.jpg' % seed), quality=92); print(S.size)
# face sheet: 14 covers at .5
keys = list(ims)[:14]; cw, ch = 300, 450; F = Image.new('RGB', (7 * (cw + 6) + 6, 2 * (ch + 22) + 6), (24, 24, 26)); d = ImageDraw.Draw(F)
for i, k in enumerate(keys):
    x = 6 + (i % 7) * (cw + 6); y = 6 + (i // 7) * (ch + 22); F.paste(ims[k].resize((cw, ch), Image.LANCZOS), (x, y)); d.text((x, y + ch + 4), k, fill=(255, 214, 120))
F.save(os.path.join(out, 'frost_faces_s%d.jpg' % seed), quality=90); print(F.size)
