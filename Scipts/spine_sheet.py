"""Spine strips side by side (left 135 px of each render, full height), labelled game | printed family | seed.
  python Scipts/spine_sheet.py out.jpg seed Game[:family] Game[:family] ...     (Game@seed overrides the seed)"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw
import review_sheet as rs
out = sys.argv[1]; seed0 = int(sys.argv[2]); cells = []; f = rs.fnt(13, True)
for a in sys.argv[3:]:
    k, *rest = a.split(':'); sd = seed0
    if '@' in k: k, s_ = k.split('@'); sd = int(s_)
    it = {'src': 'new', 'key': k, 'seed': sd, 'cap': ''}
    if rest: it['style'] = {'family': rest[0]}
    im, fam = rs.render_item(it); cells.append((k, fam, sd, im.convert('RGB').crop((0, 0, 135, 900))))
S = Image.new('RGB', (len(cells) * 143 + 8, 930), (24, 24, 26)); d = ImageDraw.Draw(S)
for i, (k, fam, sd, im) in enumerate(cells):
    x = 8 + i * 143; S.paste(im, (x, 0)); d.text((x, 904), '%s' % k[:14], font=f, fill=(255, 214, 120)); d.text((x, 917), '%s s%d' % (fam, sd), font=f, fill=(200, 200, 200))
S.save(out, quality=92); print(out, S.size)
