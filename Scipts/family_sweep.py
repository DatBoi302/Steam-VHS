"""Every family pinned, 4 varied games each: python Scipts/family_sweep.py <seed> [per_row=4] [fam_per_sheet=3] [scale=.45]
Writes Docs/Reviews/v3-round8/stress/fam_s<seed>_<n>.jpg (rows = families)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw
import review_sheet as rs, new8, vhs_engine as v
seed = int(sys.argv[1]); per = int(sys.argv[2]) if len(sys.argv) > 2 else 4; fps = int(sys.argv[3]) if len(sys.argv) > 3 else 3; sc = float(sys.argv[4]) if len(sys.argv) > 4 else .45
fams = [k[6:] for k in dir(v) if k.startswith('build_')]; ks = list(new8.GAMES.keys()); cw, ch = int(600 * sc), int(900 * sc); f = rs.fnt(14, True)
out = 'Docs/Reviews/v3-round8/stress'; rows = []
for fi, fam in enumerate(fams):
    row = []
    for j in range(per):
        k = ks[(fi * 5 + j * 11 + seed) % len(ks)]; t = time.time()
        try:
            im, pf = rs.render_item({'src': 'new', 'key': k, 'seed': seed, 'style': {'family': fam}, 'cap': ''}); row.append((k, pf, im.convert('RGB').resize((cw, ch), Image.LANCZOS)))
        except Exception as e: print('ERR', fam, k, repr(e)); row.append((k, 'ERR', Image.new('RGB', (cw, ch), (90, 0, 0))))
        print(fam, k, '%.1fs' % (time.time() - t), flush=True)
    rows.append((fam, row))
pad = 6
for n in range(0, len(rows), fps):
    grp = rows[n:n + fps]; S = Image.new('RGB', (per * (cw + pad) + pad, len(grp) * (ch + 22 + pad) + pad), (24, 24, 26)); d = ImageDraw.Draw(S)
    for r, (fam, row) in enumerate(grp):
        for c, (k, pf, im) in enumerate(row):
            x = pad + c * (cw + pad); y = pad + r * (ch + 22 + pad); S.paste(im, (x, y)); d.text((x, y + ch + 3), '%s>%s | %s' % (fam, pf, k[:14]), font=f, fill=(255, 214, 120))
    p = os.path.join(out, 'fam_s%d_%d.jpg' % (seed, n // fps)); S.save(p, quality=90); print(p, S.size)
