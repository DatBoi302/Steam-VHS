"""Stress sheets: every game of the new8 corpus, auto family (unpinned), one seed offset; labelled with the PRINTED family.
  python Scipts/stress_sheet.py <seed_offset> [per_sheet=8] [scale=.6]
Writes Docs/Reviews/v3-round8/stress/s<seed>_<n>.jpg (cols = 4)."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw
import review_sheet as rs, new8
seed = int(sys.argv[1]) if len(sys.argv) > 1 else 11
per = int(sys.argv[2]) if len(sys.argv) > 2 else 8
sc = float(sys.argv[3]) if len(sys.argv) > 3 else .6
out = 'Docs/Reviews/v3-round8/stress'; os.makedirs(out, exist_ok=True)
cw, ch = int(600 * sc), int(900 * sc); pad = 8; cols = 4; f = rs.fnt(15, True)
ks = list(new8.GAMES.keys()); cells = []; errs = []
for k in ks:
    t = time.time()
    try:
        im, fam = rs.render_item({'src': 'new', 'key': k, 'seed': seed, 'cap': ''}); cells.append((k, fam, im.convert('RGB').resize((cw, ch), Image.LANCZOS)))
    except Exception as e:
        import traceback; errs.append((k, repr(e))); traceback.print_exc()
    print('%s %.1fs' % (k, time.time() - t), flush=True)
for n in range(0, len(cells), per):
    grp = cells[n:n + per]; rows = (len(grp) + cols - 1) // cols
    S = Image.new('RGB', (cols * (cw + pad) + pad, rows * (ch + 26 + pad) + pad), (24, 24, 26)); d = ImageDraw.Draw(S)
    for i, (k, fam, im) in enumerate(grp):
        x = pad + (i % cols) * (cw + pad); y = pad + (i // cols) * (ch + 26 + pad); S.paste(im, (x, y)); d.text((x, y + ch + 4), '%s | %s | s%d' % (k[:22], fam, seed), font=f, fill=(255, 214, 120))
    p = os.path.join(out, 's%d_%d.jpg' % (seed, n // per)); S.save(p, quality=90); print(p, S.size)
print('ERRORS', errs)
