"""Full-resolution 3-up sheet: python Scipts/full_sheet.py out.jpg seed Game1 Game2 Game3 [family]  (family via GAME:family)"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image
import review_sheet as rs
out, seed = sys.argv[1], int(sys.argv[2]); ims = []
for a in sys.argv[3:]:
    k, *rest = a.split(':'); it = {'src': 'new', 'key': k, 'seed': seed, 'cap': ''}
    if rest: it['style'] = {'family': rest[0]}
    for kv in rest[1:]:
        kk, vv = kv.split('=')
        try: vv = float(vv)                                  # numeric options (wear=0.4) must be numbers, not strings
        except ValueError: pass
        it['style'][kk] = vv
    im, f = rs.render_item(it); ims.append(im.convert('RGB')); print(k, f)
S = Image.new('RGB', (len(ims) * 608, 900), (24, 24, 26))
for i, im in enumerate(ims): S.paste(im, (i * 608, 0))
S.save(out, quality=92); print(out, S.size)
